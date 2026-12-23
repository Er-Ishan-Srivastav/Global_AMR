"""Read-only FastAPI interface for Global AMR Data Hub."""
import json
import os
from typing import Any

import duckdb
from fastapi import Body, FastAPI, Query, Request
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
    version="0.3.0",
    description=(
        "Read-only surveillance exploration API. Clinical, hospital and genomic metrics "
        "remain at separate analytical grains. Synthetic fixtures are explicitly non-evidence."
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


def _query_mock_feature_rows(
    country_iso3: str | None,
    organism_id: str | None,
    antibiotic_class: str | None,
    limit: int,
) -> list[dict[str, Any]]:
    """Query synthetic development rows. Never reinterpret this fixture as NCBI evidence."""
    config = load_config()
    fixture = resolve_data_path(config, "mock_gold_fixture")
    if not fixture.is_file():
        return []

    memory_limit = os.environ.get(
        "AMR_DUCKDB_MEMORY_LIMIT",
        config.get("serving", {}).get("duckdb_memory_limit", "2GB"),
    )
    escaped_path = fixture.resolve().as_posix().replace("'", "''")
    clauses: list[str] = []
    parameters: list[Any] = []
    for column, value in (
        ("country_iso3", country_iso3.upper() if country_iso3 else None),
        ("organism_id", organism_id.upper() if organism_id else None),
        ("antibiotic_class", antibiotic_class.upper() if antibiotic_class else None),
    ):
        if value:
            clauses.append(f"{column} = ?")
            parameters.append(value)

    where_sql = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    query = (
        f"SELECT * FROM read_csv_auto('{escaped_path}', header = true)"
        f"{where_sql} ORDER BY year LIMIT ?"
    )
    parameters.append(limit)
    with duckdb.connect(
        database=":memory:",
        config={"memory_limit": str(memory_limit)},
    ) as connection:
        frame = connection.execute(query, parameters).fetchdf()
    return frame.to_dict(orient="records")


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "data_mode": os.environ.get("DATA_MODE", "mock").casefold(),
        "storage_backend": os.environ.get("GOLD_STORAGE_BACKEND", "local"),
        "llm_provider": os.environ.get("LLM_PROVIDER", "mock"),
    }


@app.get("/v1/meta/status")
def meta_status() -> dict[str, Any]:
    mode = os.environ.get("DATA_MODE", "mock").casefold()
    return {
        "platform": "Global AMR Data Hub",
        "version": app.version,
        "data_mode": mode,
        "data_is_synthetic": mode != "real",
        "storage_backend": os.environ.get("GOLD_STORAGE_BACKEND", "local"),
        "assistant_provider": os.environ.get("LLM_PROVIDER", "mock"),
        "implemented_capabilities": {
            "mock_fixture_explorer": True,
            "who_glass_live_ingestion": False,
            "ncbi_live_ingestion": False,
            "spark_iceberg_pipeline": False,
            "gold_marts": False,
            "r2_gold_read_through": False,
            "grounded_llm": False,
        },
        "disclaimer": (
            "Synthetic fixture mode is the default until validated real Gold marts are published. "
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
                "phase": "Wave 1 core",
                "implementation_status": "adapter pending",
            },
            {
                "id": "ncbi_microbigge",
                "name": "NCBI Pathogen Detection / MicroBIGG-E",
                "grain": "Assembled isolate x AMR gene finding x contig",
                "phase": "Wave 1 core",
                "implementation_status": "adapter pending",
            },
            {
                "id": "card_aro",
                "name": "CARD / ARO",
                "grain": "Reference vocabulary and ontology mappings",
                "phase": "Wave 1 reference",
                "implementation_status": "loader pending",
            },
            {
                "id": "armd",
                "name": "ARMD de-identified hospital benchmark",
                "grain": "Hospital/site x ward x period",
                "phase": "Wave 2 optional",
                "implementation_status": "not implemented",
            },
        ]
    }


@app.get("/v1/coverage")
def get_coverage() -> dict[str, Any]:
    mode = os.environ.get("DATA_MODE", "mock").casefold()
    return {
        "data_mode": mode,
        "data_is_synthetic": mode != "real",
        "records": _read_jsonl("contracts/mock/gold/data_coverage.jsonl") if mode != "real" else [],
        "records_status": "synthetic_fixture" if mode != "real" else "real_gold_reader_pending",
    }


@app.get("/v1/indicators")
def get_indicators(
    source: str = Query(default="glass", pattern="^(glass|ncbi)$"),
    country_iso3: str | None = Query(default=None, min_length=3, max_length=3),
    organism_id: str | None = None,
    antibiotic_class: str | None = None,
    limit: int = Query(default=200, ge=1, le=2000),
) -> dict[str, Any]:
    mode = os.environ.get("DATA_MODE", "mock").casefold()
    if source == "ncbi":
        return {
            "source": "ncbi",
            "data_mode": mode,
            "data_is_synthetic": mode != "real",
            "records_status": "not_implemented",
            "grain_warning": (
                "NCBI gene-hit frequency is unavailable until eligible assembled-isolate "
                "denominators (asm_acc IS NOT NULL) are left-joined to MicroBIGG-E AMR findings."
            ),
            "count": 0,
            "records": [],
        }

    if mode == "real":
        return {
            "source": "glass",
            "data_mode": mode,
            "data_is_synthetic": False,
            "records_status": "real_gold_reader_pending",
            "grain_warning": "No real WHO GLASS Gold reader has been registered yet.",
            "count": 0,
            "records": [],
        }

    rows = _query_mock_feature_rows(country_iso3, organism_id, antibiotic_class, limit)
    results: list[dict[str, Any]] = []
    for row in rows:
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
                "data_source": "synthetic_fixture",
            }
        )

    return {
        "source": "glass",
        "data_mode": mode,
        "data_is_synthetic": True,
        "records_status": "synthetic_fixture",
        "grain_warning": (
            "Synthetic UI fixture only. These records are not WHO GLASS observations and "
            "must not be cited as surveillance evidence."
        ),
        "count": len(results),
        "records": results,
    }


@app.get("/v1/anomalies")
def get_anomalies() -> dict[str, Any]:
    mode = os.environ.get("DATA_MODE", "mock").casefold()
    return {
        "data_mode": mode,
        "data_is_synthetic": mode != "real",
        "signals": _read_jsonl("contracts/mock/gold/gold_anomaly_signals.jsonl") if mode != "real" else [],
        "records_status": "synthetic_fixture" if mode != "real" else "real_model_output_pending",
        "caveat": "Review-priority signals only; not validated outbreak predictions.",
    }


@app.post("/v1/ask", response_model=AskResponse)
@limiter.limit("15/minute")
def ask_hub(request: Request, payload: AskRequest = Body(...)) -> AskResponse:
    return answer_hub_question(payload)
