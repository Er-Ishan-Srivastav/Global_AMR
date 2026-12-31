"""Synthetic regression tests for audit-remediation controls (zero raw-data dependency)."""

from __future__ import annotations

import csv
import io
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from amr_platform.transforms.multisource_medallion import (
    extract_and_validate_card_aro,
    ingest_bvbrc_strict_tsv,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import run_multisource_dq as dq  # noqa: E402


def _make_tar_bz2(dest: Path, members: dict[str, bytes]) -> None:
    with tarfile.open(dest, "w:bz2") as tf:
        for name, data in members.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))


def test_bvbrc_strict_ingest_clean_and_conservation(tmp_path: Path):
    src = tmp_path / "bvbrc.tsv"
    src.write_text(
        "genome_id\tantibiotic\tresistant_phenotype\tmeasurement_unit\n"
        "562.1\tampicillin\tResistant\tmg/L\n"
        "562.2\tmeropenem\t\tmg/L\n",
        encoding="utf-8",
    )
    con = duckdb.connect(":memory:")
    report = ingest_bvbrc_strict_tsv(
        con,
        src,
        tmp_path / "bronze.parquet",
        tmp_path / "quar.parquet",
        tmp_path / "report.json",
        built_at="2026-12-31T00:00:00Z",
        fail_on_quarantine=True,
    )
    assert report["strict_mode_succeeded"] is True
    assert report["raw_rows"] == 2
    assert report["accepted_rows"] == 2
    assert report["quarantined_rows"] == 0
    assert report["row_conservation_verified"] is True


def test_bvbrc_malformed_row_is_quarantined_and_conserved(tmp_path: Path):
    src = tmp_path / "bvbrc_bad.tsv"
    src.write_text(
        "genome_id\tantibiotic\tresistant_phenotype\tmeasurement_unit\n"
        "562.1\tampicillin\tResistant\tmg/L\n"
        "562.2\tbad_row_too_few_cols\n"
        "562.3\tmeropenem\tSusceptible\tmg/L\n",
        encoding="utf-8",
    )
    con = duckdb.connect(":memory:")
    report = ingest_bvbrc_strict_tsv(
        con,
        src,
        tmp_path / "bronze.parquet",
        tmp_path / "quar.parquet",
        tmp_path / "report.json",
        built_at="2026-12-31T00:00:00Z",
        fail_on_quarantine=False,
    )
    assert report["strict_mode_succeeded"] is False
    assert report["parse_mode"] == "streaming_quarantine_fallback"
    assert report["raw_rows"] == 3
    assert report["accepted_rows"] == 2
    assert report["quarantined_rows"] == 1
    assert report["row_conservation_verified"] is True

    quar = pq.read_table(tmp_path / "quar.parquet").to_pylist()
    assert len(quar) == 1
    assert "column_count_mismatch" in quar[0]["_quarantine_reason"]

    with pytest.raises(RuntimeError, match="rejected 1 malformed"):
        ingest_bvbrc_strict_tsv(
            con,
            src,
            tmp_path / "bronze2.parquet",
            tmp_path / "quar2.parquet",
            tmp_path / "report2.json",
            built_at="2026-12-31T00:00:00Z",
            fail_on_quarantine=True,
        )


def test_bvbrc_missing_source_raises(tmp_path: Path):
    con = duckdb.connect(":memory:")
    with pytest.raises(FileNotFoundError):
        ingest_bvbrc_strict_tsv(
            con,
            tmp_path / "nonexistent.tsv",
            tmp_path / "b.parquet",
            tmp_path / "q.parquet",
            tmp_path / "r.json",
            built_at="2026-12-31T00:00:00Z",
        )


def test_glass_amr_arithmetic_dq_detects_mismatch(tmp_path: Path):
    good = tmp_path / "good.parquet"
    pq.write_table(
        pa.table(
            {
                "tested_count": [100],
                "resistant_count": [25],
                "reported_resistance_pct": [25.0],
            }
        ),
        good,
    )
    assert dq.check_glass_amr_arithmetic(good)["passed"] is True

    bad = tmp_path / "bad.parquet"
    pq.write_table(
        pa.table(
            {
                "tested_count": [100],
                "resistant_count": [25],
                "reported_resistance_pct": [60.0],
            }
        ),
        bad,
    )
    res = dq.check_glass_amr_arithmetic(bad)
    assert res["passed"] is False
    assert res["observed"] == 1


def test_manifest_sha_and_row_count_mismatch_detection(tmp_path: Path):
    sample = tmp_path / "s.csv"
    sample.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        "source_id,sha256,row_count\nsrc_bad,0000deadbeef,99\n",
        encoding="utf-8",
    )
    checks = dq.verify_manifest_entries(manifest, tmp_path, {"src_bad": "s.csv"})
    by_name = {c["name"]: c for c in checks}
    assert by_name["manifest_sha256_src_bad"]["passed"] is False
    assert by_name["manifest_row_count_src_bad"]["passed"] is False
    assert by_name["manifest_row_count_src_bad"]["observed"] == 2
    assert by_name["manifest_row_count_src_bad"]["expected"] == 99


def test_card_aro_rejects_traversal_bad_header_and_duplicates(tmp_path: Path):
    traversal = tmp_path / "trav.tar.bz2"
    _make_tar_bz2(traversal, {"../evil.tsv": b"x\n"})
    with pytest.raises(ValueError, match="unsafe archive member"):
        extract_and_validate_card_aro(traversal, tmp_path / "out1")

    missing_member = tmp_path / "miss.tar.bz2"
    _make_tar_bz2(missing_member, {"other.txt": b"hello\n"})
    with pytest.raises(ValueError, match="not found"):
        extract_and_validate_card_aro(missing_member, tmp_path / "out2")

    bad_header = tmp_path / "badhdr.tar.bz2"
    _make_tar_bz2(bad_header, {"./aro_index.tsv": b"col_a\tcol_b\n1\t2\n"})
    with pytest.raises(ValueError, match="missing required columns"):
        extract_and_validate_card_aro(bad_header, tmp_path / "out3")

    dup_aro = tmp_path / "dup.tar.bz2"
    _make_tar_bz2(
        dup_aro,
        {
            "./aro_index.tsv": (
                b"ARO Accession\tModel ID\tAMR Gene Family\tDrug Class\tResistance Mechanism\n"
                b"ARO:3000001\t100\tFamA\tBeta-lactam\tInactivation\n"
                b"ARO:3000001\t100\tFamA\tBeta-lactam\tInactivation\n"
            )
        },
    )
    with pytest.raises(ValueError, match="duplicate \\(ARO Accession, Model ID\\)"):
        extract_and_validate_card_aro(dup_aro, tmp_path / "out4")


def test_card_aro_valid_archive_extracts_cleanly(tmp_path: Path):
    valid = tmp_path / "ok.tar.bz2"
    _make_tar_bz2(
        valid,
        {
            "./aro_index.tsv": (
                b"ARO Accession\tModel ID\tAMR Gene Family\tDrug Class\tResistance Mechanism\n"
                b"ARO:3000001\t101\tBeta-lactamase\tcarbapenem\tantibiotic inactivation\n"
                b"ARO:3000001\t102\tBeta-lactamase\tcarbapenem\tantibiotic inactivation\n"
            )
        },
    )
    rep = extract_and_validate_card_aro(valid, tmp_path / "out_ok", expected_min_rows=2)
    assert rep["row_count"] == 2
    assert rep["distinct_aro_accessions"] == 1
    assert rep["distinct_aro_model_pairs"] == 2
    assert rep["duplicate_aro_model_pairs"] == 0
    assert rep["null_aro_accessions"] == 0
    assert "commercial use prohibited" in rep["licence"].lower()


def test_glass_amr_selection_register_marks_partial_status():
    reg = REPO_ROOT / "docs" / "glass_amr_selection_register.csv"
    assert reg.is_file()
    with reg.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    statuses = {r["export_status"] for r in rows}
    assert "downloaded_partial_sample" in statuses
    assert "pending_portal_extraction" in statuses
    assert "complete" not in statuses


def test_publish_gold_fails_closed_on_unknown_file(tmp_path: Path):
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    (gold_dir / "unapproved.parquet").write_bytes(b"not-valid")
    res = subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "publish_gold.py"),
            "--gold-dir",
            str(gold_dir),
            "--target",
            "local",
            "--dry-run",
        ],
        env={**os.environ, "DATA_MODE": "real"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode != 0
    assert "non-allowlisted" in res.stderr.lower()
