from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from amr_platform.ingestion.earsnet import normalize_earsnet_clinical
from amr_platform.ingestion.geography import resolve_country_iso3
from amr_platform.ingestion.provenance import detect_synthetic_inputs
from amr_platform.serving.duckdb import validate_s3_credentials
from amr_platform.transforms.gold import build_gold

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_docker_compose_binds_seaweedfs_and_api_to_loopback():
    compose = (REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    for port in ("8333", "8181", "8888", "9333"):
        assert f'"127.0.0.1:{port}:{port}"' in compose
        assert f'"{port}:{port}"' not in compose
    assert '"${API_BIND_HOST:-127.0.0.1}:8000:8000"' in compose


def test_seaweedfs_iam_separates_admin_spark_writer_and_readonly_api():
    iam = json.loads((REPO_ROOT / "config" / "seaweedfs_iam.json").read_text(encoding="utf-8"))
    by_name = {entry["name"]: entry for entry in iam["identities"]}
    assert {"amr_local_admin", "amr_spark_writer", "amr_api_reader"}.issubset(by_name)
    assert "Admin" not in by_name["amr_spark_writer"]["actions"]
    assert "Write" in by_name["amr_spark_writer"]["actions"]
    assert set(by_name["amr_api_reader"]["actions"]) == {"Read", "List"}


def test_default_s3_credentials_rejected_outside_local_env(monkeypatch):
    monkeypatch.setenv("AMR_ENV", "local")
    validate_s3_credentials("amr_api_key", "amr_api_secret_change_me", "http://seaweedfs:8333")

    monkeypatch.setenv("AMR_ENV", "production")
    with pytest.raises(RuntimeError, match="forbidden outside AMR_ENV=local"):
        validate_s3_credentials("amr_api_key", "amr_api_secret_change_me", "http://seaweedfs:8333")

    monkeypatch.setenv("AMR_ENV", "local")
    with pytest.raises(RuntimeError, match="forbidden outside AMR_ENV=local"):
        validate_s3_credentials("amr_api_key", "amr_api_secret_change_me", "https://s3.example.org")


def test_publish_gold_enforces_path_allowlist_for_local_rejects_nested_and_omits_abs_path(
    tmp_path: Path,
):
    script = REPO_ROOT / "scripts" / "publish_gold.py"
    env = {**os.environ, "DATA_MODE": "real"}

    # 1. Local target rejects unapproved files too
    gold_bad = tmp_path / "gold_bad"
    gold_bad.mkdir()
    (gold_bad / "stray.csv").write_text("a\n1\n", encoding="utf-8")
    res_bad = subprocess.run(
        [
            sys.executable,
            str(script),
            "--gold-dir",
            str(gold_bad),
            "--target",
            "local",
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert res_bad.returncode != 0
    assert "non-allowlisted" in res_bad.stderr.lower()

    # 2. Nested path with allowlisted basename is still rejected
    gold_nested = tmp_path / "gold_nested"
    (gold_nested / "sub").mkdir(parents=True)
    schema = pa.schema(
        [pa.field("country_name", pa.string())],
        metadata={
            b"data_status": b"source",
            b"data_source": b"WHO_GLASS",
            b"source_release": b"GLASS-2026",
        },
    )
    pq.write_table(
        pa.Table.from_pylist([{"country_name": "India"}], schema=schema),
        gold_nested / "sub" / "clinical_trend.parquet",
    )
    res_nested = subprocess.run(
        [
            sys.executable,
            str(script),
            "--gold-dir",
            str(gold_nested),
            "--target",
            "local",
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert res_nested.returncode != 0
    assert "sub/clinical_trend.parquet" in res_nested.stderr

    # 3. Valid local release omits absolute source_gold_directory & records source_releases
    gold_ok = tmp_path / "gold_ok"
    gold_ok.mkdir()
    clinical_pq = gold_ok / "clinical_trend.parquet"
    pq.write_table(
        pa.Table.from_pylist([{"country_name": "India"}], schema=schema),
        clinical_pq,
    )
    import datetime as dt
    import hashlib

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import run_multisource_dq as dq

    now_iso = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    pq_sha = hashlib.sha256(clinical_pq.read_bytes()).hexdigest()
    checks = [
        dq.make_check(name, True, "ok", "ok", "synthetic test fixture", "test_src")
        for name in sorted(dq.MANDATORY_DQ_CHECKS)
    ]
    (gold_ok / "multisource_dq_scorecard.json").write_text(
        json.dumps(
            {
                "scorecard_version": dq.SCORECARD_VERSION,
                "built_at_utc": now_iso,
                "pipeline_run_id": "test-run-id",
                "passed": True,
                "checks_passed": len(checks),
                "checks_total": len(checks),
                "failed_checks": [],
                "gold_artifact_sha256": {"clinical_trend.parquet": pq_sha},
                "checks": checks,
            }
        ),
        encoding="utf-8",
    )
    out_dir = tmp_path / "releases"
    res_ok = subprocess.run(
        [
            sys.executable,
            str(script),
            "--gold-dir",
            str(gold_ok),
            "--output-dir",
            str(out_dir),
            "--target",
            "local",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert res_ok.returncode == 0, res_ok.stderr
    rel_dirs = list(out_dir.iterdir())
    assert len(rel_dirs) == 1
    meta = json.loads((rel_dirs[0] / "release_metadata.json").read_text(encoding="utf-8"))
    assert "source_gold_directory" not in meta
    assert meta["source_releases"]["clinical_trend.parquet"]["source_release"] == "GLASS-2026"
    assert meta["dq_scorecard_validation"]["checks_passed"] == len(checks)

    # 4. Symlinks inside gold dir are rejected
    gold_sym = tmp_path / "gold_sym"
    gold_sym.mkdir()
    try:
        (gold_sym / "clinical_trend.parquet").symlink_to(gold_ok / "clinical_trend.parquet")
    except OSError:
        return
    res_sym = subprocess.run(
        [
            sys.executable,
            str(script),
            "--gold-dir",
            str(gold_sym),
            "--target",
            "local",
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert res_sym.returncode != 0
    assert "symlink" in res_sym.stderr.lower()


def test_multiformat_synthetic_detection_blocks_parquet_and_jsonl(tmp_path: Path):
    jsonl_file = tmp_path / "synth.jsonl"
    jsonl_file.write_text('{"id":"1","source_release":"mock_release_1"}\n', encoding="utf-8")
    assert detect_synthetic_inputs([jsonl_file]) == [str(jsonl_file)]

    pq_file = tmp_path / "synth.parquet"
    schema = pa.schema(
        [pa.field("isolate_id", pa.string())],
        metadata={b"data_status": b"synthetic"},
    )
    pq.write_table(pa.Table.from_pylist([{"isolate_id": "S1"}], schema=schema), pq_file)
    assert detect_synthetic_inputs([pq_file]) == [str(pq_file)]

    script = REPO_ROOT / "scripts" / "register_raw_source.py"
    bad = subprocess.run(
        [
            sys.executable,
            str(script),
            "--raw-file",
            str(pq_file),
            "--source-id",
            "bad_pq",
            "--source-url",
            "local",
            "--release-version",
            "0",
            "--licence",
            "none",
            "--manifest",
            str(tmp_path / "manifest.csv"),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert bad.returncode != 0


def test_earsnet_strict_int_rejects_decimals_and_maps_iso2_and_quarantines_unknowns(
    tmp_path: Path,
):
    assert resolve_country_iso3("FR", "France")[:2] == ("FRA", "MAPPED_ISO2")
    assert resolve_country_iso3("EL", "Greece")[:2] == ("GRC", "MAPPED_ISO2")
    assert resolve_country_iso3("UK", "United Kingdom")[:2] == ("GBR", "MAPPED_ISO2")
    assert resolve_country_iso3("EU/EEA", "EU/EEA")[:2] == (None, "QUARANTINE_REGIONAL_AGGREGATE")
    assert resolve_country_iso3("ZZ", "Atlantis")[:2] == (None, "QUARANTINE_UNMAPPED_GEO")

    bad_decimal = tmp_path / "decimal_count.csv"
    bad_decimal.write_text(
        "country_name,country_code,year,pathogen,antimicrobial,tested_count\n"
        "France,FR,2023,Escherichia coli,Carbapenems,12.7\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="strict integer"):
        normalize_earsnet_clinical(bad_decimal, tmp_path / "bad_out.csv")

    geo_csv = tmp_path / "geo_earsnet.csv"
    geo_csv.write_text(
        "country_name,country_code,year,pathogen,antimicrobial,tested_count\n"
        "Greece,EL,2023,Klebsiella pneumoniae,Carbapenems,450\n"
        "EU/EEA,EU/EEA,2023,Klebsiella pneumoniae,Carbapenems,5000\n",
        encoding="utf-8",
    )
    out_csv = tmp_path / "geo_out.csv"
    res = normalize_earsnet_clinical(geo_csv, out_csv, source_release="EARS-2024")
    assert res["quarantined_geo_rows"] == 1
    with out_csv.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows[0]["country_code"] == "GRC"
    assert rows[0]["country_code_raw"] == "EL"
    assert rows[1]["country_code"] == ""
    assert rows[1]["geo_mapping_status"] == "QUARANTINE_REGIONAL_AGGREGATE"


def test_ncbi_gold_denominator_preserves_zero_hit_eligible_isolates(tmp_path: Path):
    clinical_csv = tmp_path / "clinical.csv"
    clinical_csv.write_text(
        "country_name,country_code,year,pathogen,antimicrobial,specimen_group,"
        "resistant_count,tested_count,source_release\n"
        "India,IND,2024,Klebsiella pneumoniae,Meropenem,BLOOD,60,100,GLASS-2026\n",
        encoding="utf-8",
    )
    meta = {b"data_source": b"NCBI_Pathogen_Detection", b"source_release": b"PDG-2026-12"}
    iso_schema = pa.schema(
        [
            pa.field("isolate_id", pa.string()),
            pa.field("organism_name", pa.string()),
            pa.field("country_code", pa.string()),
            pa.field("collection_year", pa.int64()),
            pa.field("collection_date", pa.string()),
            pa.field("asm_acc", pa.string()),
            pa.field("assembly_eligible", pa.bool_()),
        ],
        metadata=meta,
    )
    # 2 hit + 3 zero-hit eligible assembled isolates + 1 ineligible (no asm_acc) = 5 eligible
    isolates = [
        ("I1", "Klebsiella pneumoniae", "IND", 2024, "2024-01-01", "GCA_1", True),
        ("I2", "Klebsiella pneumoniae", "IND", 2024, "2024-01-02", "GCA_2", True),
        ("I3", "Klebsiella pneumoniae", "IND", 2024, "2024-01-03", "GCA_3", True),
        ("I4", "Klebsiella pneumoniae", "IND", 2024, "2024-01-04", "GCA_4", True),
        ("I5", "Klebsiella pneumoniae", "IND", 2024, "2024-01-05", "GCA_5", True),
        ("I6", "Klebsiella pneumoniae", "IND", 2024, "2024-01-06", None, False),
    ]
    iso_rows = [
        dict(
            zip(
                (
                    "isolate_id",
                    "organism_name",
                    "country_code",
                    "collection_year",
                    "collection_date",
                    "asm_acc",
                    "assembly_eligible",
                ),
                r,
            )
        )
        for r in isolates
    ]
    iso_pq = tmp_path / "silver_isolates.parquet"
    pq.write_table(pa.Table.from_pylist(iso_rows, schema=iso_schema), iso_pq)

    find_schema = pa.schema(
        [
            pa.field("isolate_id", pa.string()),
            pa.field("gene_symbol", pa.string()),
            pa.field("is_amr_gene_finding", pa.bool_()),
        ],
        metadata=meta,
    )
    find_rows = [
        {"isolate_id": "I1", "gene_symbol": "blaNDM-1", "is_amr_gene_finding": True},
        {"isolate_id": "I2", "gene_symbol": "blaNDM-1", "is_amr_gene_finding": True},
        {"isolate_id": "I6", "gene_symbol": "blaNDM-1", "is_amr_gene_finding": True},
    ]
    find_pq = tmp_path / "silver_findings.parquet"
    pq.write_table(pa.Table.from_pylist(find_rows, schema=find_schema), find_pq)

    gold_out = tmp_path / "gold"
    build_gold(clinical_csv, iso_pq, find_pq, gold_out, data_mode="real")
    genomic = pq.read_table(gold_out / "genomic_gene_summary.parquet").to_pylist()
    assert len(genomic) == 1
    assert genomic[0]["detections"] == 2
    assert genomic[0]["eligible_isolates"] == 5
    assert abs(genomic[0]["detection_rate"] - 0.4) < 1e-9
