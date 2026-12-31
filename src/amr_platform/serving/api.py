"""Read-only FastAPI interface for Global AMR Data Hub."""

import csv
import io
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import duckdb
from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from amr_platform.assistant.agent import answer_hub_question
from amr_platform.assistant.schemas import AskRequest, AskResponse
from amr_platform.config import PROJECT_ROOT, load_config, resolve_data_path
from amr_platform.serving.duckdb import (
    ALLOWED_GOLD_TABLES,
    query_allowlisted_gold,
    query_distinct_values,
    read_parquet_provenance,
    validate_s3_credentials,
)


def _parse_cors_origins(raw: str | None = None) -> list[str]:
    source = (
        raw
        if raw is not None
        else os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    )
    return [item.strip() for item in source.split(",") if item.strip()]


def validate_runtime_security() -> None:
    """Fail fast on insecure defaults outside AMR_ENV=local."""
    env_mode = os.environ.get("AMR_ENV", "local").strip().casefold()
    if env_mode == "local":
        return

    cors_list = _parse_cors_origins()
    if not cors_list or any(origin == "*" for origin in cors_list):
        raise RuntimeError(
            f"Wildcard or empty CORS_ORIGINS is forbidden when AMR_ENV={env_mode!r}."
        )
    if env_mode == "production":
        for origin in cors_list:
            lowered = origin.casefold()
            if (
                not lowered.startswith("https://")
                or "localhost" in lowered
                or "127.0.0.1" in lowered
            ):
                raise RuntimeError(
                    f"Production CORS_ORIGINS must use explicit HTTPS non-loopback origins; "
                    f"got {origin!r}."
                )
        data_mode = os.environ.get("DATA_MODE", "mock").strip().casefold()
        allow_mock = os.environ.get("ALLOW_MOCK_IN_PROD", "false").strip().casefold() == "true"
        if data_mode == "mock" and not allow_mock:
            raise RuntimeError(
                "DATA_MODE=mock is forbidden in AMR_ENV=production unless "
                "ALLOW_MOCK_IN_PROD=true is explicitly set."
            )

    backend = os.environ.get("GOLD_STORAGE_BACKEND", "local").strip().casefold()
    if backend == "seaweedfs":
        validate_s3_credentials(
            os.environ.get("SEAWEED_API_ACCESS_KEY", "amr_api_key"),
            os.environ.get("SEAWEED_API_SECRET_KEY", "amr_api_secret_change_me"),
            os.environ.get("SEAWEED_S3_ENDPOINT", "http://127.0.0.1:8333"),
        )


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    validate_runtime_security()
    yield


limiter = Limiter(key_func=get_remote_address)
app = FastAPI(
    title="Global AMR Data Hub API",
    version="0.3.0",
    description=(
        "Read-only surveillance exploration API. Clinical, AST observation, hospital, "
        "and genomic metrics remain at separate analytical grains."
    ),
    lifespan=_lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

origins = _parse_cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def _gold_dir() -> Path:
    return resolve_data_path(load_config(), "gold")


def _read_json_file(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _effective_data_mode() -> str:
    explicit = os.environ.get("DATA_MODE", "").strip().casefold()
    if explicit in {"real", "mock"}:
        return explicit
    release = _read_json_file(_gold_dir() / "release_metadata.json")
    if release and release.get("data_mode") == "real" and release.get("dq_passed") is True:
        return "real"
    return "mock"


def _read_jsonl(relative_path: str) -> list[dict[str, Any]]:
    path = PROJECT_ROOT / relative_path
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def _read_source_manifest() -> list[dict[str, str]]:
    manifest = PROJECT_ROOT / "docs" / "source_manifest.csv"
    if not manifest.is_file():
        return []
    with manifest.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _query_feature_rows(
    country_iso3: str | None,
    organism_id: str | None,
    antibiotic_class: str | None,
    limit: int,
) -> list[dict[str, Any]]:
    """Query the deterministic synthetic Gold-feature CSV through DuckDB using bound filters."""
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


def _wrap_gold_response(
    table: str,
    grain: str,
    records: list[dict[str, Any]],
    *,
    caveat: str | None = None,
) -> dict[str, Any]:
    prov = read_parquet_provenance(table)
    status = prov.get("data_status", "unavailable" if not records else "unknown")
    payload: dict[str, Any] = {
        "table": table,
        "grain": grain,
        "storage_backend": os.environ.get("GOLD_STORAGE_BACKEND", "local"),
        "data_mode": _effective_data_mode(),
        "data_status": status,
        "provenance": prov,
        "count": len(records),
        "records": records,
    }
    if caveat:
        payload["caveat"] = caveat
    return payload


def _csv_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, dict)):
        text = json.dumps(value, ensure_ascii=False)
    else:
        text = str(value)
    # Neutralize CSV formula injection in spreadsheet tools
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


# ---------------------------------------------------------------------------
# Health, Metadata & Catalogue
# ---------------------------------------------------------------------------


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "data_mode": _effective_data_mode(),
        "storage_backend": os.environ.get("GOLD_STORAGE_BACKEND", "local"),
        "llm_provider": os.environ.get("LLM_PROVIDER", "mock"),
    }


@app.get("/v1/meta/status")
def meta_status() -> dict[str, Any]:
    release = _read_json_file(_gold_dir() / "release_metadata.json")
    mode = _effective_data_mode()
    return {
        "platform": "Global AMR Data Hub",
        "version": app.version,
        "data_mode": mode,
        "storage_backend": os.environ.get("GOLD_STORAGE_BACKEND", "local"),
        "assistant_provider": os.environ.get("LLM_PROVIDER", "mock"),
        "release": release,
        "disclaimer": (
            "Real NCBI Pathogen Detection (2026-12-30) Gold marts loaded where dq_passed=true. "
            "WHO GLASS, ECDC EARS-Net, BV-BRC, MicroBIGG-E, and CARD/ARO remain pending acquisition. "
            "Review flags are not outbreak predictions; no diagnosis or prescribing."
            if mode == "real"
            else "Synthetic fixture mode is active until real Gold marts are built. "
            "Review flags are not outbreak predictions; no diagnosis or prescribing."
        ),
    }


@app.get("/v1/catalog")
def get_catalog() -> dict[str, Any]:
    release = _read_json_file(_gold_dir() / "release_metadata.json")
    avail = (release or {}).get("available_domains", {})
    return {
        "sources": [
            {
                "id": "ncbi_isolates",
                "name": "NCBI Pathogen Detection — Isolates",
                "grain": "Assembled isolate (asm_acc IS NOT NULL, incl. zero-hit)",
                "phase": "Core (Demo Active)",
                "status": avail.get("ncbi_isolates", {}).get("status", "pending"),
                "row_count": avail.get("ncbi_isolates", {}).get("rows"),
            },
            {
                "id": "ncbi_ast",
                "name": "NCBI Pathogen Detection — AST Phenotypes",
                "grain": "Observation grain (isolate x antibiotic x phenotype)",
                "phase": "Core (Demo Active)",
                "status": avail.get("ncbi_ast_phenotype", {}).get("status", "pending"),
                "row_count": avail.get("ncbi_ast_phenotype", {}).get("rows"),
            },
            {
                "id": "who_glass",
                "name": "WHO GLASS-AMR (Portal Bloodstream Exports)",
                "grain": "Country x year x organism x antibiotic x specimen",
                "phase": "Core (Sample Downloaded)",
                "status": avail.get("who_glass_amr_bulk", {}).get(
                    "status", "partial_sample_downloaded"
                ),
                "row_count": avail.get("who_glass_amr_bulk", {}).get("rows"),
            },
            {
                "id": "who_gho_amr",
                "name": "WHO GHO AMR (SDG 3.d.2 & WHO-GASP)",
                "grain": "Country x year x WHO indicator (% BSI resistance & gonorrhoea DS/R)",
                "phase": "Core (Demo Active)",
                "status": avail.get("who_gho_amr", {}).get("status", "pending_acquisition"),
                "row_count": avail.get("who_gho_amr", {}).get("rows"),
            },
            {
                "id": "who_gho_amc",
                "name": "WHO GLASS-AMC Consumption (GHO OData)",
                "grain": "Country x year x DDD/1000/day & AWaRe (separate from AMR)",
                "phase": "Core (Demo Active)",
                "status": avail.get("who_gho_amc", {}).get("status", "pending_acquisition"),
                "row_count": avail.get("who_gho_amc", {}).get("rows"),
            },
            {
                "id": "ecdc_earsnet",
                "name": "ECDC EARS-Net (Surveillance Atlas)",
                "grain": "Country x year x organism x antimicrobial (blood/CSF tested & R/I/S)",
                "phase": "Core (Demo Active)",
                "status": avail.get("ecdc_earsnet", {}).get("status", "pending_acquisition"),
                "row_count": avail.get("ecdc_earsnet", {}).get("rows"),
            },
            {
                "id": "bvbrc_genome_amr",
                "name": "BV-BRC Genome AMR (FTPS)",
                "grain": "Genome x antibiotic x lab typing / MIC standard",
                "phase": "Core (Demo Active)",
                "status": avail.get("bvbrc_genome_amr", {}).get("status", "pending_acquisition"),
                "row_count": avail.get("bvbrc_genome_amr", {}).get("rows"),
            },
            {
                "id": "ncbi_microbigge",
                "name": "NCBI Pathogen Detection / MicroBIGG-E",
                "grain": "Assembled isolate x AMR gene finding x contig",
                "phase": "Enrichment (Schema Verified)",
                "status": avail.get("microbigge", {}).get("status", "schema_verified_dryrun"),
                "row_count": None,
            },
            {
                "id": "card_aro",
                "name": "CARD / ARO Reference Ontology",
                "grain": "Reference vocabulary only (never a surveillance denominator)",
                "phase": "Reference (Demo Active)",
                "status": avail.get("card_aro", {}).get("status", "pending_acquisition"),
                "row_count": avail.get("card_aro", {}).get("rows"),
            },
            {
                "id": "icmr_amrsn_pdfs",
                "name": "ICMR AMRSN Annual Reports (2022, 2024, 2025)",
                "grain": "PDF reports (citation-only, local)",
                "phase": "India Reports",
                "status": avail.get("icmr_amrsn_pdfs", {}).get("status", "raw_pdfs_local"),
                "row_count": avail.get("icmr_amrsn_pdfs", {}).get("rows"),
            },
            {
                "id": "vivli_atlas",
                "name": "Vivli ATLAS (Pfizer MIC)",
                "grain": "Isolate-level MIC (DUA restricted)",
                "phase": "Access-Controlled",
                "status": avail.get("vivli_atlas", {}).get("status", "dua_required_manual"),
                "row_count": None,
            },
        ]
    }


@app.get("/v1/overview")
def get_overview() -> dict[str, Any]:
    gold = _gold_dir()
    release = _read_json_file(gold / "release_metadata.json")
    ncbi_scorecard = _read_json_file(gold / "dq_scorecard.json")
    ms_scorecard = _read_json_file(gold / "multisource_dq_scorecard.json")
    scorecard = ms_scorecard or ncbi_scorecard
    if not release or not scorecard:
        return {
            "data_mode": _effective_data_mode(),
            "data_status": "unavailable",
            "release": None,
            "scorecard": None,
            "top_organisms": [],
            "top_genes": [],
            "phenotype_totals": {},
        }

    top_organisms = query_allowlisted_gold(
        "gold_organism_summary", limit=15, order_by="isolate_count", order_desc=True
    )
    top_genes = query_allowlisted_gold(
        "genomic_gene_summary", limit=15, order_by="detections", order_desc=True
    )
    cov_rows = query_allowlisted_gold("data_coverage", limit=20)

    phenotype_totals = {
        "resistant": 0,
        "intermediate": 0,
        "susceptible": 0,
        "other": 0,
    }
    all_orgs = query_allowlisted_gold("gold_organism_summary", limit=500)
    for org in all_orgs:
        phenotype_totals["resistant"] += int(org.get("ast_resistant_n") or 0)
        phenotype_totals["intermediate"] += int(org.get("ast_intermediate_n") or 0)
        phenotype_totals["susceptible"] += int(org.get("ast_susceptible_n") or 0)
        phenotype_totals["other"] += int(org.get("ast_other_n") or 0)

    return {
        "data_mode": _effective_data_mode(),
        "data_status": release.get("data_status", "source"),
        "release": release,
        "scorecard_summary": {
            "passed": scorecard.get("passed"),
            "checks_passed": scorecard.get("checks_passed"),
            "checks_total": scorecard.get("checks_total"),
            "scorecard_version": scorecard.get("scorecard_version"),
            "metrics": (ncbi_scorecard or {}).get("metrics") or scorecard.get("metrics"),
        },
        "source_coverage": cov_rows,
        "phenotype_totals": phenotype_totals,
        "top_organisms": top_organisms,
        "top_genes": top_genes,
        "counts": {
            "isolate_taxgroups": len(all_orgs),
            "ast_taxgroups": sum(1 for o in all_orgs if (o.get("ast_obs_count") or 0) > 0),
        },
    }


@app.get("/v1/provenance")
def get_provenance() -> dict[str, Any]:
    gold = _gold_dir()
    release = _read_json_file(gold / "release_metadata.json")
    scorecard = _read_json_file(gold / "dq_scorecard.json")
    manifest = _read_source_manifest()
    recon_path = (
        PROJECT_ROOT
        / "data"
        / "silver"
        / "ncbi_20261230"
        / "quarantine"
        / "reconciliation_summary.json"
    )
    reconciliation = _read_json_file(recon_path)
    return {
        "data_mode": _effective_data_mode(),
        "source_manifest": manifest,
        "release_metadata": release,
        "dq_scorecard": scorecard,
        "reconciliation_summary": reconciliation,
    }


@app.get("/v1/gold/facets")
def get_gold_facets() -> dict[str, Any]:
    return {
        "data_mode": _effective_data_mode(),
        "taxgroups": query_distinct_values("gold_organism_summary", "taxgroup_name", limit=200),
        "ast_taxgroups": query_distinct_values("gold_ncbi_ast_annual", "taxgroup_name", limit=100),
        "antibiotics": query_distinct_values("gold_ncbi_ast_annual", "antibiotic", limit=200),
        "years": query_distinct_values("gold_ncbi_ast_annual", "year", limit=100),
        "countries": query_distinct_values("gold_geo_summary", "country_iso3", limit=200),
        "top_genes": [
            r["gene_symbol"]
            for r in query_allowlisted_gold(
                "genomic_gene_summary", limit=100, order_by="detections", order_desc=True
            )
        ],
    }


# ---------------------------------------------------------------------------
# Allowlisted Real Gold Endpoints (strict separate grains)
# ---------------------------------------------------------------------------


@app.get("/v1/gold/clinical")
def get_gold_clinical(limit: int = Query(default=200, ge=1, le=2000)) -> dict[str, Any]:
    """Return WHO GLASS clinical Gold rows; never fabricated from NCBI AST."""
    records = query_allowlisted_gold("clinical_trend", limit=limit)
    return _wrap_gold_response(
        "clinical_trend",
        "country x year x pathogen x antimicrobial x specimen (WHO GLASS)",
        records,
        caveat=(
            "Real WHO GLASS-AMR snapshot is not yet acquired; NCBI AST observation data is served "
            "separately at /v1/gold/ast and /v1/gold/ast-annual."
            if not records
            else None
        ),
    )


@app.get("/v1/gold/genomic")
def get_gold_genomic(
    organism_name: str | None = None,
    gene_symbol: str | None = None,
    limit: int = Query(default=200, ge=1, le=2000),
) -> dict[str, Any]:
    """Return genomic Gold gene-hit summaries with eligible-assembled-isolate denominators."""
    records = query_allowlisted_gold(
        "genomic_gene_summary",
        limit=limit,
        filters={"organism_name": organism_name, "gene_symbol": gene_symbol},
        order_by="detections",
        order_desc=True,
    )
    return _wrap_gold_response(
        "genomic_gene_summary",
        "taxgroup_name x gene_symbol (denominator: all eligible assembled isolates incl. zero-hit)",
        records,
        caveat="Gene detection frequency is not equivalent to measured clinical resistance phenotype.",
    )


@app.get("/v1/gold/genomic-trends")
def get_gold_genomic_trends(
    taxgroup_name: str | None = None,
    gene_symbol: str | None = None,
    year_min: int | None = Query(default=None, ge=1900, le=2100),
    year_max: int | None = Query(default=None, ge=1900, le=2100),
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return annual genomic gene-hit frequencies (taxgroup x year x gene)."""
    records = query_allowlisted_gold(
        "gold_genomic_ncbi",
        limit=limit,
        filters={"taxgroup_name": taxgroup_name, "gene_symbol": gene_symbol},
        range_filters=[("year", ">=", year_min), ("year", "<=", year_max)],
        order_by="year",
        order_desc=False,
    )
    return _wrap_gold_response(
        "gold_genomic_ncbi",
        "taxgroup_name x year x gene_symbol (denominator: eligible assembled isolates in year)",
        records,
    )


@app.get("/v1/gold/gene-sharing")
def get_gold_gene_sharing(
    gene_symbol: str | None = None,
    min_species: int = Query(default=2, ge=2, le=128),
    limit: int = Query(default=100, ge=1, le=1000),
) -> dict[str, Any]:
    """Return observed cross-species AMR gene presence (non-causal descriptive evidence)."""
    records = query_allowlisted_gold(
        "gold_gene_sharing",
        limit=limit,
        filters={"gene_symbol": gene_symbol},
        range_filters=[("species_count", ">=", min_species)],
        order_by="species_count",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_gene_sharing",
        "gene_symbol across taxonomic groups",
        records,
        caveat="Observed shared gene presence does not prove transmission or plasmid transfer.",
    )


@app.get("/v1/gold/ast-annual")
def get_gold_ast_annual(
    taxgroup_name: str | None = None,
    antibiotic: str | None = None,
    year_min: int | None = Query(default=None, ge=1900, le=2100),
    year_max: int | None = Query(default=None, ge=1900, le=2100),
    min_tested: int | None = Query(default=None, ge=0),
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return annual NCBI AST observation-grain resistance summaries."""
    records = query_allowlisted_gold(
        "gold_ncbi_ast_annual",
        limit=limit,
        filters={
            "taxgroup_name": taxgroup_name,
            "antibiotic": antibiotic.lower() if antibiotic else None,
        },
        range_filters=[
            ("year", ">=", year_min),
            ("year", "<=", year_max),
            ("tested_definitive_n", ">=", min_tested),
        ],
        order_by="year",
        order_desc=False,
    )
    return _wrap_gold_response(
        "gold_ncbi_ast_annual",
        "taxgroup_name x antibiotic x year (NCBI AST observation grain; R / (R+I+S))",
        records,
        caveat="NCBI AST is observation-grain and distinct from WHO GLASS national clinical rates.",
    )


@app.get("/v1/gold/ast")
def get_gold_ast(
    taxgroup_name: str | None = None,
    antibiotic: str | None = None,
    country_iso3: str | None = Query(default=None, min_length=3, max_length=3),
    year_min: int | None = Query(default=None, ge=1900, le=2100),
    year_max: int | None = Query(default=None, ge=1900, le=2100),
    min_tested: int | None = Query(default=None, ge=0),
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return NCBI AST observation-grain matrix (taxgroup x antibiotic x year x country)."""
    records = query_allowlisted_gold(
        "gold_ncbi_ast_summary",
        limit=limit,
        filters={
            "taxgroup_name": taxgroup_name,
            "antibiotic": antibiotic.lower() if antibiotic else None,
            "country_iso3": country_iso3.upper() if country_iso3 else None,
        },
        range_filters=[
            ("year", ">=", year_min),
            ("year", "<=", year_max),
            ("tested_definitive_n", ">=", min_tested),
        ],
        order_by="total_obs_n",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_ncbi_ast_summary",
        "taxgroup_name x antibiotic x year x country_iso3 (NCBI AST observation grain)",
        records,
        caveat="Unmatched no-assembly AST observations are retained and counted in unmatched_no_asm_obs_n.",
    )


@app.get("/v1/gold/geo")
def get_gold_geo(
    source_name: str | None = Query(default="NCBI_ISOLATES", pattern="^(NCBI_ISOLATES|NCBI_AST)$"),
    limit: int = Query(default=100, ge=1, le=300),
) -> dict[str, Any]:
    """Return geographic summary kept strictly separated by source grain."""
    records = query_allowlisted_gold(
        "gold_geo_summary",
        limit=limit,
        filters={"source_name": source_name},
        order_by="row_count",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_geo_summary",
        f"country_iso3 ({source_name} grain only; unmapped/missing geo excluded from map rows)",
        records,
    )


@app.get("/v1/gold/organisms")
def get_gold_organisms(limit: int = Query(default=150, ge=1, le=200)) -> dict[str, Any]:
    """Return per-taxgroup summary with explicit separate columns for isolate vs AST grains."""
    records = query_allowlisted_gold(
        "gold_organism_summary", limit=limit, order_by="isolate_count", order_desc=True
    )
    return _wrap_gold_response(
        "gold_organism_summary",
        "taxgroup_name (isolate and AST columns remain separate denominators)",
        records,
    )


@app.get("/v1/gold/coverage")
def get_gold_coverage(limit: int = Query(default=200, ge=1, le=2000)) -> dict[str, Any]:
    """Return source-level coverage separately from clinical and genomic outcome measures."""
    records = query_allowlisted_gold("data_coverage", limit=limit)
    return _wrap_gold_response("data_coverage", "source_name", records)


@app.get("/v1/gold/coverage-matrix")
def get_gold_coverage_matrix(
    source_name: str | None = Query(default=None, pattern="^(NCBI_ISOLATES|NCBI_AST)$"),
    taxgroup_name: str | None = None,
    limit: int = Query(default=250, ge=1, le=1000),
) -> dict[str, Any]:
    """Return source x taxonomic group coverage, eligibility, and missingness."""
    records = query_allowlisted_gold(
        "gold_coverage_matrix",
        limit=limit,
        filters={"source_name": source_name, "taxgroup_name": taxgroup_name},
        order_by="row_count",
        order_desc=True,
    )
    return _wrap_gold_response("gold_coverage_matrix", "source_name x taxgroup_name", records)


@app.get("/v1/gold/reliability")
def get_gold_reliability(
    taxgroup_name: str | None = None,
    antibiotic: str | None = None,
    flagged_only: bool = False,
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return historical Median/MAD review-priority flags (never outbreak predictions)."""
    filters: dict[str, Any] = {
        "taxgroup_name": taxgroup_name,
        "antibiotic": antibiotic.lower() if antibiotic else None,
    }
    if flagged_only:
        filters["is_review_flag"] = True
    records = query_allowlisted_gold(
        "gold_trend_reliability",
        limit=limit,
        filters=filters,
        order_by="robust_z_score",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_trend_reliability",
        "taxgroup_name x antibiotic x year (median_mad_v1)",
        records,
        caveat="Historical review-priority flag only; not a forecast or outbreak prediction.",
    )


@app.get("/v1/gold/earsnet")
def get_gold_earsnet(
    pathogen: str | None = None,
    antimicrobial: str | None = None,
    country_iso3: str | None = Query(default=None, min_length=3, max_length=3),
    year_min: int | None = Query(default=None, ge=1999, le=2030),
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return ECDC EARS-Net invasive surveillance (blood/CSF) Gold rows (2000-2025)."""
    records = query_allowlisted_gold(
        "gold_benchmark_earsnet",
        limit=limit,
        filters={
            "pathogen": pathogen,
            "antimicrobial": antimicrobial,
            "country_iso3": country_iso3.upper() if country_iso3 else None,
        },
        range_filters=[("year", ">=", year_min)],
        order_by="year",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_benchmark_earsnet",
        "country_iso3 x year x pathogen x antimicrobial (ECDC EARS-Net blood/CSF)",
        records,
        caveat="EU/EEA invasive surveillance benchmark; distinct from NCBI AST and WHO GLASS.",
    )


@app.get("/v1/gold/who-amr")
def get_gold_who_amr(
    indicator_code: str | None = None,
    country_iso3: str | None = Query(default=None, min_length=3, max_length=3),
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return WHO GHO OData AMR indicators (SDG 3.d.2 & WHO-GASP)."""
    records = query_allowlisted_gold(
        "gold_who_gho_amr",
        limit=limit,
        filters={
            "indicator_code": indicator_code,
            "country_iso3": country_iso3.upper() if country_iso3 else None,
        },
        order_by="year",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_who_gho_amr",
        "indicator_code x country_iso3 x year (WHO GHO OData)",
        records,
        caveat="Indicator-level WHO GHO data; separate from tested/resistant isolate count tables.",
    )


@app.get("/v1/gold/who-amc")
def get_gold_who_amc(
    indicator_code: str | None = None,
    country_iso3: str | None = Query(default=None, min_length=3, max_length=3),
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return WHO GLASS-AMC antimicrobial consumption indicators (separate domain from AMR)."""
    records = query_allowlisted_gold(
        "gold_who_gho_amc",
        limit=limit,
        filters={
            "indicator_code": indicator_code,
            "country_iso3": country_iso3.upper() if country_iso3 else None,
        },
        order_by="year",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_who_gho_amc",
        "indicator_code x country_iso3 x year x category (WHO GLASS-AMC)",
        records,
        caveat="Consumption domain (DDD/1000 inhabitants/day & AWaRe); never blend with AMR rates.",
    )


@app.get("/v1/gold/bvbrc")
def get_gold_bvbrc(
    antibiotic: str | None = None,
    testing_standard: str | None = None,
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return BV-BRC FTPS genome-linked AMR summary (preserving MIC/disk & CLSI/EUCAST)."""
    records = query_allowlisted_gold(
        "gold_bvbrc_amr_summary",
        limit=limit,
        filters={
            "antibiotic": antibiotic.lower() if antibiotic else None,
            "testing_standard": testing_standard.upper() if testing_standard else None,
        },
        order_by="total_obs_n",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_bvbrc_amr_summary",
        "antibiotic x testing_standard x lab_typing_method x measurement_unit (BV-BRC FTPS)",
        records,
        caveat="1,207,585 genome-linked lab rows; null_phenotype_n reflects MIC-only rows.",
    )


@app.get("/v1/gold/glass-amr-sample")
def get_gold_glass_amr_sample(
    country_iso3: str | None = Query(default=None, min_length=3, max_length=3),
    pathogen: str | None = None,
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return WHO GLASS-AMR portal CSV sample (real InterpretableAST & Resistant counts)."""
    records = query_allowlisted_gold(
        "gold_glass_amr_sample",
        limit=limit,
        filters={
            "country_iso3": country_iso3.upper() if country_iso3 else None,
            "pathogen": pathogen,
        },
        order_by="year",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_glass_amr_sample",
        "country_iso3 x year x pathogen x antimicrobial x specimen (WHO GLASS portal sample)",
        records,
        caveat="41 WHO GLASS-AMR CSVs (16,154 count rows): 12/12 2024 matrix + full 5-yr 2020-2024 Bloodstream/SDG + 5 TS (2018-2024); P. aeruginosa absent from portal.",
    )


@app.get("/v1/gold/glass-amu-aware")
def get_gold_glass_amu_aware(
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return WHO GLASS-AMU AWaRe consumption records (2016-2024 Excel, separate from AMR)."""
    records = query_allowlisted_gold("gold_glass_amu_aware", limit=limit)
    return _wrap_gold_response(
        "gold_glass_amu_aware",
        "country_iso3 x year x AWaRe category (DDD consumption — separate from AMR)",
        records,
    )


@app.get("/v1/gold/card-aro")
def get_gold_card_aro(
    limit: int = Query(default=100, ge=1, le=1000),
) -> dict[str, Any]:
    """Return CARD/ARO reference ontology family summary (never a surveillance denominator)."""
    records = query_allowlisted_gold(
        "gold_card_aro_summary",
        limit=limit,
        order_by="aro_entries",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_card_aro_summary",
        "amr_gene_family x resistance_mechanism (CARD/ARO reference ontology)",
        records,
        caveat="Reference vocabulary only — never a surveillance denominator.",
    )


@app.get("/v1/gold/india-icmr")
def get_gold_india_icmr(
    organism: str | None = None,
    antimicrobial: str | None = None,
    specimen_group: str | None = None,
    year_min: int | None = Query(default=None, ge=2015, le=2030),
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return structured ICMR AMRSN 2025 India multi-year trends (% Susceptible, S%)."""
    records = query_allowlisted_gold(
        "gold_india_icmr_summary",
        limit=limit,
        filters={
            "organism": organism,
            "antimicrobial": antimicrobial,
            "specimen_group": specimen_group,
        },
        range_filters=[("year", ">=", year_min)],
        order_by="year",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_india_icmr_summary",
        "table_id x organism x specimen_group x antimicrobial x year (ICMR AMRSN % Susceptible)",
        records,
        caveat=(
            "Reports % Susceptible (S%), NOT % Resistant (R%); 100 - S% includes intermediate (I). "
            "Raw PDFs are copyright ICMR (citation-only, non-redistributable)."
        ),
    )


@app.get("/v1/gold/india-icmr-historical")
def get_gold_india_icmr_historical(
    report_id: str | None = None,
    organism: str | None = None,
    antimicrobial: str | None = None,
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return cross-report historical ICMR AMRSN trends (2021-2024 PDFs, % Susceptible)."""
    records = query_allowlisted_gold(
        "gold_india_icmr_historical",
        limit=limit,
        filters={
            "report_id": report_id,
            "organism": organism,
            "antimicrobial": antimicrobial,
        },
        order_by="year",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_india_icmr_historical",
        "report_id x table_id x organism x specimen_group x antimicrobial x year (ICMR S%)",
        records,
        caveat=(
            "Cross-report historical snapshots kept separate by report_id (ICMR-AMRSN-2021..2024). "
            "Reports % Susceptible (S%); upstream_pdf_arithmetic_flag=true marks verbatim PDF typos."
        ),
    )


@app.get("/v1/gold/microbigge-elements")
def get_gold_microbigge_elements(
    taxgroup_name: str | None = None,
    element_symbol: str | None = None,
    drug_class: str | None = None,
    limit: int = Query(default=250, ge=1, le=2000),
) -> dict[str, Any]:
    """Return MicroBIGG-E core AMR element/contig summaries (coverage & identity)."""
    records = query_allowlisted_gold(
        "gold_microbigge_element_summary",
        limit=limit,
        filters={
            "taxgroup_name": taxgroup_name,
            "element_symbol": element_symbol,
            "drug_class": drug_class,
        },
        order_by="hit_rows",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_microbigge_element_summary",
        "taxgroup_name x element_symbol x drug_class x amr_method (MicroBIGG-E core)",
        records,
        caveat="Contig/element-level hit counts; distinct from isolate-level gene prevalence.",
    )


@app.get("/v1/gold/contig-cooccurrence")
def get_gold_contig_cooccurrence(
    taxgroup_name: str | None = None,
    gene_a: str | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
) -> dict[str, Any]:
    """Return descriptive same-contig AMR gene co-occurrence (non-causal)."""
    records = query_allowlisted_gold(
        "gold_contig_cooccurrence",
        limit=limit,
        filters={"taxgroup_name": taxgroup_name, "gene_a": gene_a},
        order_by="shared_contigs",
        order_desc=True,
    )
    return _wrap_gold_response(
        "gold_contig_cooccurrence",
        "taxgroup_name x gene_a x gene_b (shared contigs >= 50, scope=core)",
        records,
        caveat="Descriptive co-occurrence only — does NOT prove plasmid transfer or transmission.",
    )


@app.get("/v1/export/{table_name}")
def export_gold_csv(
    table_name: str,
    limit: int = Query(default=2000, ge=1, le=10_000),
) -> StreamingResponse:
    """Export an allowlisted Gold table as a provenance-stamped CSV (formula-safe)."""
    if table_name not in ALLOWED_GOLD_TABLES:
        raise HTTPException(status_code=404, detail=f"Table '{table_name}' is not allowlisted.")
    records = query_allowlisted_gold(table_name, limit=limit)
    prov = read_parquet_provenance(table_name)
    if not records:
        raise HTTPException(status_code=404, detail=f"No data available for '{table_name}'.")

    buf = io.StringIO()
    buf.write(
        f"# Global AMR Data Hub export | table={table_name} | "
        f"data_status={prov.get('data_status', 'unknown')} | "
        f"data_source={prov.get('data_source', 'unknown')} | "
        f"source_release={prov.get('source_release', 'unknown')} | "
        f"built_at_utc={prov.get('built_at_utc', 'unknown')} | "
        f"rows_exported={len(records)}\n"
    )
    fieldnames = list(records[0].keys())
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in records:
        writer.writerow({k: _csv_cell(v) for k, v in row.items()})
    buf.seek(0)

    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{table_name}_{prov.get("source_release", "export")}.csv"',
            "X-AMR-Table": table_name,
            "X-AMR-Data-Status": prov.get("data_status", "unknown"),
            "X-AMR-Source-Release": prov.get("source_release", "unknown"),
        },
    )


# ---------------------------------------------------------------------------
# Legacy Phase 0 Mock Endpoints (preserved for backward compatibility)
# ---------------------------------------------------------------------------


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
        "data_mode": "mock",
        "grain_warning": (
            "LEGACY SYNTHETIC FIXTURE endpoint. Clinical resistance prevalence and genomic "
            "gene-hit frequency use different denominators and must not be directly merged."
        ),
        "count": len(results),
        "records": results,
    }


@app.get("/v1/anomalies")
def get_anomalies() -> dict[str, Any]:
    return {
        "signals": _read_jsonl("contracts/mock/gold/gold_anomaly_signals.jsonl"),
        "caveat": "Legacy synthetic review-priority signals only; see /v1/gold/reliability for real data.",
    }


@app.post("/v1/ask", response_model=AskResponse)
@limiter.limit("15/minute")
def ask_hub(request: Request, payload: AskRequest = Body(...)) -> AskResponse:
    return answer_hub_question(payload)
