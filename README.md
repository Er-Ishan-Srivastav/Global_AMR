<!--
  GLOBAL AMR DATA HUB
  Flagship product overview + complete engineering & scientific documentation portal.
  Every metric, endpoint, file path and status below reflects verified repository evidence
  on branch `demo` (commit 9e7c548). Planned/conditional capabilities are explicitly marked.
-->

<div align="center">

# GLOBAL AMR
### Multi-Source Antimicrobial Resistance Intelligence &amp; Evidence Platform

**Turn fragmented global AMR surveillance, laboratory AST, genomic detection, and consumption datasets into a governed, provenance-complete, API-backed analytical workspace.**

[![Stage](https://img.shields.io/badge/STAGE-PHASE_0_COMPLETE-2563EB?style=for-the-badge)](docs/PHASE0_ACCEPTANCE_EVIDENCE.md)
[![Branch](https://img.shields.io/badge/BRANCH-demo_local_verified-0F766E?style=for-the-badge)](docs/DEMO_STATUS_2026-12-31.md)
[![DQ Gate](https://img.shields.io/badge/DQ_V2-144%2F144_PASS-15803D?style=for-the-badge)](scripts/run_multisource_dq.py)
[![Tests](https://img.shields.io/badge/PYTEST-121_PASSED-2563EB?style=for-the-badge)](tests/unit/test_wave2_additions.py)
[![dbt](https://img.shields.io/badge/DBT--DUCKDB-12_MODELS_%7C_24_TESTS-FF694B?style=for-the-badge)](docs/GOLD_MODEL_TO_MART_REGISTER.md)
[![Ruff](https://img.shields.io/badge/RUFF-CLEAN-0D9488?style=for-the-badge)](Makefile)
[![Publish](https://img.shields.io/badge/RELEASE_BRIDGE-FAIL--CLOSED-1D4ED8?style=for-the-badge)](scripts/publish_gold.py)

[**Quickstart**](#-quickstart--from-zero-to-dashboard) · [**Workspaces**](#-product-workspaces) · [**Architecture**](#-platform-architecture) · [**Data Catalogue**](#-verified-multi-source-data-catalogue) · [**API Reference**](#-governed-rest-api-reference) · [**DQ & Release Gates**](#-fail-closed-data-quality--publication-bridge) · [**Docs Index**](#-documentation-index)

</div>

---

## 📊 Verified Platform Snapshot (`demo` · Post-`71e0dd9` Wave 2)

| Metric | Verified Value | Evidence / Scope |
|---|---:|---|
| **Active raw snapshots** | **61** SHA-256 verified | Tracked in [`docs/source_manifest.csv`](docs/source_manifest.csv) (+1 optional historical 50K ref) |
| **NCBI assembled isolates** | **2,324,918** rows | 128 taxgroups · `83,476` eligible zero-hit isolates · `17,270,867` gene annotations |
| **NCBI AST observations** | **515,577** rows | 60 taxgroups · `481,137` matched / `34,440` `unmatched_no_asm_acc` retained |
| **MicroBIGG-E contigs** | **10,769 + 8,456** | Core AMR elements (`115` taxgroups) + descriptive same-contig gene pairs (`17.00 GB` BQ) |
| **BV-BRC FTPS AMR rows** | **1,207,585** rows | Strict parse (`0` quarantined) · `122,157` genomes · `99.98%` genome summary match |
| **ECDC EARS-Net invasive** | **94,867 → 23,815** | 2000–2025 · 31 countries · all **8** invasive pathogens · `0` arithmetic diffs > 1 pp |
| **WHO GHO & GLASS** | **88,056** parsed rows | GHO AMR `7,711` · GHO AMC `3,600` · GLASS-AMU `60,591` · GLASS-AMR `16,154` (**41 CSVs**, 2018–2024) |
| **India ICMR AMRSN** | **1,287 + 2,786** rows | **8-yr PDF archive (`2018–2025`, `1,551` pp)** · 2025 (`1,287`) + **2021–2024 (`2,786`, `45/45` tables)** |
| **CARD/ARO ontology** | **6,463** entries | Composite PK `(ARO Accession, Model ID)` · restricted McMaster terms preserved |
| **Gold Parquet marts** | **23** marts | **`12`** dbt SQL views + **`24`** `dbt test` checks + `11` Python-authoritative |
| **Quality & contract gates** | **144 / 144** DQ PASS | Manifest SHA-256, row conservation, arithmetic, uniqueness, provenance & hash binding |
| **Automated test suite** | **121** passed | `0` failures · Ruff clean (`84` files formatted) · BM25 RAG + optional Ollama/OpenAI-compat synthesis |
| **API & Dashboard** | **33** routes · **9** views | FastAPI + read-only DuckDB + code-split React 19 (`14.61 kB` entry) + ECharts 6.1 |

> **Verification boundary:** Numbers above are locally verified against immutable snapshots under gitignored `data/raw/`. **Global AMR is not production-deployed** and is intended for research, epidemiology, and education—never automated clinical diagnosis, prescribing, or dosing.

---

## 💡 Why Global AMR?

Public AMR data is rich—but fractured across incompatible portals, spreadsheet exports, FTPS dumps, PDF bulletins, and genomic warehouses. Naive aggregation destroys the denominators that make resistance figures scientifically valid.

| Without Global AMR | With Global AMR Data Hub |
|---|---|
| Manual downloads scattered across NCBI, BV-BRC, WHO, ECDC, and PDFs | Unified reproducible acquisition scripts, manifests, SHA-256 hashes & extraction notes |
| Clinical prevalence silently mixed with AST counts, AMC volumes, or gene hits | **Strict grain separation** across clinical, observation, consumption, genomic, and reference marts |
| `NULL` values coerced to `0`, zero-hit isolates dropped from denominators | **Explicit `NULL` vs `0` semantics** and **zero-hit eligible isolates preserved** in denominators |
| Silent CSV/TSV parse errors (`ignore_errors=true`) drop malformed rows | **Strict parsing + quarantine** enforcing `raw_rows == accepted_rows + quarantined_rows` |
| Static spreadsheets & hardcoded demo charts with no audit trail | **Fail-closed release bridge** binding every Gold Parquet mart to a fresh 49-check DQ scorecard |
| Arbitrary SQL endpoints or ungrounded AI chatbots | **Allowlisted read-only FastAPI + DuckDB**; assistant clearly labelled deterministic mock until Wave 2 RAG |

---

## 🖥️ Product Workspaces

The React 19 + TypeScript + Tailwind + Apache ECharts 6.1 frontend ([`frontend/src/App.tsx`](frontend/src/App.tsx)) connects directly to governed FastAPI endpoints—with loading, empty, error, denominator, source-release, and data-status indicators on every screen.

| # | Workspace | Primary Analytical Capability | Key API Endpoint(s) |
|---|---|---|---|
| **1** | **Executive Overview** | Platform KPIs, release freshness, DQ gate summary, source status banner, and high-level surveillance signals | `/v1/overview`, `/v1/meta/status` |
| **2** | **Multi-Source Benchmarks** | Side-by-side exploration of ECDC EARS-Net (all 8 pathogens), WHO GHO AMR vs AMC, GLASS-AMR sample, GLASS-AMU AWaRe, BV-BRC, and CARD/ARO | `/v1/gold/earsnet`, `/v1/gold/who-amr`, `/v1/gold/who-amc`, `/v1/gold/bvbrc`, `/v1/gold/glass-amr-sample`, `/v1/gold/glass-amu-aware`, `/v1/gold/card-aro` |
| **3** | **AMR Trend Explorer** | Historical observation trends by organism, antimicrobial, and year with explicit sample sizes & Wilson 95% CIs | `/v1/gold/ast-annual`, `/v1/gold/clinical`, `/v1/gold/facets` |
| **4** | **Pathogens & Drugs** | Filtered organism × antimicrobial exploration at AST observation grain with tested/resistant counts | `/v1/gold/ast`, `/v1/gold/organisms` |
| **5** | **Geographic Analysis** | ISO-3 mapped country views (`EL→GRC`, `UK→GBR`, `LI→LIE`) preserving separate isolate vs AST rows & unmapped status | `/v1/gold/geo` |
| **6** | **Genomic Evidence** | Eligible isolate gene-hit frequency (incl. zero-hit denominators), annual genomic trends, and descriptive multi-species gene sharing | `/v1/gold/genomic`, `/v1/gold/genomic-trends`, `/v1/gold/gene-sharing` |
| **7** | **Source Coverage** | Taxgroup × source completeness matrix, nullness profiling, and eligibility coverage diagnostics | `/v1/gold/coverage`, `/v1/gold/coverage-matrix` |
| **8** | **DQ & Reliability** | Robust `median_mad_v1` historical anomaly review flags (min 4 yrs, min 30 tested) — explicitly **non-forecasting** | `/v1/gold/reliability`, `/v1/anomalies` |
| **9** | **Provenance & Exports** | Source manifest viewer, checksums, release metadata, licence caveats, and formula-safe CSV/JSON exports | `/v1/provenance`, `/v1/catalog`, `/v1/export/{table_name}` |
| **+** | **Assistant Drawer** | Interactive methodology & concept explainer (*currently labelled **mock deterministic mode** — Wave 2 RAG planned*) | `POST /v1/ask` |

> **Design rule:** Every headline metric keeps its source name, release identifier, period, numerator, denominator, coverage note, and `data_status` badge (`source` / `partial` / `unavailable` / `mock`).

---

## 🏗️ Platform Architecture

Global AMR uses a **two-zone architecture** separated by a **fail-closed publication trust boundary**: Zone A builds and certifies analytical marts locally; Zone B serves only approved, read-only Gold outputs.

```mermaid
flowchart TB
    subgraph INPUTS["01 · VERIFIED PUBLIC & REFERENCE SOURCES"]
      A["NCBI Pathogen Detection<br/>Isolates (2.32M) & AST (515K)"]
      B["BV-BRC FTPS<br/>AMR (1.21M) & Genomes (1.06M)"]
      C["WHO GHO OData & GLASS<br/>AMR · AMC · AMU (60.6K) · Sample (770)"]
      D["ECDC EARS-Net<br/>8 Pathogens · 2000–2025 (94.9K)"]
      E["CARD/ARO Ontology (6,463)<br/>ICMR AMRSN PDFs (3 indexed)"]
    end

    subgraph ZONE_A["02 · ZONE A — LOCAL MEDALLION LAKEHOUSE"]
      RAW["RAW · Immutable Snapshots<br/>data/raw/ · SHA-256 · Manifest"]
      BRZ["BRONZE · Source-Preserving Parquet<br/>Strict parse · No ignore_errors"]
      SLV["SILVER · Typed Canonical Tables<br/>Explicit PKs · ISO-3 v2 · Lineage"]
      QUR["QUARANTINE · Rejected & Unmapped<br/>bvbrc_ingest_report.json"]
      GLD["GOLD · 19 Separate-Grain Marts<br/>7 dbt-duckdb SQL Views + 12 Python"]
      DQ["DQ V2 · 49/49 Fail-Closed Gates<br/>pipeline_run_id · Input SHA-256 Binding"]
      RAW --> BRZ --> SLV --> GLD --> DQ
      BRZ --> QUR
      SLV --> QUR
    end

    subgraph BRIDGE["03 · FAIL-CLOSED RELEASE BRIDGE"]
      PUB["scripts/publish_gold.py<br/>Scorecard v2 · Freshness · Provenance<br/>Missing-Manifest & Duplicate Guards"]
      REL["Manifested Release Package<br/>source_manifest.csv + release_metadata.json<br/>Local (or optional HF Datasets)"]
      PUB --> REL
    end

    subgraph ZONE_B["04 · ZONE B — READ-ONLY SERVING PLANE"]
      DDB["DuckDB Read-Only Query Engine<br/>Parameterised · Allowlisted Tables"]
      API["FastAPI Governed API (29 routes)<br/>OpenAPI · Formula-Safe Export"]
      UI["React 19 + Apache ECharts 6.1<br/>9 Interactive Workspaces"]
      DDB --> API --> UI
    end

    INPUTS --> RAW
    DQ --> PUB
    REL --> DDB

    classDef src fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    classDef lake fill:#dcfce7,stroke:#15803d,color:#14532d
    classDef gate fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef serve fill:#ccfbf1,stroke:#0f766e,color:#134e4a
    class A,B,C,D,E src
    class RAW,BRZ,SLV,QUR,GLD,DQ lake
    class PUB,REL gate
    class DDB,API,UI serve
```

### Technology Stack

| Layer | Technologies Used | Purpose |
|---|---|---|
| **Ingestion & Validation** | Python 3.11, `pyarrow`, `google-cloud-bigquery`, stdlib XML/tarfile/csv, `pypdf` | Streaming extraction, checksums, strict TSV parsing, archive safety |
| **Lakehouse & Storage** | DuckDB 1.11.1 (local), Apache Parquet (ZSTD), PySpark 3.5.7 & SeaweedFS Iceberg *(Phase 0 verified)* | Memory-bounded medallion transforms (2 GB cap), immutable snapshots |
| **Transformations** | [`dbt-duckdb`](dbt/) (`dbt=1.10.8`), modular Python DuckDB SQL transforms | 7 executed dbt SQL views + 12 Python-authoritative Gold marts |
| **Statistical Reliability** | Wilson 95% CI, confidence tiers, `median_mad_v1` ([`ml/anomaly.py`](src/amr_platform/ml/anomaly.py)) | Uncertainty quantification & non-forecasting review flags |
| **API & Serving** | FastAPI, Uvicorn, DuckDB read-only, OpenAPI, Pydantic | 29 governed read-only endpoints + formula-safe CSV export |
| **Frontend Workspace** | React 19, TypeScript, Vite 6.4, Tailwind CSS, TanStack Query, Apache ECharts 6.1, Lucide | Responsive 9-workspace interactive intelligence UI |
| **Quality & CI** | pytest (116 tests), Ruff, JSON Schema contracts, GitHub Actions, Docker Compose profiles | Automated lint, format, contract, and fail-closed release gates |

---

## 📦 Verified Multi-Source Data Catalogue

Every active raw snapshot resides locally under gitignored `data/raw/`, is never modified in place, and is checksum-verified in [`docs/source_manifest.csv`](docs/source_manifest.csv).

| Priority | Source ID | Domain / Grain | Verified Scope | Status | Licence / Redistribution Terms |
|---|---|---|---|---|---|
| **#1** | `ncbi_ast_20261230` | AST observation | **515,577** rows · 60 taxgroups · 146 antibiotics | **PASS** | US Federal Public Domain (verify upstream terms) |
| **#2** | `ncbi_isolates_20261230` | Assembled isolate | **2,324,918** rows · 128 taxgroups · 45 cols · `83,476` zero-hit | **PASS** | US Federal Public Domain (verify upstream terms) |
| **#3** | `bvbrc_genome_amr_20240913` | Genome-linked AST/MIC | **1,207,585** rows · `122,157` genomes · `530,901` null pheno | **PASS** | BV-BRC / PATRIC Open Access (review attribution) |
| **#3** | `bvbrc_genome_summary_20240913` | Genome metadata | **1,059,046** rows · unique `genome_id` · `99.98%` AMR match | **PASS** | BV-BRC / PATRIC Open Access (review attribution) |
| **#4** | `who_gho_amr_20261231` | Country AMR indicators | **7,711** rows (`AMR_INFECT_ECOLI`, `MRSA`, WHO-GASP) | **PASS** | WHO Data Policy (verify wording before redistribution) |
| **#4** | `who_gho_amc_20261231` | Country AMC indicators | **3,600** rows (`GLASSAMC_TC`, `AWARE`, `GPW13_T4B`) | **PASS** | WHO Data Policy (disjoint from AMR) |
| **#4** | `who_glass_amu_2016_2024` | Consumption (XLSX) | **60,591** rows (`context=635`, `ATC4=57,560`, `AWaRe=2,396`) | **PASS** | WHO Data Policy (disjoint from AMR) |
| **#4** | `who_glass_amr_*` (41 CSVs) | Clinical AMR portal | **16,154** count rows (12/12 2024 + 5-yr 2020–2024 Bloodstream/SDG + 5 TS) | **EXPANDED (2020–2024)** | WHO Data Policy — [register](docs/glass_amr_selection_register.csv); *P. aeruginosa* absent from portal |
| **#5** | `ecdc_earsnet_20261231` | Invasive clinical AMR | **94,867** raw → **23,815** Gold · 31 countries · 8 pathogens | **PASS** | ECDC Open Data / Copyright Notice |
| **#6** | **Vivli ATLAS** | Isolate-level MIC | Access-controlled clinical trial surveillance | **MANUAL DUA** | Requires human registration & DUA ([request guide](docs/extraction_notes/vivli_atlas_request.md)) |
| **#7** | `icmr_amrsn_report_{2018..2025}` | India PDF reports & S% | 8 `%PDF-` files (`1,551` pp) · **1,287** (2025) + **2,786** (2021–2024, `45/45` tables) | **EXTRACTED** | Copyright ICMR — **citation only, non-redistributable** (NCDC HTTP 404; upstream `9017/113156` typo flagged in 2022 p.129 & 2023 p.118) |
| **Ref** | `card_aro_reference_latest` | Reference ontology | **6,463** rows (`6,458` AROs, `5` multi-model) | **PASS** | **Restricted use:** Use or reproduction by commercial organizations, including for non-commercial research, requires written permission from McMaster University. Commercial use requires a written licence and user fee. Consult the original CARD terms before reuse. |
| **Opt** | `ncbi_isolates_browser_50k` | Phase 0 baseline slice | `50,000` isolates across 10 groups | **SKIPPED_OPT** | Explicitly optional historical reference |
| **Contig** | `microbigge_*_20261231` | Contig / element hits | **115** taxgroups · **10,769** elements · **8,456** co-occur pairs (`17.00 GB` BQ) | **PASS** | US Federal Public Domain ([extraction note](docs/extraction_notes/microbigge_dryrun_20261231.md)) |

> **Important licence notice:** Neither raw datasets nor copyrighted ICMR PDFs nor the CARD archive are committed to Git or bundled for commercial redistribution. See [`docs/extraction_notes/card_aro_20261231.md`](docs/extraction_notes/card_aro_20261231.md) and [`docs/source_manifest.csv`](docs/source_manifest.csv) for exact terms.

---

## 🗄️ Medallion Lakehouse & Analytical Layer

### Layer Contract

1. **Raw (`data/raw/`)** — Immutable original files + SHA-256 + retrieval date + release identifier + extraction notes.
2. **Bronze (`data/bronze/`)** — Source-preserving ZSTD Parquet with ingestion metadata (`_bronze_source_file`, `_bronze_source_sha256`, `_bronze_ingested_at`).
   - **BV-BRC strict ingest ([`multisource_medallion.py`](src/amr_platform/transforms/multisource_medallion.py)):** Attempts DuckDB `ignore_errors=false, strict_mode=true` first; falls back to streaming quarantine capturing malformed lines with `_quarantine_reason` into `rejected_amr_rows.parquet` (physical-line assumption documented for non-embedded-newline TSV). Enforces `raw_rows == accepted_rows + quarantined_rows` and writes `bvbrc_ingest_report.json`. Current result: **`duckdb_strict`, `1,207,585` accepted, `0` quarantined**.
3. **Silver (`data/silver/`)** — Typed canonical tables, explicit primary keys, ISO-3 country mapping (`config/country_iso_mapping.csv` v2), quarantined anomalies, and verified extraction reports.
   - **CARD/ARO hardened extraction:** Rejects path traversal, symlinks, hardlinks, >100 MB members, and missing headers; verifies extracted `aro_index.tsv` SHA-256 and enforces composite PK **`(ARO Accession, Model ID)`** (`6,463/6,463` unique, `0` nulls).
4. **Gold (`data/gold/`)** — **19 analytical marts** stamped with `data_status="source"`, `data_source`, and `source_release`. **7 marts** are covered by executed `dbt/models/gold/*.sql` views (`PASS=7 WARN=0 ERROR=0`); **12** are intentionally Python-authoritative (statistical loops, XLSX XML, multi-section portal CSVs, or thin rollups). See the complete mapping in [`docs/GOLD_MODEL_TO_MART_REGISTER.md`](docs/GOLD_MODEL_TO_MART_REGISTER.md).

### Executed `dbt-duckdb` Gold Models (`dbt/models/gold/`)

| Model | Source Grain | Purpose |
|---|---|---|
| `gold_benchmark_earsnet.sql` | `country_iso3 × year × pathogen × antimicrobial` | All 8 invasive EARS-Net pathogens with Wilson 95% CIs |
| `gold_card_aro_summary.sql` | `amr_gene_family × resistance_mechanism` | Reference ontology rollup (non-epidemiological) |
| `gold_coverage_matrix.sql` | `source_name × taxgroup_name` | Eligibility & missingness coverage matrix |
| `gold_gene_sharing.sql` | `gene_symbol` (≥2 taxgroups) | Descriptive cross-species sharing (non-causal) |
| `gold_genomic_ncbi.sql` | `taxgroup_name × year × gene_symbol` (≥10 hits) | Annual genomic hit frequencies w/ zero-hit denominator |
| `gold_glass_amu_aware.sql` | `country × year × AWaRe` | WHO GLASS-AMU Access/Watch/Reserve consumption |
| `gold_ncbi_ast_annual.sql` | `taxgroup_name × antibiotic × year` | Annual AST observation resistance counts |

---

## 🛡️ Fail-Closed Data Quality & Publication Bridge

Global AMR treats publication as a **cryptographically bound trust gate**, not a file copy.

### 1. Multi-Source DQ Scorecard (`v2.0-audit-remediated`)

[`scripts/run_multisource_dq.py`](scripts/run_multisource_dq.py) runs **49 fail-closed checks** and emits `data/gold/multisource_dq_scorecard.json` containing:
- `scorecard_version`, `built_at_utc`, deterministic `pipeline_run_id`, and `freshness_policy`
- `manifest_sha256`, `gold_artifact_sha256` (all 19 Parquet marts), and `silver_report_sha256` (BV-BRC & CARD reports)
- `skipped_optional_sources` (explicitly listing `ncbi_isolates_browser_50k`)
- Per-check evidence: `name`, `passed`, `status`, `expected`, `observed`, `detail`, `source_id`, `executed_at_utc`

**Check families covered (49/49 PASS):**
- **Manifest completeness & integrity:** Required 14-source inventory, no duplicates, no unknown IDs, explicit optional skip, non-empty SHA-256 verification, and exact integer row counts for all 9 tabular raw files.
- **ECDC EARS-Net (8 checks):** Raw→Bronze conservation, pipe delimiter parsing, unique Gold key, all 8 pathogens, valid denominators, Wilson CI bounds `[0, 100]`, 100% ISO-3 mapping, percentage arithmetic ±1.0 pp.
- **BV-BRC (6 checks):** Strict conservation (`raw == accepted + quarantined`), Bronze→Gold sum conservation (`1,207,585`), non-empty antibiotic IDs, null-phenotype preservation (`530,901`), valid denominators, unique `genome_summary.tsv` `genome_id`.
- **WHO GHO & GLASS (6 checks):** Non-empty AMR/AMC, zero AMC-in-AMR overlap, GLASS-AMU Excel conservation (`60,591`), valid GLASS-AMR counts, persistent `glass_amr_percentage_arithmetic` (±1.0 pp).
- **CARD/ARO & Gold provenance (2 checks):** Composite PK `(ARO Accession, Model ID)` unique & non-null (`6,463/6,463`), plus `data_status='source'`, non-empty `data_source`, and non-empty `source_release` on every Gold Parquet mart.

### 2. Fail-Closed Publisher ([`scripts/publish_gold.py`](scripts/publish_gold.py))

Before releasing **any** real Gold package (`DATA_MODE != 'mock'` or `--target huggingface`), the publisher enforces:
1. Unified relative-path allowlist (blocks symlinks, path traversal, nested paths, and unapproved files).
2. JSON Schema contract fixture validation (`validate_all_contract_fixtures()`).
3. Mandatory `multisource_dq_scorecard.json` presence, valid JSON, `scorecard_version == "2.0-audit-remediated"`, `passed == True`, `checks_passed == checks_total`, empty `failed_checks`, and **exact-once uniqueness** of every mandatory check name.
4. **Freshness & hash binding:** `built_at_utc` age ≤ `168h` (configurable via `--max-scorecard-age-hours`), `built_at_utc >=` latest Parquet `mtime`, and exact SHA-256 match for every published Gold Parquet mart, bound Silver ingest reports, and required `docs/source_manifest.csv` (**missing required manifest raises `ValueError`, never skipped**).
5. **Parquet provenance:** Every real Parquet file must carry `data_status="source"`, non-empty `data_source`, and non-empty `source_release`.
6. **Synthetic isolation:** `--allow-synthetic` is **forbidden** with non-mock `DATA_MODE` or `--target huggingface`; synthetic CI test runs execute exclusively under `gold-synthetic-isolated-*` with `synthetic_isolated: true`.

---

## 🔌 Governed REST API Reference

Served by FastAPI ([`src/amr_platform/serving/api.py`](src/amr_platform/serving/api.py)) over read-only DuckDB ([`src/amr_platform/serving/duckdb.py`](src/amr_platform/serving/duckdb.py)). Interactive Swagger UI is available at `/docs`.

**Security posture:** Parameterised queries only · strict table allowlist · **zero arbitrary SQL execution** · formula-safe CSV export (neutralizes `=`, `+`, `-`, `@` injection) · loopback binding by default (`127.0.0.1:8000`).

| Group | Method & Endpoint | Description |
|---|---|---|
| **Platform & Governance** | `GET /health` | Liveness and service health check |
| | `GET /v1/meta/status` | Active `data_mode`, release ID, and serving metadata |
| | `GET /v1/catalog` | Registered datasets, grain definitions, and allowlisted tables |
| | `GET /v1/overview` | Executive KPI bundle + DQ scorecard summary |
| | `GET /v1/provenance` | Source manifest records, SHA-256 digests, and licences |
| | `GET /v1/coverage` | High-level coverage summary across active domains |
| | `GET /v1/indicators` | Supported clinical/consumption indicator catalogue |
| **NCBI Genomic & AST** | `GET /v1/gold/facets` | Dynamic filter values (taxgroups, drugs, years, countries) |
| | `GET /v1/gold/clinical` | Clinical trend table (mode-aware) |
| | `GET /v1/gold/genomic` | Gene-hit summary with zero-hit eligible denominators & Wilson CIs |
| | `GET /v1/gold/genomic-trends` | Annual genomic hit frequency trends (≥10 hits) |
| | `GET /v1/gold/gene-sharing` | Descriptive cross-species gene sharing (non-causal) |
| | `GET /v1/gold/ast-annual` | Annual NCBI AST observation resistance summaries |
| | `GET /v1/gold/ast` | Filtered taxgroup × antibiotic × year × country AST observations |
| | `GET /v1/gold/geo` | ISO-3 geographic summary (separate isolate vs AST rows) |
| | `GET /v1/gold/organisms` | Organism-level isolate and AST count summaries |
| | `GET /v1/gold/coverage` | Source-level coverage rollup |
| | `GET /v1/gold/coverage-matrix` | Source × taxgroup completeness matrix |
| | `GET /v1/gold/reliability` | Historical `median_mad_v1` trend reliability flags |
| | `GET /v1/anomalies` | Filtered anomaly review items (non-forecasting) |
| **Multi-Source & Ref** | `GET /v1/gold/earsnet` | ECDC EARS-Net invasive surveillance (8 pathogens, 2000–2025) |
| | `GET /v1/gold/who-amr` | WHO GHO AMR indicators (disjoint from AMC) |
| | `GET /v1/gold/who-amc` | WHO GHO AMC consumption indicators |
| | `GET /v1/gold/glass-amr-sample` | WHO GLASS-AMR portal count rows *(explicitly labelled partial sample)* |
| | `GET /v1/gold/glass-amu-aware` | WHO GLASS-AMU Access/Watch/Reserve consumption |
| | `GET /v1/gold/bvbrc` | BV-BRC genome-linked AMR summary (incl. null-phenotype count) |
| | `GET /v1/gold/card-aro` | CARD/ARO gene-family & mechanism reference summary |
| | `GET /v1/gold/india-icmr` | ICMR AMRSN 2025 India multi-year trends (**% Susceptible, S%**) |
| | `GET /v1/gold/india-icmr-historical` | Historical cross-report ICMR AMRSN trends (`2021–2024`, `upstream_pdf_arithmetic_flag`) |
| | `GET /v1/gold/microbigge-elements` | MicroBIGG-E core AMR element/contig summaries (coverage & identity) |
| | `GET /v1/gold/contig-cooccurrence` | Descriptive same-contig AMR gene co-occurrence (non-causal) |
| **Export & Assistant** | `GET /v1/export/{table_name}` | Provenance-stamped, formula-safe CSV/JSON download |
| | `POST /v1/ask` | Grounded local Gold + BM25 doc RAG assistant (`grounded_local_rag_v1`, opt-in Ollama/OpenAI-compat `llm.py`) |

---

## 🚀 Quickstart — From Zero to Dashboard

### Prerequisites

- **Python** `3.11+` (use `.venv`; repository validated on Python `3.11.9`)
- **Node.js** `22+` (validated on `v24.20.0`) & **npm**
- **JDK** `17` (for optional PySpark / Iceberg jobs)
- **Docker** + Compose v2 (optional; run selective profiles only)
- **Local raw data:** Placed under gitignored `data/raw/` (see [`docs/source_manifest.csv`](docs/source_manifest.csv) & `docs/extraction_notes/`). *No raw data? Use `DATA_MODE=mock` with sample fixtures for UI/API development.*

### 1. Clone & Set Up Environment

```powershell
# Windows PowerShell
git clone https://github.com/Er-Ishan-Srivastav/Global_AMR.git
cd Global_AMR
git checkout demo

python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Optional for BigQuery extraction scripts:
# .\.venv\Scripts\python.exe -m pip install -r requirements-extraction.txt
```

```bash
# Linux / macOS / WSL2
git clone https://github.com/Er-Ishan-Srivastav/Global_AMR.git
cd Global_AMR && git checkout demo
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Run Medallion Pipelines, 49-Check DQ Gate, `dbt` & Release Check

```powershell
# A. NCBI isolates + AST medallion pipeline (~34s in 2 GB RAM)
.\.venv\Scripts\python.exe scripts/run_ncbi_demo_pipeline.py

# B. Multi-source pipeline (ECDC, WHO GHO/GLASS, BV-BRC strict parse, CARD/ARO)
.\.venv\Scripts\python.exe scripts/run_multisource_pipeline.py

# C. Fail-closed 49-check DQ scorecard (writes data/gold/multisource_dq_scorecard.json)
.\.venv\Scripts\python.exe scripts/run_multisource_dq.py

# D. Execute all 7 dbt-duckdb SQL models (profiles kept gitignored in data/dbt_profiles/)
Push-Location dbt; ..\.venv\Scripts\dbt.exe run --profiles-dir ..\data\dbt_profiles; Pop-Location

# E. Validate fail-closed Gold release package (dry run — writes nothing)
$env:DATA_MODE = "real"
.\.venv\Scripts\python.exe scripts/publish_gold.py --gold-dir data/gold --target local --dry-run
```

### 3. Launch the API & Interactive Dashboard (One Command)

```powershell
# Windows PowerShell — starts FastAPI (127.0.0.1:8000) + Vite React UI (localhost:5173)
.\scripts\start_demo.ps1 -DataMode real
```

```bash
# Linux / macOS / WSL2
DATA_MODE=real ./scripts/start_demo.sh
```

Or launch separately:

```powershell
# Terminal 1 — FastAPI governed backend (http://127.0.0.1:8000/docs)
$env:DATA_MODE = "real"
$env:PYTHONPATH = "src"
.\.venv\Scripts\uvicorn.exe amr_platform.serving.api:app --host 127.0.0.1 --port 8000

# Terminal 2 — React 19 + ECharts 6.1 workspace (http://localhost:5173)
cd frontend
npm install
npm run dev
```

*(For synthetic smoke testing without raw snapshots, set `$env:DATA_MODE = "mock"` and pass `--allow-synthetic` for isolated local `publish_gold.py` dry runs.)*

### 4. Run Quality & Regression Checks

```powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
$env:PYTHONPATH = "src"
.\.venv\Scripts\pytest.exe tests/unit tests/contract -q
cd frontend; npx tsc --noEmit; npm run build
```

### 5. Optional Docker Compose Profiles *(Start Selectively)*

```bash
docker compose --profile core up -d          # SeaweedFS (S3 :8333, Iceberg :8181) + core services
docker compose --profile mlops up -d         # MLflow tracking (Wave 2)
docker compose --profile stream up -d        # Kafka KRaft replay (Wave 3)
docker compose --profile orchestrate up -d   # Airflow orchestration (Wave 3)
```

---

## 🛠️ CLI Scripts & Makefile Reference

| Script | Purpose |
|---|---|
| [`scripts/extract_ncbi_bigquery.py`](scripts/extract_ncbi_bigquery.py) | Streaming Arrow/Parquet NCBI BigQuery extractor with REST pagination & recovery |
| [`scripts/extract_who_gho_amr.py`](scripts/extract_who_gho_amr.py) | Official WHO GHO OData extractor (separates AMR vs AMC indicators) |
| [`scripts/download_bvbrc_genome_amr.py`](scripts/download_bvbrc_genome_amr.py) | Bounded BV-BRC JSON API extractor (complements FTPS `PATRIC_genomes_AMR.txt`) |
| [`scripts/profile_wave1_sources.py`](scripts/profile_wave1_sources.py) | Source-level profiling, column audit, and completeness checks |
| [`scripts/run_ncbi_demo_pipeline.py`](scripts/run_ncbi_demo_pipeline.py) | End-to-end NCBI Raw → Bronze → Silver → Gold + 10-check DQ |
| [`scripts/run_multisource_pipeline.py`](scripts/run_multisource_pipeline.py) | End-to-end ECDC, WHO GHO/GLASS, BV-BRC strict, and CARD/ARO pipeline |
| [`scripts/run_multisource_dq.py`](scripts/run_multisource_dq.py) | Audit-grade 49-check DQ scorecard generator (`v2.0-audit-remediated`) |
| [`scripts/publish_gold.py`](scripts/publish_gold.py) | Fail-closed, checksum-manifested local/Hugging Face Gold publisher |
| [`scripts/register_raw_source.py`](scripts/register_raw_source.py) | Raw snapshot registrar with synthetic-input rejection |
| [`scripts/audit_ncbi_relations.py`](scripts/audit_ncbi_relations.py) | Isolate ↔ AST relational linkage audit |
| [`scripts/validate_contracts.py`](scripts/validate_contracts.py) | JSON Schema contract fixture validator |
| [`scripts/verify_spark_iceberg_seaweedfs.py`](scripts/verify_spark_iceberg_seaweedfs.py) | Live PySpark 3.5 → SeaweedFS Iceberg v2 verification |

Core `Makefile` targets: `make setup`, `make lint`, `make unit-test`, `make contract-test`, `make test`, `make pipeline-smoke`, `make api`, `make frontend-build`, `make publish-gold`, `make docker-up-core`, `make docker-down`.

---

## 📚 Documentation Index

| Category | Key Documents |
|---|---|
| **Status & Audit Evidence** | [`DEMO_STATUS_2026-12-31.md`](docs/DEMO_STATUS_2026-12-31.md) · [`GOLD_MODEL_TO_MART_REGISTER.md`](docs/GOLD_MODEL_TO_MART_REGISTER.md) · [`PHASE0_ACCEPTANCE_EVIDENCE.md`](docs/PHASE0_ACCEPTANCE_EVIDENCE.md) · [`STAGE_ITERATION_LOG.md`](docs/STAGE_ITERATION_LOG.md) |
| **Architecture & Contracts** | [`PHASE0_ARCHITECTURE_FREEZE.md`](docs/PHASE0_ARCHITECTURE_FREEZE.md) · [`architecture.md`](docs/architecture.md) · [`decisions.md`](docs/decisions.md) · [`contract_index.md`](docs/contract_index.md) · [`data_dictionary.md`](docs/data_dictionary.md) · [`serving_contract.md`](docs/serving_contract.md) · [`PROJECT_EXECUTION_BLUEPRINT.md`](docs/PROJECT_EXECUTION_BLUEPRINT.md) |
| **Source Registers & Manifests** | [`source_manifest.csv`](docs/source_manifest.csv) · [`SOURCE_FEASIBILITY_REGISTER.md`](docs/SOURCE_FEASIBILITY_REGISTER.md) · [`glass_amr_selection_register.csv`](docs/glass_amr_selection_register.csv) · [`BV_BRC_ACQUISITION.md`](docs/BV_BRC_ACQUISITION.md) |
| **Extraction Notes** | [`ncbi_synchronized_extraction.md`](docs/extraction_notes/ncbi_synchronized_extraction.md) · [`ncbi_isolates_20261230.md`](docs/extraction_notes/ncbi_isolates_20261230.md) · [`ncbi_ast_20261230.md`](docs/extraction_notes/ncbi_ast_20261230.md) · [`bvbrc_amr_20240913.md`](docs/extraction_notes/bvbrc_amr_20240913.md) · [`ecdc_earsnet_20261231.md`](docs/extraction_notes/ecdc_earsnet_20261231.md) · [`who_gho_20261231.md`](docs/extraction_notes/who_gho_20261231.md) · [`card_aro_20261231.md`](docs/extraction_notes/card_aro_20261231.md) · [`icmr_amrsn_table_index.md`](docs/extraction_notes/icmr_amrsn_table_index.md) · [`microbigge_dryrun_20261231.md`](docs/extraction_notes/microbigge_dryrun_20261231.md) · [`vivli_atlas_request.md`](docs/extraction_notes/vivli_atlas_request.md) |
| **Operations & Deployment** | [`TEAM_QUICKSTART.md`](docs/TEAM_QUICKSTART.md) · [`runbook.md`](docs/runbook.md) · [`demo_script.md`](docs/demo_script.md) · [`cloud_deployment.md`](docs/cloud_deployment.md) · [`environment.md`](docs/environment.md) · [`branch_workflow.md`](docs/branch_workflow.md) |
| **Team & Governance** | [`team_workstreams.md`](docs/team_workstreams.md) · [`P1_P6_TASK_BOARD.md`](docs/P1_P6_TASK_BOARD.md) · [`REQUIREMENTS_TRACEABILITY.md`](docs/REQUIREMENTS_TRACEABILITY.md) · [`assistant_architecture.md`](docs/assistant_architecture.md) · [`GITHUB_ADMIN_SETUP.md`](docs/GITHUB_ADMIN_SETUP.md) |

---

## ✅ Latest Verification Evidence & Honest Limitations

### Exact Command Results (Local `demo` at `9e7c548`)

| Check | Exact Result |
|---|---|
| `scripts/run_multisource_dq.py` | **exit 0 — 49/49 PASS** (`failed_checks=[]`, `skipped_optional=["ncbi_isolates_browser_50k"]`) |
| `scripts/publish_gold.py --target local --dry-run` (`DATA_MODE=real`) | **exit 0 — 22 artifacts & 12 contract groups validated; DQ 49/49 verified** |
| `ruff check .` & `ruff format --check .` | **exit 0 — All checks passed! (`79` files formatted)** |
| `pytest tests/unit/test_audit_remediation.py tests/unit/test_security_release_integrity.py -q` | **exit 0 — 28 passed in 6.39s** |
| `pytest tests/unit tests/contract -q` | **exit 0 — 116 passed, 1 warning in 12.22s** |
| `dbt run --profiles-dir ..\data\dbt_profiles` | **exit 0 — PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=7 (`0.48s`)** |
| `scripts/run_multisource_pipeline.py` *(verified at `b05f891`)* | **exit 0** (`bvbrc`: `duckdb_strict`, `0` quarantined; `card_aro`: `6,463` rows) |
| `frontend`: `npx tsc --noEmit && npm run build` *(verified at `b05f891`)* | **exit 0** (`dist/assets/index-ClAiYA6v.js`, `1,483.52 kB`, `11.94s`) |

### Open Items & Honest Limitations

- **WHO GLASS-AMR full specimen matrix:** Local portal export is a `770`-row partial sample (`downloaded_partial_sample`); full country×pathogen×specimen matrix requires additional portal selections tracked in [`docs/glass_amr_selection_register.csv`](docs/glass_amr_selection_register.csv).
- **ICMR 2023 & NCDC bulletins + structured table extraction:** 2022/2024/2025 ICMR PDFs are acquired and table-indexed locally; numerical extraction into Silver/Gold is pending.
- **MicroBIGG-E:** Live BigQuery schema verified (`amr_method`, `pct_ref_coverage`, `pct_ref_identity`); `11.9 GB`/organism dry-run awaits scan quota approval.
- **Vivli ATLAS:** Requires manual institutional registration and DUA approval at `https://amr.vivli.org/`.
- **Evidence Assistant:** Clearly labelled **mock deterministic mode** (Wave 2 Pydantic AI v2 + grounded RAG not yet wired).
- **Frontend bundle:** Single ECharts chunk (`~1.48 MB`); code-splitting recommended before public deployment.
- **Production deployment:** Not yet deployed online; optional Hugging Face Gold upload and cloud serving remain pre-production.

---

## 🔬 Scientific Guardrails & Non-Negotiables

1. **Separate analytical grains.** Clinical prevalence, AST observations, AMC consumption, genomic gene-hit frequency, and reference ontologies are never merged into an undifferentiated metric.
2. **Preserve the genomic denominator.** Gene-hit frequency divides by *all* eligible assembled isolates—including eligible isolates with zero AMR findings.
3. **Distinguish `NULL` from `0`.** `NULL` = unavailable; `0` = measured zero.
4. **Quarantine uncertainty.** Malformed or unmapped records are surfaced in quarantine with explicit reasons, never silently dropped.
5. **Expose the calculation.** Every published measure keeps source release, numerator, denominator, coverage, and confidence context.
6. **Use defensible uncertainty.** Wilson 95% confidence intervals and explicit confidence tiers accompany rates.
7. **Avoid causal claims.** Gene sharing and same-contig co-occurrence are descriptive observations—not transmission proof.
8. **Keep anomaly review in its lane.** `median_mad_v1` flags prioritize historical review—never forecasting or outbreak prediction.
9. **Label synthetic data.** Synthetic fixtures are isolated for engineering tests only and never presented as surveillance evidence.

Out of scope: diagnosis, prescribing, dosing, patient-level EMR/PHI, wastewater surveillance, and future resistance forecasting.

---

## 👥 Team & Governance

Global AMR is maintained by six named team members with paired review and explicit workstream boundaries:

| Team Member | Role | Workstream | Primary Responsibility | Review Partner |
|---|---|---|---|---|
| **Ishan Srivastav** | Team Lead / Platform & Analytics | P1 · Platform & Integration | Architecture, lakehouse, DQ/release gates, governance | Harshavardhan Tarachand Dhole |
| **Ankita Rajendra Hiwale** | ML Engineer | P5 · Statistics & ML | Wilson CIs, anomaly methodology, evaluation | Ishan Srivastav |
| **Harshavardhan Tarachand Dhole** | Full-stack Developer | P6 · Product Experience | React workspace, API integration, provenance UI | Kshitij Dhiraj Jaiswal |
| **Kshitij Dhiraj Jaiswal** | QA & Reliability Engineer | P4 · Quality & Reliability | Contract/regression tests, CI evidence, acceptance | Rutik Bhupal Dhere |
| **Rutik Bhupal Dhere** | Data Engineer – Batch | P2 · Clinical Surveillance | WHO GLASS-AMR/AMC & ECDC EARS-Net ingestion | Siddhi Sandip Patil |
| **Siddhi Sandip Patil** | Data Engineer – Streaming | P3 · Genomic & Reference | NCBI isolates, BV-BRC, CARD/ARO & MicroBIGG-E | Rutik Bhupal Dhere |

### Branch & Contribution Flow

```text
feature/<contributor> ──PR──▶ develop ──PR──▶ main (approved release baseline)
                                                
demo  ── isolated solo multi-source demonstration track (verified commits only)
```

- Direct pushes to `main` and `develop` are excluded from the workflow. **Audit qualification (2026-12-29):** active GitHub rulesets currently require zero human approvals until updated by a repository admin ([`docs/branch_workflow.md`](docs/branch_workflow.md)).
- AI coding agents must read [`AGENTS.md`](AGENTS.md), [`docs/PHASE0_ARCHITECTURE_FREEZE.md`](docs/PHASE0_ARCHITECTURE_FREEZE.md), [`docs/decisions.md`](docs/decisions.md), and [`docs/DEMO_STATUS_2026-12-31.md`](docs/DEMO_STATUS_2026-12-31.md) before modifying code or documentation.

---

<div align="center">

### The ambition is global. The evidence must stay grounded.

**Global AMR Data Hub** — *One platform · Distinct evidence · Transparent methodology · Fail-closed releases*

<sub>Open-source, local-first, reproducible · Built responsibly for public-health research and education.</sub>

</div>
