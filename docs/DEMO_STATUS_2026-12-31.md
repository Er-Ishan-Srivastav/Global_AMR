# Global AMR — Demo Branch Progress & Data Acquisition Status

**Updated:** 2026-12-31 (UTC+05:30)  
**Repository:** `Er-Ishan-Srivastav/Global_AMR`  
**Branch:** `demo` (exclusive demo target; backup ref `refs/backups/demo-pre-reconcile-3b90b94` preserved)  
**Merge baseline:** `15f5caf` (merged `origin/demo` `3705040` preserving local commits `4a84db2` and `3b90b94`)

---

## 1. Executive Summary

The `demo` branch now runs an **end-to-end, locally reproducible, real-data AMR Intelligence Platform** backed by the complete **2026-12-30 NCBI Pathogen Detection snapshot**:

```text
Raw (data/raw/ncbi/)
  → Bronze (data/bronze/ncbi_20261230/)
  → Silver + Quarantine (data/silver/ncbi_20261230/)
  → Gold Analytical Marts (data/gold/ — 10 provenance-stamped Parquet tables)
  → Fail-Closed DQ Gates (10/10 PASSED) & Publisher Dry-Run (11/11 artifacts valid)
  → Read-Only FastAPI + DuckDB 2.0.1 LTS (no arbitrary SQL)
  → Interactive 8-Workspace React 19 + Apache ECharts 6.1 Dashboard
```

Sources not yet downloaded (WHO GLASS-AMR/AMC, ECDC EARS-Net, BV-BRC full snapshot, MicroBIGG-E, CARD/ARO) are **explicitly labelled pending/unavailable** — never fabricated or blended into NCBI outputs.

---

## 2. Verified Real Data Processed (2026-12-30 NCBI Snapshot)

| Metric | Verified Count | Notes |
|---|---:|---|
| Assembled isolates (`asm_acc IS NOT NULL`) | **2,324,918** | 128 taxonomic groups; 100% unique `target_acc` & `asm_acc`; 45 columns |
| Zero-hit eligible isolates (`number_amr_genes = 0`) | **83,476** | Retained in ALL genomic denominators |
| Exploded AMR gene annotations (`AMR_genotypes`) | **17,270,867** | Streamed via DuckDB `UNNEST` (never Python row loops) |
| ISO-3 mapped isolates | **2,155,748 (92.72%)** | Mapped via `config/country_iso_mapping.csv` (v2; incl. `USA` alias + 24 countries) |
| AST phenotype observations | **515,577** | 60 taxonomic groups, 146 antibiotics, 4 phenotypes |
| AST `matched_by_asm_acc` | **481,137** | 35,287 distinct `target_acc` (100% of assembly-backed AST rows) |
| AST `unmatched_no_asm_acc` | **34,440** | 2,855 distinct `target_acc` — retained in Silver & flagged in Quarantine |
| Historical reliability series-years (`median_mad_v1`) | **1,140** | **80** review-priority flags (non-forecasting) |

### Gold Parquet Marts Built (`data/gold/`, `data_status="source"`)

| Table | Rows | Analytical Grain |
|---|---:|---|
| `gold_organism_summary.parquet` | 128 | `taxgroup_name` (separate isolate vs AST columns) |
| `genomic_gene_summary.parquet` | 30,345 | `taxgroup_name × gene_symbol` (incl. zero-hit denominator) |
| `gold_genomic_ncbi.parquet` | 44,369 | `taxgroup_name × year × gene_symbol` (≥10 hits/yr) |
| `gold_gene_sharing.parquet` | 1,377 | `gene_symbol` across ≥2 species (non-causal) |
| `gold_ncbi_ast_summary.parquet` | 14,482 | `taxgroup_name × antibiotic × year × country_iso3` |
| `gold_ncbi_ast_annual.parquet` | 8,063 | `taxgroup_name × antibiotic × year` |
| `gold_geo_summary.parquet` | 133 | `source_name × country_iso3` (separate grains) |
| `gold_coverage_matrix.parquet` | 188 | `source_name × taxgroup_name` |
| `data_coverage.parquet` | 2 | `source_name` |
| `gold_trend_reliability.parquet` | 1,140 | `taxgroup_name × antibiotic × year` (`median_mad_v1`) |

**Raw data audit findings resolved/documented:**
- Reconciled metadata column count: actual `ncbi_isolates_20261230.parquet` and its sidecar both have **45 columns** (the older `ncbi_relational_audit_20261230.json` reported 50 columns).
- `data/raw/ncbi/ncbi_ast_20261231_assembly_linked.parquet` (`1,174` bytes) has **0 rows / 0 row groups** (interrupted artifact; left untouched per raw-data preservation rule).
- Both 2026-12-30 raw NCBI Parquet snapshots are now registered with verified SHA-256 checksums in `docs/source_manifest.csv`.

---

## 3. Source Acquisition Status

| Source | Status | Evidence / Next Action |
|---|---|---|
| NCBI Pathogen Detection — Isolates | **Active (Real)** | 2,324,918 rows processed end-to-end & registered |
| NCBI Pathogen Detection — AST | **Active (Real)** | 515,577 rows processed end-to-end & registered |
| BV-BRC Genome AMR | **API Verified** | Fixed `--sample-only` cap bug; verified HTTP 200 (5-row sample). Full snapshot not yet downloaded |
| WHO GLASS-AMR / AMC | **Pending Acquisition** | Adapter ready (`glass.py`); `/v1/gold/clinical` reports `data_status: "unavailable"` |
| ECDC EARS-Net | **Pending Acquisition** | Adapter ready (`earsnet.py`); awaiting downloaded Atlas CSV |
| MicroBIGG-E | **Planned Enrichment** | Adapter ready (`ncbi.py`); awaiting BigQuery/download extract |
| CARD / ARO | **Pending Acquisition** | Reference vocabulary only; awaiting licence & release download |
| ARMD (optional) | **Deferred** | Hospital grain; outside current demo |

---

## 4. Implementation Changes on `demo`

- **Merge & lint fixes:** Resolved `scripts/extract_ncbi_bigquery.py` import conflict preserving streaming/REST recovery and `requirements-extraction.txt` pins (`15f5caf`). Fixed pre-existing Ruff lint/format issues across `scripts/audit_ncbi_relations.py`, `scripts/download_bvbrc_genome_amr.py` (plus `--sample-only` fix), `scripts/extract_ncbi_bigquery.py`, and `tests/unit/test_ncbi_relational_audit.py`.
- **Geography & provenance:** Added `USA` alias + 24 ISO-3166 countries to `config/country_iso_mapping.csv` (`iso-map-v2`), raising mapped isolate coverage from ~48% to **92.72%**. Registered both 2026-12-30 NCBI snapshots in `docs/source_manifest.csv`.
- **Scalable Lakehouse:** Added `src/amr_platform/transforms/ncbi_medallion.py` and `scripts/run_ncbi_demo_pipeline.py` (DuckDB + PyArrow streaming; **~34s** runtime in **2 GB RAM**). Built all 10 Gold marts + `dq_scorecard.json` (10/10 passed) + `release_metadata.json` + quarantine summaries.
- **dbt-duckdb models:** Added `gold_genomic_ncbi.sql`, `gold_gene_sharing.sql`, `gold_coverage_matrix.sql`, and `gold_ncbi_ast_annual.sql` under `dbt/models/gold/` + updated `schema.yml`.
- **Reliability engine:** Replaced `NotImplementedError` stub in `src/amr_platform/ml/anomaly.py` with tested `median_mad_v1` review-priority screening.
- **Governed Serving & Publisher:** Extended `src/amr_platform/serving/duckdb.py` and `scripts/publish_gold.py` allowlists; expanded `src/amr_platform/serving/api.py` with `/v1/overview`, `/v1/provenance`, `/v1/gold/{facets,ast,ast-annual,genomic-trends,gene-sharing,geo,organisms,coverage-matrix,reliability}`, and formula-safe provenance-stamped `/v1/export/{table}`. Preserved zero arbitrary SQL and full backwards compatibility.
- **8-Workspace Frontend:** Built modular React 19 + TypeScript + Tailwind + Apache ECharts 6.1 + TanStack Table dashboard (`ExecutiveOverview`, `TrendExplorer`, `PathogenExplorer`, `GeoAnalysis`, `GenomicEvidence`, `CoverageMatrix`, `ReliabilityInspector`, `ProvenanceExports`, plus grounded `Ask Assistant` drawer) connected directly to live FastAPI endpoints.
- **Tests:** Added `tests/unit/test_anomaly_reliability.py` and `tests/unit/test_ncbi_medallion_and_api.py`.
- **Doc drift fixed:** Updated `config/README.md` (`4g`→`3g`), `dags/amr_lakehouse_dag.py` (`r2://`→`hf://`), and `docs/data_dictionary.md` (removed obsolete wastewater note).

---

## 5. Verification Evidence

| Check | Exact Result |
|---|---|
| `ruff check .` | **All checks passed!** (exit 0) |
| `ruff format --check .` | **71 files already formatted** (exit 0) |
| `pytest tests/unit tests/contract -q` | **93 passed, 1 warning in 5.19s** (exit 0) |
| `scripts/validate_contracts.py` | **12/12 contract fixture groups passed** (exit 0) |
| `scripts/run_ncbi_demo_pipeline.py` | **10/10 DQ checks passed, 10 Gold marts built** (~34s, exit 0) |
| `publish_gold.py --target local --dry-run` (`DATA_MODE=real`) | **11 artifacts & 12 contract groups validated** (exit 0) |
| `frontend` `tsc --noEmit && npm run build` | **Built cleanly** (`dist/assets/index-0Q9pYw3q.js`, 1,470.32 kB, 12.18s, exit 0) |
| `docker compose --profile core config --quiet` | **Passed** (exit 0) |
| Live FastAPI TestClient smoke over real Gold | `overview` real/source (2,324,918 iso, 515,577 AST, 17,270,867 gene annotations, 80 flags); `clinical` unavailable (0); `export` HTTP 200 with provenance header |

---

## 6. How to Reproduce the Demo Locally

```powershell
# 1. Run the scalable NCBI medallion pipeline (requires data/raw/ncbi/*.parquet)
.\.venv\Scripts\python.exe scripts/run_ncbi_demo_pipeline.py --memory-limit 2GB --threads 4

# 2. Start the read-only FastAPI backend (port 8000)
$env:PYTHONPATH = "src"
.\.venv\Scripts\uvicorn.exe amr_platform.serving.api:app --host 127.0.0.1 --port 8000

# 3. Start the React 19 dashboard (separate terminal, port 5173)
cd frontend
npm run dev
```

Open `http://localhost:5173` (dashboard) and `http://127.0.0.1:8000/docs` (OpenAPI).

---

## 7. Known Limitations

- **External sources pending:** Real WHO GLASS-AMR/AMC, ECDC EARS-Net, full BV-BRC snapshot, MicroBIGG-E same-contig enrichment, and CARD/ARO reference data are not yet acquired locally.
- **No `dbt run` executed yet:** SQL models are committed under `dbt/models/gold/`; `~/.dbt/profiles.yml` is not configured locally.
- **Docker `--profile core` runtime not restarted in this session:** Verified Compose syntax (`config --quiet`) and local `.venv` execution; host free RAM was tight (`3.23 GB` free at initial audit).
- **Assistant remains mock deterministic mode:** No live RAG / vector database or LLM inference configured; strictly non-clinical.
- **Bundle chunk warning:** Vite reports a single ~1.47 MB minified JS chunk (ECharts 6.1); code-splitting is a follow-up optimization.
- **Governance:** Do not push or promote `demo` to `develop`/`main` without explicit approval.
