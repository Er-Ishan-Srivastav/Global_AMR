"""Safe deterministic assistant fallback; live RAG/LLM tools are future integration work."""
from __future__ import annotations

import os

from amr_platform.assistant.schemas import AskRequest, AskResponse

NON_CLINICAL_CAVEAT = (
    "This platform supports surveillance exploration only. It does not provide diagnosis, "
    "patient-specific treatment recommendations, or antibiotic prescribing."
)

_CLINICAL_REQUEST_TERMS = (
    "which antibiotic",
    "what antibiotic should",
    "what medicine",
    "prescribe",
    "dosage",
    "dose for",
    "treat this patient",
    "diagnose me",
    "diagnosis for",
)


def answer_hub_question(payload: AskRequest) -> AskResponse:
    """Return a transparent mock-mode response without fabricating queried results."""
    question = payload.question.casefold()
    provider = os.environ.get("LLM_PROVIDER", "mock").casefold()
    data_mode = os.environ.get("DATA_MODE", "mock")

    if any(term in question for term in _CLINICAL_REQUEST_TERMS):
        return AskResponse(
            answer=(
                "I cannot recommend an antibiotic, dose, or patient-specific treatment. "
                "I can explain the surveillance definitions and population-level evidence "
                "available in the hub."
            ),
            citations=["docs/architecture.md#scientific-and-safety-constraints"],
            provider_mode="mock",
            data_mode=data_mode,
            limitations=[NON_CLINICAL_CAVEAT],
            requires_human_review=True,
        )

    return AskResponse(
        answer=(
            "The current assistant is running in deterministic mock mode. It can explain the "
            "platform's source definitions and analytical safeguards, but it has not yet queried "
            "a live Gold dataset or retrieved an indexed source document. WHO GLASS clinical "
            "resistance prevalence, NCBI genomic gene-hit frequency, and hospital-specific "
            "antibiogram indicators must remain separate because they use different data grains "
            "and denominators. For numeric answers, connect the approved DuckDB Gold views; for "
            "methodology answers, add versioned documentation to the RAG knowledge index."
        ),
        citations=[
            "docs/architecture.md",
            "docs/data_dictionary.md",
            "docs/source_manifest.csv",
        ],
        provider_mode="mock",
        data_mode=data_mode,
        limitations=[
            "No live RAG retrieval is configured.",
            "No live LLM provider is invoked by this mock implementation.",
            "Synthetic fixtures must not be interpreted as real surveillance findings.",
            NON_CLINICAL_CAVEAT,
        ],
    )
