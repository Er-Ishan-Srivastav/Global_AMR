"""Synthetic regression tests for audit-remediation controls (zero raw-data dependency)."""

from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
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


def _write_real_gold_parquet(path: Path) -> str:
    schema = pa.schema(
        [pa.field("country_name", pa.string())],
        metadata={
            b"data_status": b"source",
            b"data_source": b"WHO_GLASS",
            b"source_release": b"GLASS-2026",
        },
    )
    pq.write_table(pa.Table.from_pylist([{"country_name": "India"}], schema=schema), path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_scorecard(
    gold_dir: Path,
    parquet_hashes: dict[str, str],
    *,
    built_at_utc: str | None = None,
    passed: bool = True,
    failed_name: str | None = None,
) -> Path:
    stamp = built_at_utc or (
        dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )
    checks = [
        dq.make_check(
            name,
            name != failed_name,
            "ok",
            "fail" if name == failed_name else "ok",
            "synthetic test check",
            "test_src",
        )
        for name in sorted(dq.MANDATORY_DQ_CHECKS)
    ]
    failed = [c["name"] for c in checks if not c["passed"]]
    card = {
        "scorecard_version": dq.SCORECARD_VERSION,
        "built_at_utc": stamp,
        "pipeline_run_id": "synthetic-test-run",
        "passed": passed and not failed,
        "checks_passed": len(checks) - len(failed),
        "checks_total": len(checks),
        "failed_checks": failed,
        "gold_artifact_sha256": parquet_hashes,
        "checks": checks,
    }
    out = gold_dir / "multisource_dq_scorecard.json"
    out.write_text(json.dumps(card), encoding="utf-8")
    return out


def _run_publish(
    gold_dir: Path, *extra_args: str, data_mode: str = "real"
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(REPO_ROOT / "scripts" / "publish_gold.py"),
            "--gold-dir",
            str(gold_dir),
            "--dry-run",
            *extra_args,
        ],
        env={**os.environ, "DATA_MODE": data_mode},
        capture_output=True,
        text=True,
        check=False,
    )


def test_publish_gold_missing_scorecard_blocks_publication(tmp_path: Path):
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    _write_real_gold_parquet(gold_dir / "clinical_trend.parquet")
    res = _run_publish(gold_dir, "--target", "local")
    assert res.returncode != 0
    assert "missing required dq scorecard" in res.stderr.lower()


def test_publish_gold_failed_scorecard_blocks_publication(tmp_path: Path):
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    sha = _write_real_gold_parquet(gold_dir / "clinical_trend.parquet")
    _write_scorecard(
        gold_dir,
        {"clinical_trend.parquet": sha},
        passed=False,
        failed_name="glass_amr_percentage_arithmetic",
    )
    res = _run_publish(gold_dir, "--target", "local")
    assert res.returncode != 0
    assert "did not pass" in res.stderr.lower()


def test_publish_gold_stale_scorecard_blocks_publication(tmp_path: Path):
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    sha = _write_real_gold_parquet(gold_dir / "clinical_trend.parquet")
    old_stamp = (
        (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=200))
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )
    _write_scorecard(gold_dir, {"clinical_trend.parquet": sha}, built_at_utc=old_stamp)
    res = _run_publish(gold_dir, "--target", "local")
    assert res.returncode != 0
    assert "stale" in res.stderr.lower()

    # Also block when Parquet SHA-256 changes after a fresh passing scorecard
    _write_scorecard(gold_dir, {"clinical_trend.parquet": "0" * 64})
    res_hash = _run_publish(gold_dir, "--target", "local")
    assert res_hash.returncode != 0
    assert "sha-256 mismatch" in res_hash.stderr.lower()


def test_publish_gold_passing_scorecard_permits_publication(tmp_path: Path):
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    sha = _write_real_gold_parquet(gold_dir / "clinical_trend.parquet")
    _write_scorecard(gold_dir, {"clinical_trend.parquet": sha})
    res = _run_publish(gold_dir, "--target", "local")
    assert res.returncode == 0, res.stderr
    assert "dq " in res.stdout.lower()


def test_manifest_missing_mandatory_entry_fails(tmp_path: Path):
    sample = tmp_path / "a.csv"
    sample.write_text("x\n1\n", encoding="utf-8")
    sha = hashlib.sha256(sample.read_bytes()).hexdigest()
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(f"source_id,sha256,row_count\nsrc_a,{sha},1\n", encoding="utf-8")
    checks = dq.verify_manifest_entries(
        manifest,
        tmp_path,
        {"src_a": "a.csv", "src_b": "b.csv"},
    )
    by_name = {c["name"]: c for c in checks}
    assert by_name["manifest_completeness_required_sources"]["passed"] is False
    assert "src_b" in by_name["manifest_completeness_required_sources"]["observed"]


def test_manifest_duplicate_entry_fails(tmp_path: Path):
    sample = tmp_path / "a.csv"
    sample.write_text("x\n1\n", encoding="utf-8")
    sha = hashlib.sha256(sample.read_bytes()).hexdigest()
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        f"source_id,sha256,row_count\nsrc_a,{sha},1\nsrc_a,{sha},1\n",
        encoding="utf-8",
    )
    checks = dq.verify_manifest_entries(manifest, tmp_path, {"src_a": "a.csv"})
    by_name = {c["name"]: c for c in checks}
    assert by_name["manifest_no_duplicate_source_ids"]["passed"] is False
    assert by_name["manifest_no_duplicate_source_ids"]["observed"] == {"src_a": 2}


def test_manifest_unknown_source_fails_unless_optional(tmp_path: Path):
    sample = tmp_path / "a.csv"
    sample.write_text("x\n1\n", encoding="utf-8")
    sha = hashlib.sha256(sample.read_bytes()).hexdigest()
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(
        f"source_id,sha256,row_count\nsrc_a,{sha},1\nstray_src,{sha},1\nopt_src,{sha},1\n",
        encoding="utf-8",
    )
    checks = dq.verify_manifest_entries(
        manifest,
        tmp_path,
        {"src_a": "a.csv"},
        optional_source_ids=frozenset({"opt_src"}),
    )
    by_name = {c["name"]: c for c in checks}
    assert by_name["manifest_no_unknown_source_ids"]["passed"] is False
    assert by_name["manifest_no_unknown_source_ids"]["observed"] == ["stray_src"]
    assert by_name["manifest_unknown_source_stray_src"]["passed"] is False
    assert by_name["manifest_optional_skipped_opt_src"]["passed"] is True
    assert by_name["manifest_optional_skipped_opt_src"]["status"] == "skipped_optional"


def test_manifest_missing_checksum_fails(tmp_path: Path):
    sample = tmp_path / "a.csv"
    sample.write_text("x\n1\n", encoding="utf-8")
    manifest = tmp_path / "manifest.csv"
    manifest.write_text("source_id,sha256,row_count\nsrc_a,,1\n", encoding="utf-8")
    checks = dq.verify_manifest_entries(manifest, tmp_path, {"src_a": "a.csv"})
    by_name = {c["name"]: c for c in checks}
    assert by_name["manifest_sha256_src_a"]["passed"] is False
    assert by_name["manifest_sha256_src_a"]["observed"] == "missing"


def test_manifest_missing_tabular_row_count_fails(tmp_path: Path):
    sample = tmp_path / "a.csv"
    sample.write_text("x\n1\n", encoding="utf-8")
    sha = hashlib.sha256(sample.read_bytes()).hexdigest()
    manifest = tmp_path / "manifest.csv"
    manifest.write_text(f"source_id,sha256,row_count\nsrc_a,{sha},\n", encoding="utf-8")
    checks = dq.verify_manifest_entries(manifest, tmp_path, {"src_a": "a.csv"})
    by_name = {c["name"]: c for c in checks}
    assert by_name["manifest_row_count_src_a"]["passed"] is False
    assert by_name["manifest_row_count_src_a"]["observed"] == "missing"


def test_synthetic_flag_cannot_bypass_real_publication_controls(tmp_path: Path):
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    _write_real_gold_parquet(gold_dir / "clinical_trend.parquet")

    res_real = _run_publish(gold_dir, "--target", "local", "--allow-synthetic", data_mode="real")
    assert res_real.returncode != 0
    assert "must never bypass" in res_real.stderr.lower()

    res_hf = _run_publish(
        gold_dir,
        "--target",
        "huggingface",
        "--allow-synthetic",
        "--hf-repo",
        "org/test",
        data_mode="real",
    )
    assert res_hf.returncode != 0
    assert "forbidden" in res_hf.stderr.lower()


def test_publish_gold_missing_required_manifest_blocks_and_valid_passes(tmp_path: Path):
    import publish_gold as pg

    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    pq_path = gold_dir / "clinical_trend.parquet"
    pq_sha = _write_real_gold_parquet(pq_path)
    manifest_path = tmp_path / "source_manifest.csv"
    manifest_path.write_text("source_id,sha256,row_count\n", encoding="utf-8")
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()

    sc_path = _write_scorecard(gold_dir, {"clinical_trend.parquet": pq_sha})
    card = json.loads(sc_path.read_text(encoding="utf-8"))
    card["manifest_sha256"] = manifest_sha
    sc_path.write_text(json.dumps(card), encoding="utf-8")

    # Valid manifest + valid scorecard pass
    summary = pg.validate_dq_scorecard(
        gold_dir,
        [("clinical_trend.parquet", pq_path)],
        manifest_path=manifest_path,
    )
    assert summary["manifest_sha256"] == manifest_sha

    # Deleting the required manifest after generating a valid scorecard must fail closed
    manifest_path.unlink()
    with pytest.raises(ValueError, match="Required source manifest is missing"):
        pg.validate_dq_scorecard(
            gold_dir,
            [("clinical_trend.parquet", pq_path)],
            manifest_path=manifest_path,
        )


def test_publish_gold_duplicate_mandatory_check_blocks_publication(tmp_path: Path):
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()
    pq_sha = _write_real_gold_parquet(gold_dir / "clinical_trend.parquet")
    sc_path = _write_scorecard(gold_dir, {"clinical_trend.parquet": pq_sha})
    card = json.loads(sc_path.read_text(encoding="utf-8"))
    # Duplicate one mandatory check entry and adjust totals so only uniqueness fails
    dup_entry = dict(card["checks"][0])
    card["checks"].append(dup_entry)
    card["checks_total"] = len(card["checks"])
    card["checks_passed"] = len(card["checks"])
    sc_path.write_text(json.dumps(card), encoding="utf-8")

    res = _run_publish(gold_dir, "--target", "local")
    assert res.returncode != 0
    assert "duplicate mandatory check" in res.stderr.lower()
