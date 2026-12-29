# Serving & API Contract (Zone B — Read-Only Plane)

This document defines the explicit runtime contract between FastAPI (`src/amr_platform/serving/api.py`), DuckDB (`src/amr_platform/serving/duckdb.py`), and the React/Vite frontend (`frontend/src/lib/api.ts`).

---

## 1. Security, Binding, Rate Limiting & Authentication Policy

- **Read-only boundary:** Arbitrary SQL execution is absent from the serving layer. All Gold queries execute fixed parameterized templates via `query_allowlisted_gold()` against `ALLOWED_GOLD_TABLES` and `ALLOWED_FILTER_COLUMNS`.
- **Network binding:** Local Docker defaults to loopback (`127.0.0.1:8000`). Non-local deployments must explicitly set `AMR_ENV=production`, `API_BIND_HOST`, and explicit `https://` `CORS_ORIGINS`.
- **Startup fail-fast (`validate_runtime_security()`):** Outside `AMR_ENV=local`, the API refuses to start if `CORS_ORIGINS` is empty or `*`, if production CORS uses HTTP/loopback origins, if default SeaweedFS dev keys are present, or if `DATA_MODE=mock` in `AMR_ENV=production` without `ALLOW_MOCK_IN_PROD=true`.
- **Authentication:** Public read-only endpoints expose only non-PHI, public-domain/CC-licensed aggregate Gold datasets; no user authentication is required for public reads. Administrative ingestion/publishing never runs over HTTP.
- **Rate limiting:** SlowAPI enforces `15/minute` per client IP on `POST /v1/ask`. Public deployment reverse proxies (Render/Cloudflare/Vercel) should additionally apply IP burst limits across `/v1/*`.

---

## 2. Endpoint Contract Matrix

| Endpoint | Backing Store & Mode | Output Grain | Key Parameters | Missing-Data & Provenance Semantics |
|---|---|---|---|---|
| `GET /health` | Runtime env | Service health object | None | Exposes `status`, `data_mode`, `storage_backend`, `llm_provider` |
| `GET /v1/meta/status` | Runtime env | Platform metadata | None | Exposes version, `data_mode`, `storage_backend`, `assistant_provider`, non-clinical disclaimer |
| `GET /v1/catalog` | Static curated registry | Source x grain definition | None | Lists `who_glass`, `ecdc_earsnet`, `ncbi_microbigge`, `card_aro`, optional `armd` with explicit grains |
| `GET /v1/gold/clinical` | Allowlisted `clinical_trend.parquet` (`local` / `seaweedfs` / `hf://`) | `country x year x pathogen x antimicrobial x specimen` | `limit` (1–2000) | Returns `table`, `grain`, `storage_backend`, `data_mode`, `count`, `records`; `NULL` preserved (never `0`) |
| `GET /v1/gold/genomic` | Allowlisted `genomic_gene_summary.parquet` | `country x year x organism x gene_symbol` | `limit` (1–2000) | Denominator is all eligible assembled isolates (`asm_acc IS NOT NULL`), including zero-hit isolates |
| `GET /v1/gold/coverage` | Allowlisted `data_coverage.parquet` | `source x country x year x pathogen` | `limit` (1–2000) | Reports missing geo/year/date percentages separately from clinical/genomic outcomes |
| `GET /v1/indicators` | **Legacy Phase 0 mock CSV** (`data/sample/generated/gold_feat_country_year.csv`) | Separate `glass` or `ncbi` view | `source`, `country_iso3`, `organism_id`, `antibiotic_class`, `limit` | Always emits `data_mode` & `grain_warning`; Wave 1 P6 task migrates frontend to `/v1/gold/*` |
| `GET /v1/coverage` | **Legacy Phase 0 mock JSONL** | Coverage fixture rows | None | Replaced by `/v1/gold/coverage` once Wave 1 real Gold marts are published |
| `GET /v1/anomalies` | **Legacy Phase 0 mock JSONL** | Historical review flags | None | Emits non-outbreak caveat; Wave 1 P5/P6 migrates to `gold_trend_reliability.parquet` |
| `POST /v1/ask` | Deterministic mock agent (Wave 1); Pydantic AI v2 (Wave 2) | `AskResponse` (`answer`, `citations`, `limitations`, `requires_human_review`) | JSON `AskRequest` | Rate-limited `15/minute`; refuses diagnosis, dosing, and patient prescribing |

---

## 3. Wave 1 Frontend Alignment Checklist (P1 + P6)

1. Point `frontend/src/lib/api.ts` to `/v1/gold/clinical`, `/v1/gold/genomic`, and `/v1/gold/coverage` (plus Wave 1 EARS-Net, gene-sharing, contig co-occurrence, and reliability endpoints) once real Gold Parquet files are published to Hugging Face Datasets.
2. Render a persistent banner whenever `data_mode !== "real"` so synthetic fixtures are never mistaken for surveillance findings.
3. Stamp `source_release`, `data_mode`, `storage_backend`, and retrieval date into every CSV/PNG export.
