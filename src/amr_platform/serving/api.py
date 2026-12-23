"""Read-only FastAPI interface for Global AMR Data Hub."""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from amr_platform.assistant.agent import answer_hub_question
from amr_platform.assistant.schemas import AskRequest, AskResponse
from amr_platform.config import PROJECT_ROOT, load_config, resolve_data_path

limiter = Limiter(key_func=get_remote_address)
app = FastAPI(
    title="Global AMR Data Hub API",
    version="0.2.0",
    description=(
        "Read-only surveillance exploration API. Clinical, hospital and genomic metrics "
        "remain at separate analytical grains."
    ),
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

origins = [
    item.strip()
    for item in os.environ.get(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if item.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def _read_jsonl(relative_path: str) -> list[dict[str, Any]]:
    path = PROJECT_ROOT / relative_path
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _read_feature_rows() -> list[dict[str, str]]:
    config = load_config()
    fixture = resolve_data_path(config, "mock_gold_fixture")
    if not fixture.is_file():
        return []
    with fixture.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "data_mode": os.environ.get("DATA_MODE", "mock"),
        "storage_backend": os.environ.get("GOLD_STORAGE_BACKEND", "local"),
        "llm_provider": os.environ.get("LLM_PROVIDER", "mock"),
    }


@app.get("/v1/meta/status")
def meta_status() -> dict[str, Any]:
    return {
        "platform": "Global AMR Data Hub",
        "version": app.version,
        "data_mode": os.environ.get("DATA_MODE", "mock"),
        "storage_backend": os.environ.get("GOLD_STORAGE_BACKEND", "local"),
        "assistant_provider": os.environ.get("LLM_PROVIDER", "mock"),
        "disclaimer": (
            "Synthetic fixture mode is the default until real Gold marts are published. "
            "Review flags are not outbreak predictions; no diagnosis or prescribing."
        ),
    }


@app.get("/v1/catalog")
def get_catalog() -> dict[str, Any]:
    return {
        "sources": [
            {
                "id": "who_glass",
                "name": "WHO GLASS-AMR / AMC",
                "grain": "Country x year x organism x antibiotic x specimen",
                "phase": "Core",
            },
            {
                "id": "ncbi_microbigge",
                "name": "NCBI Pathogen Detection / MicroBIGG-E",
                "grain": "Assembled isolate x AMR gene finding x contig",
                "phase": "Core",
            },
            {
                "id": "card_aro",
                "name": "CARD / ARO",
                "grain": "Reference vocabulary and ontology mappings",
                "phase": "Reference",
            },
            {
                "id": "armd",
                "name": "ARMD de-identified hospital benchmark",
                "grain": "Hospital/site x ward x period",
                "phase": "Optional extension",
            },
        ]
    }


@app.get("/v1/coverage")
def get_coverage() -> dict[str, Any]:
    return {
        "data_mode": os.environ.get("DATA_MODE", "mock"),
        "records": _read_jsonl("contracts/mock/gold/data_coverage.jsonl"),
    }


@app.get("/v1/indicators")
def get_indicators(
    source: str = Query(default="glass", pattern="^(glass|ncbi)$"),
    country_iso3: str | None = Query(default=None, min_length=3, max_length=3),
    organism_id: str | None = None,
    antibiotic_class: str | None = None,
    limit: int = Query(default=200, ge=1, le=2000),
) -> dict[str, Any]:
    rows = _read_feature_rows()
    results: list[dict[str, Any]] = []
    for row in rows:
        if country_iso3 and row.get("country_iso3") != country_iso3.upper():
            continue
        if organism_id and row.get("organism_id") != organism_id.upper():
            continue
        if antibiotic_class and row.get("antibiotic_class") != antibiotic_class.upper():
            continue
        if source == "glass":
            results.append(
                {
                    "country_iso3": row.get("country_iso3"),
                    "country_name": row.get("country_name"),
                    "year": int(row["year"]),
                    "organism_id": row.get("organism_id"),
                    "organism_name": row.get("organism_name"),
                    "antibiotic_class": row.get("antibiotic_class"),
                    "antibiotic_class_name": row.get("antibiotic_class_name"),
                    "resistance_prevalence": float(row["resistance_prevalence"]),
                    "tested_n": int(row["tested_n"]),
                    "data_confidence": row.get("data_confidence"),
                    "data_source": row.get("data_source"),
                }
            )
        else:
            results.append(
                {
                    "country_iso3": row.get("country_iso3"),
                    "country_name": row.get("country_name"),
                    "year": int(row["year"]),
                    "organism_id": row.get("organism_id"),
                    "organism_name": row.get("organism_name"),
                    "antibiotic_class": row.get("antibiotic_class"),
                    "antibiotic_class_name": row.get("antibiotic_class_name"),
                    "gene_detect_freq": float(row["gene_detect_freq"]),
                    "eligible_isolates": int(row["n_isolates"]),
                    "data_confidence": row.get("data_confidence"),
                    "data_source": row.get("data_source"),
                }
            )
        if len(results) >= limit:
            break

    return {
        "source": source,
        "data_mode": os.environ.get("DATA_MODE", "mock"),
        "grain_warning": (
            "Clinical resistance prevalence and genomic gene-hit frequency use different "
            "denominators and must not be directly merged."
        ),
        "count": len(results),
        "records": results,
    }


@app.get("/v1/anomalies")
def get_anomalies() -> dict[str, Any]:
    return {
        "signals": _read_jsonl("contracts/mock/gold/gold_anomaly_signals.jsonl"),
        "caveat": "Review-priority signals only; not validated outbreak predictions.",
    }


@app.post("/v1/ask", response_model=AskResponse)
@limiter.limit("15/minute")
def ask_hub(request: Request, payload: AskRequest) -> AskResponse:
    return answer_hub_question(payload)
