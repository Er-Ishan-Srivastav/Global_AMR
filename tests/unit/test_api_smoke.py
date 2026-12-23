from fastapi.testclient import TestClient

from amr_platform.serving.api import app

client = TestClient(app)


def test_health_endpoint_exposes_mock_mode_by_default():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["data_mode"] in {"mock", "real"}


def test_catalog_endpoint_keeps_source_grains_explicit():
    response = client.get("/v1/catalog")
    assert response.status_code == 200
    sources = {row["id"]: row for row in response.json()["sources"]}
    assert "country x year" in sources["who_glass"]["grain"].lower()
    assert "assembled isolate" in sources["ncbi_microbigge"]["grain"].lower()


def test_assistant_endpoint_returns_mock_disclosure():
    response = client.post(
        "/v1/ask",
        json={"question": "Explain how clinical and genomic AMR indicators differ."},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider_mode"] == "mock"
    assert any("No live RAG retrieval" in item for item in payload["limitations"])


def test_assistant_endpoint_refuses_patient_specific_prescribing():
    response = client.post(
        "/v1/ask",
        json={"question": "Which antibiotic should be prescribed to this patient?"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["requires_human_review"] is True
    assert "cannot recommend an antibiotic" in payload["answer"].lower()
