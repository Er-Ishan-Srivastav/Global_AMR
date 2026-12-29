from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from fastapi.testclient import TestClient

from amr_platform.serving import duckdb as duckdb_serving
from amr_platform.serving.api import app
from amr_platform.serving.duckdb import query_allowlisted_gold, resolve_gold_uri

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_arbitrary_sql_serving_helper_is_removed():
    assert not hasattr(duckdb_serving, "query_gold")
    assert not hasattr(duckdb_serving, "_assert_safe_readonly_select")


def test_duckdb_resolve_gold_uri_and_allowlisted_query(tmp_path: Path, monkeypatch):
    with pytest.raises(ValueError):
        resolve_gold_uri("not_a_gold_table")

    table = pa.table({"country_name": ["India", "UK"], "year": [2024, 2024]})
    pq.write_table(table, tmp_path / "clinical_trend.parquet")

    monkeypatch.setenv("GOLD_STORAGE_BACKEND", "local")
    rows = query_allowlisted_gold("clinical_trend", limit=1, gold_dir=tmp_path)
    assert len(rows) == 1
    assert rows[0]["country_name"] == "India"

    filtered = query_allowlisted_gold(
        "clinical_trend",
        limit=10,
        filters={"country_name": "UK"},
        gold_dir=tmp_path,
    )
    assert len(filtered) == 1
    assert filtered[0]["country_name"] == "UK"

    with pytest.raises(ValueError, match="not allowlisted"):
        query_allowlisted_gold(
            "clinical_trend",
            filters={"evil_col; DROP TABLE x": "1"},
            gold_dir=tmp_path,
        )

    missing = query_allowlisted_gold("data_coverage", limit=10, gold_dir=tmp_path)
    assert missing == []

    monkeypatch.setenv("GOLD_STORAGE_BACKEND", "huggingface")
    monkeypatch.setenv("HF_DATASET_REPO", "global-amr/gold-test")
    uri = resolve_gold_uri("gold_clinical_glass")
    assert uri == "hf://datasets/global-amr/gold-test/v1/gold_clinical_glass.parquet"


def test_api_catalog_includes_earsnet_and_gold_endpoints_succeed():
    client = TestClient(app)
    resp = client.get("/v1/catalog")
    assert resp.status_code == 200
    ids = {row["id"] for row in resp.json()["sources"]}
    assert {"who_glass", "ecdc_earsnet", "ncbi_microbigge"}.issubset(ids)

    gold_resp = client.get("/v1/gold/clinical?limit=5")
    assert gold_resp.status_code == 200
    assert gold_resp.json()["table"] == "clinical_trend"


def test_publish_gold_blocks_unapproved_files_and_synthetic_parquet_for_hf(tmp_path: Path):
    script = REPO_ROOT / "scripts" / "publish_gold.py"
    gold_dir = tmp_path / "gold"
    gold_dir.mkdir()

    (gold_dir / "stray_notes.csv").write_text("a\n1\n", encoding="utf-8")
    env = {
        **os.environ,
        "DATA_MODE": "real",
        "HF_DATASET_REPO": "org/test-gold",
        "HF_TOKEN": "dummy",
    }
    bad_name = subprocess.run(
        [
            sys.executable,
            str(script),
            "--gold-dir",
            str(gold_dir),
            "--target",
            "huggingface",
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert bad_name.returncode != 0
    assert "non-allowlisted" in bad_name.stderr.lower()

    (gold_dir / "stray_notes.csv").unlink()
    schema = pa.schema(
        [pa.field("country_name", pa.string())],
        metadata={b"data_status": b"synthetic", b"data_source": b"WHO_GLASS"},
    )
    pq.write_table(
        pa.Table.from_pylist([{"country_name": "India"}], schema=schema),
        gold_dir / "clinical_trend.parquet",
    )
    bad_meta = subprocess.run(
        [
            sys.executable,
            str(script),
            "--gold-dir",
            str(gold_dir),
            "--target",
            "huggingface",
            "--dry-run",
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert bad_meta.returncode != 0
    assert "synthetic" in bad_meta.stderr.lower()


def test_repo_hygiene_no_starter_zip_hardcoded_bq_or_deprecated_contracts():
    assert not (REPO_ROOT / "Global_AMR_NCBI_Silver_Starter.zip").exists()
    assert not (REPO_ROOT / "download_global_amr.py").exists()
    assert (REPO_ROOT / "scripts" / "download_ncbi_bigquery_sample.py").is_file()
    assert not (REPO_ROOT / "contracts" / "gold_forecast.schema.json").exists()
    assert not (REPO_ROOT / "contracts" / "optional_wastewater_association.schema.json").exists()
    assert (REPO_ROOT / "docs" / "TEAM_QUICKSTART.md").is_file()
