from __future__ import annotations

import csv
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from amr_platform.ingestion.earsnet import normalize_earsnet_clinical
from amr_platform.serving.api import app, validate_runtime_security

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_api_startup_security_rejects_insecure_non_local_defaults(monkeypatch):
    # Local mode permits local defaults
    monkeypatch.setenv("AMR_ENV", "local")
    validate_runtime_security()

    # Production rejects wildcard CORS
    monkeypatch.setenv("AMR_ENV", "production")
    monkeypatch.setenv("CORS_ORIGINS", "*")
    monkeypatch.setenv("DATA_MODE", "real")
    monkeypatch.setenv("GOLD_STORAGE_BACKEND", "huggingface")
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        validate_runtime_security()

    # Production rejects http://localhost CORS
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    with pytest.raises(RuntimeError, match="HTTPS non-loopback"):
        validate_runtime_security()

    # Production rejects DATA_MODE=mock unless explicitly allowed
    monkeypatch.setenv("CORS_ORIGINS", "https://amr.example.org")
    monkeypatch.setenv("DATA_MODE", "mock")
    monkeypatch.delenv("ALLOW_MOCK_IN_PROD", raising=False)
    with pytest.raises(RuntimeError, match="DATA_MODE=mock is forbidden"):
        validate_runtime_security()

    # Production rejects default SeaweedFS dev keys
    monkeypatch.setenv("DATA_MODE", "real")
    monkeypatch.setenv("GOLD_STORAGE_BACKEND", "seaweedfs")
    monkeypatch.setenv("SEAWEED_API_ACCESS_KEY", "amr_api_key")
    monkeypatch.setenv("SEAWEED_API_SECRET_KEY", "amr_api_secret_change_me")
    with pytest.raises(RuntimeError, match="forbidden outside AMR_ENV=local"):
        validate_runtime_security()

    # Valid production config passes
    monkeypatch.setenv("GOLD_STORAGE_BACKEND", "huggingface")
    validate_runtime_security()


def test_earsnet_does_not_fabricate_missing_specimen_group(tmp_path: Path):
    raw = tmp_path / "earsnet_no_specimen.csv"
    raw.write_text(
        "HealthTopic,Population,Indicator,Unit,Time,RegionCode,RegionName,NumValue\n"
        "Antimicrobial resistance,Escherichia coli|Carbapenems,"
        '"R - resistant isolates, percentage",%,2023,FR,France,0.4\n',
        encoding="utf-8",
    )
    out = tmp_path / "out_none.csv"
    normalize_earsnet_clinical(raw, out, source_release="EARS-NET-2024")
    with out.open(encoding="utf-8", newline="") as handle:
        row = next(csv.DictReader(handle))
    assert row["specimen_group"] == ""

    out_explicit = tmp_path / "out_explicit.csv"
    normalize_earsnet_clinical(
        raw,
        out_explicit,
        source_release="EARS-NET-2024",
        default_specimen_group="BLOOD_OR_CSF",
    )
    with out_explicit.open(encoding="utf-8", newline="") as handle:
        row_exp = next(csv.DictReader(handle))
    assert row_exp["specimen_group"] == "BLOOD_OR_CSF"


def test_gold_endpoints_expose_serving_contract_metadata():
    client = TestClient(app)
    for endpoint, expected_table in (
        ("/v1/gold/clinical", "clinical_trend"),
        ("/v1/gold/genomic", "genomic_gene_summary"),
        ("/v1/gold/coverage", "data_coverage"),
    ):
        resp = client.get(f"{endpoint}?limit=5")
        assert resp.status_code == 200
        body = resp.json()
        assert body["table"] == expected_table
        assert "grain" in body and body["grain"]
        assert "storage_backend" in body
        assert "data_mode" in body


def test_phase0_acceptance_docs_and_status_consistency():
    assert (REPO_ROOT / "docs" / "PHASE0_ACCEPTANCE_EVIDENCE.md").is_file()
    assert (REPO_ROOT / "docs" / "serving_contract.md").is_file()
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "PRE--IMPLEMENTATION" not in readme
    assert "STAGE-PHASE_0_COMPLETE" in readme
    quickstart = (REPO_ROOT / "docs" / "TEAM_QUICKSTART.md").read_text(encoding="utf-8")
    assert "init_seaweedfs_table_policy.py" in quickstart
