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


def _query_feature_rows(
    country_iso3: str | None,
    organism_id: str | None,
    antibiotic_class: str | None,
    limit: int,
) -> list[dict[str, Any]]:
    """Query the deterministic Gold-feature CSV through DuckDB using bound filters."""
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


def _gold_parquet_query(filename: str, limit: int) -> list[dict[str, Any]]:
    """Read a single curated Gold Parquet table with a bounded read-only query."""
    config = load_config()
    gold_dir = resolve_data_path(config, "gold")
    path = (gold_dir / filename).resolve()
    if gold_dir.resolve() not in path.parents or not path.is_file():
        return []
    escaped = path.as_posix().replace("'", "''")
    memory_limit = os.environ.get(
        "AMR_DUCKDB_MEMORY_LIMIT",
        config.get("serving", {}).get("duckdb_memory_limit", "2GB"),
    )
    with duckdb.connect(database=":memory:", config={"memory_limit": str(memory_limit)}) as db:
        return db.execute(
            f"SELECT * FROM read_parquet('{escaped}') LIMIT ?", [limit]
        ).fetchdf().to_dict(orient="records")


@app.get("/v1/gold/clinical")
def get_gold_clinical(limit: int = Query(default=200, ge=1, le=2000)) -> dict[str, Any]:
    """Return clinical Gold rows; clinical grain is not merged with genomic grain."""
    records = _gold_parquet_query("clinical_trend.parquet", limit)
    return {"table": "clinical_trend", "count": len(records), "records": records,
            "data_mode": os.environ.get("DATA_MODE", "mock")}


@app.get("/v1/gold/genomic")
def get_gold_genomic(limit: int = Query(default=200, ge=1, le=2000)) -> dict[str, Any]:
    """Return genomic Gold rows with eligible-assembled-isolate denominators."""
    records = _gold_parquet_query("genomic_gene_summary.parquet", limit)
    return {"table": "genomic_gene_summary", "count": len(records), "records": records,
            "data_mode": os.environ.get("DATA_MODE", "mock")}


@app.get("/v1/gold/coverage")
def get_gold_coverage(limit: int = Query(default=200, ge=1, le=2000)) -> dict[str, Any]:
    """Return source coverage separately from clinical and genomic outcome measures."""
    records = _gold_parquet_query("data_coverage.parquet", limit)
    return {"table": "data_coverage", "count": len(records), "records": records,
            "data_mode": os.environ.get("DATA_MODE", "mock")}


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
    rows = _query_feature_rows(country_iso3, organism_id, antibiotic_class, limit)
    results: list[dict[str, Any]] = []
    for row in rows:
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
def ask_hub(request: Request, payload: AskRequest = Body(...)) -> AskResponse:
    return answer_hub_question(payload)
