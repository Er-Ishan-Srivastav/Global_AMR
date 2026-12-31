"""Unit & integration tests for multi-source Wave 1 parsers, Gold endpoints, and DQ guards."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from amr_platform.serving.api import app
from amr_platform.transforms.glass_parser import _col_index, _to_float, _to_int

GOLD_DIR = Path(__file__).resolve().parents[2] / "data" / "gold"


def test_glass_parser_helpers():
    assert _col_index("A1") == 0
    assert _col_index("Z99") == 25
    assert _col_index("AA1") == 26
    assert _to_int("42.0") == 42
    assert _to_int("NA") is None
    assert _to_int("") is None
    assert _to_float("12.34") == 12.34
    assert _to_float(None) is None


def test_multisource_api_endpoints_and_catalog_separation():
    client = TestClient(app)
    cat = client.get("/v1/catalog")
    assert cat.status_code == 200
    ids = {s["id"] for s in cat.json()["sources"]}
    assert {
        "ncbi_isolates",
        "ncbi_ast",
        "who_glass",
        "who_gho_amr",
        "who_gho_amc",
        "ecdc_earsnet",
        "bvbrc_genome_amr",
        "card_aro",
        "icmr_amrsn_pdfs",
        "vivli_atlas",
    }.issubset(ids)

    for route in (
        "/v1/gold/earsnet?limit=5",
        "/v1/gold/who-amr?limit=5",
        "/v1/gold/who-amc?limit=5",
        "/v1/gold/glass-amr-sample?limit=5",
        "/v1/gold/glass-amu-aware?limit=5",
        "/v1/gold/bvbrc?limit=5",
        "/v1/gold/card-aro?limit=5",
    ):
        resp = client.get(route)
        assert resp.status_code == 200, f"{route}: {resp.status_code} {resp.text}"
        body = resp.json()
        assert "grain" in body and "provenance" in body
        if (GOLD_DIR / f"{body['table']}.parquet").is_file():
            assert body["count"] > 0
            assert body["data_status"] == "source"
