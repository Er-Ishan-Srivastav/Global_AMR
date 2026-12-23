from fastapi.testclient import TestClient

from amr_platform.assistant.schemas import AskRequest
from amr_platform.serving.api import app

client = TestClient(app)


def test_mock_status_discloses_synthetic_data(monkeypatch):
    monkeypatch.setenv("DATA_MODE", "mock")
    response = client.get("/v1/meta/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["data_is_synthetic"] is True
    assert payload["implemented_capabilities"]["who_glass_live_ingestion"] is False


def test_ncbi_indicator_is_not_fabricated_from_generic_feature_fixture(monkeypatch):
    monkeypatch.setenv("DATA_MODE", "mock")
    response = client.get("/v1/indicators", params={"source": "ncbi"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["records_status"] == "not_implemented"
    assert payload["records"] == []
    assert "asm_acc IS NOT NULL" in payload["grain_warning"]


def test_real_mode_does_not_return_mock_coverage(monkeypatch):
    monkeypatch.setenv("DATA_MODE", "real")
    response = client.get("/v1/coverage")
    assert response.status_code == 200
    payload = response.json()
    assert payload["records"] == []
    assert payload["records_status"] == "real_gold_reader_pending"


def test_real_mode_does_not_return_mock_anomaly_signals(monkeypatch):
    monkeypatch.setenv("DATA_MODE", "real")
    response = client.get("/v1/anomalies")
    assert response.status_code == 200
    payload = response.json()
    assert payload["signals"] == []
    assert payload["records_status"] == "real_model_output_pending"


def test_assistant_accepts_typed_frontend_dashboard_context():
    request = AskRequest(
        question="Explain this filtered view.",
        source="glass",
        country_iso3="ind",
        dashboard_context={
            "source": "glass",
            "country_iso3": "ind",
            "organism_id": "ECOLI",
            "antibiotic_class": "CARBAPENEM",
        },
    )
    assert request.country_iso3 == "IND"
    assert request.dashboard_context.organism_id == "ECOLI"
    assert request.dashboard_context.antibiotic_class == "CARBAPENEM"
