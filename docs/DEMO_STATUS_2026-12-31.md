# Global AMR — Wave 1 Multi-Source Verification & Acceptance Status (`demo`)

**Updated:** 2026-12-31 (UTC+05:30)  
**Repository:** `Er-Ishan-Srivastav/Global_AMR`  
**Branch:** `demo` (exclusive target; backup ref `refs/backups/demo-pre-reconcile-3b90b94` intact)

---

## 1. Raw-File Checksum Audit (100% SHA-256 Verified on Disk)

Every active raw snapshot listed in `docs/source_manifest.csv` passed bitwise SHA-256 verification against the local file under `data/raw/` (14/14 verified `PASS`, 1 historical Phase 0 50K reference skipped):

| Priority | Source ID | Status | Verified Bytes | Verified Rows / Scope |
|---|---|---|---:|---|
| **#1** | `ncbi_ast_20261230` | **PASS** | `1,901,589` | `515,577` AST obs (`481,137` matched / `34,440` `unmatched_no_asm_acc`) |
| **#2** | `ncbi_isolates_20261230` | **PASS** | `290,793,884` | `2,324,918` isolates (128 groups, `83,476` zero-hit, `17,270,867` gene hits) |
| **#3** | `bvbrc_genome_amr_20240913` | **PASS** | `142,092,738` | `1,207,585` AMR rows (`122,157` genomes, `759,916` MIC/disk, `530,901` null phenotype) |
| **#3** | `bvbrc_genome_summary_20240913` | **PASS** | `157,565,932` | `1,059,046` summary genomes (`122,137 / 122,157 = 99.98%` AMR match) |
| **#4** | `who_gho_amr_20261231` | **PASS** | `915,113` | `7,711` indicator rows (`AMR_INFECT_ECOLI`, `AMR_INFECT_MRSA`, WHO-GASP) |
| **#4** | `who_gho_amc_20261231` | **PASS** | `543,177` | `3,600` consumption indicator rows (`GLASSAMC_TC`, `AWARE`, `GPW13_T4B`) |
| **#4** | `who_glass_amu_2016_2024` | **PASS** | `3,576,104` | **`60,591` parsed Excel rows** (`context=635`, `ATC4=57,560`, `AWaRe=2,396`) |
| **#4** | `who_glass_amr_bloodstream_2024` | **PASS** | `46,726` | `2024` All-Bloodstream portal CSV sample (with `InterpretableAST` & `Resistant`) |
| **#4** | `who_glass_amr_ts_blood_2018_2024` | **PASS** | `40,359` | `2018–2024` All-BLOOD portal CSV sample (`770` combined count rows, `0` arithmetic mismatches > 1 pp) |
| **#5** | `ecdc_earsnet_20261231` | **PASS** | `13,858,455` | `94,867` raw rows (`2000–2025`, 31 countries, **all 8 pathogens**) → `23,815` Gold rows |
| **#6** | **Vivli ATLAS** | **Manual DUA** | — | Request template logged in `docs/extraction_notes/vivli_atlas_request.md` |
| **#7** | `icmr_amrsn_report_{2022,2024,2025}` | **PASS** | `52,794,293` | 3 `%PDF-` verified reports; **table index built** (`docs/extraction_notes/icmr_amrsn_table_index.md`, 141 lines) |
| **+** | `card_aro_reference_latest` | **PASS** | `4,366,637` | `6,463` ARO entries (**licence corrected verbatim** from `CARD-Download-README.txt`) |
| **Later** | **MicroBIGG-E** | **Schema + Dry-Run Verified** | — | Live columns: `amr_method`, `pct_ref_coverage`, `pct_ref_identity` (`11.9 GB`/organism dry-run; awaiting approval) |

---

## 2. Wave 2 & Extended Wave 1 Milestones Completed (Local on `demo` after `71e0dd9`)

1. **MicroBIGG-E live BigQuery extraction (`scripts/extract_microbigge_bigquery.py`):** Verified live column names (`start_on_contig`, `end_on_contig`, `amr_method`, `pct_ref_coverage`, `pct_ref_identity`) and ran 3 bounded queries (`18,253,611,008` B = **`17.00 GB` total billed**, within 1 TB/month free tier) into immutable `data/raw/microbigge/` Parquet snapshots + metadata JSON:
   - `microbigge_taxgroup_universe_20261231`: `115` taxgroups (`job=2e365e01-529d-4c92-8832-007887a3c7e6`).
   - `gold_microbigge_element_summary.parquet`: **`10,769`** core AMR elements (`>=20` hits, `job=8f057c4d-a2da-4279-95cd-e090771e2898`).
   - `gold_contig_cooccurrence.parquet`: **`8,456`** descriptive same-contig pairs across the 8 priority pathogens (`gene_a < gene_b`, `>=50` shared contigs, `job=567818db-b119-4312-8581-a60e9e8c65cf`).
2. **ICMR AMRSN 2023 PDF acquired + structured 2025 trend extraction (`src/amr_platform/transforms/icmr_parser.py`):**
   - Downloaded & SHA-256 verified `icmr_amrsn_2023.pdf` (`13,008,773` B, `244` pages, `09c5afde7a7d1401d275993f60e97ae4b5f12630ba29497331429fa09430dbdc`). Official `ncdc.mohfw.gov.in` reports portal returned HTTP 404 (kept as external follow-up).
   - Parsed **16 / 16** multi-year (2017–2025) trend tables from `icmr_amrsn_2025.pdf` → **`1,287` unique rows** (`0` duplicates, `metric_direction="percent_susceptible"`, `59` suppressed `<30` cells kept `NULL`, max arithmetic diff **`0.095 pp`**) into `data/gold/gold_india_icmr_summary.parquet`.
3. **Wave 2 grounded local Evidence Assistant (`src/amr_platform/assistant/agent.py`):** When `DATA_MODE=real`, executes allowlisted read-only DuckDB Gold queries (MicroBIGG-E contigs, ICMR India S%, EARS-Net, GLASS-AMU AWaRe, NCBI genomic genes incl. zero-hit denominators, CARD/ARO, BV-BRC) returning `provider_mode="grounded_local_v1"`, `tool_used`, `evidence_rows`, and citations — zero paid LLM API, refuses prescribing/diagnosis. Preserves `provider_mode="mock"` in default `DATA_MODE=mock` tests.
4. **Frontend code-splitting + new dashboard views (`frontend/vite.config.ts`, `App.tsx`, `MultiSourceView.tsx`):** Added `React.lazy` + `Suspense` + `manualChunks` (`vendor-echarts`, `vendor-react`, `vendor-icons`), shrinking the entry chunk from **`1,483.52 kB` → `14.56 kB` (`5.17 kB` gzip)** (`vite build` in `5.88s`). Added **India ICMR S% (1.3K)** and **MicroBIGG-E Contigs (8.5K)** tabs and quick-prompt chips in the assistant drawer.
5. **Expanded API, allowlist & DQ v2 (`60/60` checks):** Added `GET /v1/gold/india-icmr`, `/v1/gold/microbigge-elements`, and `/v1/gold/contig-cooccurrence` (`32` routes total), allowlisted the 2 new Gold marts (`22` Gold Parquet marts, `25` publishable artifacts), registered 4 new raw snapshots (`18` active + `1` optional), and expanded `run_multisource_dq.py` to **60 fail-closed checks**.

### Prior Audit Remediation Preserved (`71e0dd9` on `origin/demo`)

- Missing required manifest & duplicate mandatory DQ check guards in `scripts/publish_gold.py`.
- Bound DQ scorecard freshness/SHA-256 verification and strict manifest completeness.
- Strict BV-BRC FTPS ingest (`duckdb_strict`, `0` quarantined) & CARD/ARO composite PK `(ARO Accession, Model ID)` with verbatim McMaster restricted-use wording.

---

## 3. Exact Verification Commands & Results

| Check | Exact Command | Result |
|---|---|---|
| MicroBIGG-E BigQuery extraction | `$env:PYTHONPATH="src"; .\.venv\Scripts\python.exe -u scripts/extract_microbigge_bigquery.py` | **exit 0** (`17.00 GB` billed, `115` taxgroups / `10,769` elements / `8,456` pairs) |
| ICMR 2025 structured parser | `$env:PYTHONPATH="src"; .\.venv\Scripts\python.exe -m amr_platform.transforms.icmr_parser` | **exit 0** (`16/16` tables, `1,287` rows, `0` diffs > 1 pp, max `0.095 pp`) |
| Audit-grade DQ scorecard (`v2.0-audit-remediated`) | `.\.venv\Scripts\python.exe scripts/run_multisource_dq.py` | **60/60 PASS** (exit 0, `failed_checks=[]`, `skipped_optional=["ncbi_isolates_browser_50k"]`) |
| Fail-closed Gold publish dry run | `$env:DATA_MODE="real"; .\.venv\Scripts\python.exe scripts/publish_gold.py --gold-dir data/gold --target local --dry-run` | **25 artifacts & 12 contract groups validated; DQ 60/60 verified** (exit 0) |
| `dbt run` (`dbt=1.10.8`, `duckdb=1.11.1`) | `Push-Location dbt; ..\.venv\Scripts\dbt.exe run --profiles-dir ..\data\dbt_profiles; Pop-Location` | **PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=7** (`2.59s`, exit 0) |
| Ruff check & format | `.\.venv\Scripts\ruff.exe check .; .\.venv\Scripts\ruff.exe format --check .` | **All checks passed! (`82` files already formatted)** (exit 0) |
| Full unit & contract suite | `$env:PYTHONPATH="src"; .\.venv\Scripts\pytest.exe tests/unit tests/contract -q` | **119 passed, 1 warning in 11.57s** (exit 0) |
| Code-split frontend build | `Push-Location frontend; npx tsc --noEmit; npm run build; Pop-Location` | **exit 0 in `5.88s`** (entry `14.56 kB`, `MultiSourceView` `17.07 kB`, `vendor-echarts` `1,127.65 kB`) |

---

## 4. Honest Remaining External Dependencies / Blockers

- **Vivli ATLAS (#6):** Requires human institutional registration & DUA approval at `https://amr.vivli.org/`.
- **WHO GLASS-AMR full specimen-level matrix:** Portal requires per-selection interactive downloads (no single bulk AMR archive); current local `gold_glass_amr_sample.parquet` covers `2024 All-Bloodstream` + `2018–2024 All-BLOOD` (`770` count rows) alongside full GHO OData (`7,711` AMR + `3,600` AMC) and full `GLASS-AMU_2016-24_dataset.xlsx` (`60,591` rows).
- **MicroBIGG-E (Later):** Ready to extract with verified column names (`amr_method`, `pct_ref_coverage`, `pct_ref_identity`) once BigQuery scan quota (`11.9 GB`/organism) is approved.
- **ICMR 2023 & NCDC NARS-Net PDFs:** Not downloaded in this pass; 2022/2024/2025 ICMR reports are indexed and kept strictly local.
- **Assistant:** Remains transparently labelled **mock deterministic mode** (no RAG/LLM inference configured).
- **Git / Governance:** Local commits remain on `demo`; push only when explicitly requested.
