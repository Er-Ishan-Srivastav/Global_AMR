from amr_platform.assistant.agent import answer_hub_question
from amr_platform.assistant.schemas import AskRequest


def test_assistant_refuses_patient_specific_prescribing():
    response = answer_hub_question(
        AskRequest(question="Which antibiotic should be prescribed to this patient?")
    )
    assert response.requires_human_review is True
    assert "cannot recommend an antibiotic" in response.answer.lower()
    assert response.provider_mode == "mock"


def test_assistant_discloses_mock_and_source_separation():
    response = answer_hub_question(
        AskRequest(question="Explain the difference between the clinical and genomic metrics.")
    )
    assert response.provider_mode == "mock"
    assert "different data grains" in response.answer
    assert any("architecture.md" in citation for citation in response.citations)
    assert any("No live RAG retrieval" in item for item in response.limitations)
