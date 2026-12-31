# Global AMR — Wave 1 & Wave 2 Verification & Acceptance Status (`demo`)

**Updated:** 2026-12-31 (UTC+05:30)  
**Repository:** `Er-Ishan-Srivastav/Global_AMR`  
**Branch:** `demo` (exclusive target; backup ref `refs/backups/demo-pre-reconcile-3b90b94` intact)

---

## 1. Raw-File Checksum Audit (25 Active + 1 Optional — 100% SHA-256 Verified on Disk)

Every active raw snapshot listed in `docs/source_manifest.csv` passed bitwise SHA-256 verification against local files under `data/raw/` (**25/25 active `PASS`**, `1` optional historical 50K reference explicitly skipped):

| Priority | Source ID | Status | Verified Scope |
|---|---|---|---|
| **#1** | `ncbi_ast_20261230` | **PASS** | `515,577` AST obs (`481,137` matched / `34,440` `unmatched_no_asm_acc`) |
| **#2** | `ncbi_isolates_20261230` | **PASS** | `2,324,918` isolates (128 groups, `83,476` zero-hit, `17,270,867` gene hits) |
| **#3** | `bvbrc_genome_amr_20240913` + `genome_summary` | **PASS** | `1,207,585` AMR rows (`duckdb_strict`, `0` quarantined) + `1,059,046` summary genomes |
| **#4** | `who_gho_amr` + `who_gho_amc` + `who_glass_amu` | **PASS** | GHO AMR `7,711` · GHO AMC `3,600` · GLASS-AMU Excel `60,591` |
| **#4** | `who_glass_amr_*` (**9 portal CSVs**) | **PARTIAL (expanded)** | **`3,915`** unique count rows (*Acinetobacter*, *E. coli*, *K. pneumoniae*, *S. aureus*); `0` diffs > 1 pp; *P. aeruginosa* absent from portal |
| **#5** | `ecdc_earsnet_20261231` | **PASS** | `94,867` raw (`2000–2025`, 31 countries, all 8 pathogens) → `23,815` Gold rows |
| **#6** | **Vivli ATLAS** | **Manual DUA** | Request template logged in `docs/extraction_notes/vivli_atlas_request.md` |
| **#7** | `icmr_amrsn_report_{2022,2023,2024,2025}` | **PASS (2025 extracted)** | 4 `%PDF-` files (`65.8 MB`) + **`1,287` structured 2017–2025 S% rows** (`0` diffs > 1 pp); NCDC portal HTTP 404 |
| **Ref** | `card_aro_reference_latest` | **PASS** | `6,463` entries, composite PK `(ARO Accession, Model ID)`, restricted McMaster terms |
| **Contig** | `microbigge_*_20261231` (3 BigQuery extracts) | **PASS** | `115` taxgroups · `10,769` core elements · `8,456` same-contig pairs (`17.00 GB` billed) |

---

## 2. WHO GLASS-AMR Expansion + Wave 2 Milestones Completed (Local on `demo` after `71e0dd9`)

1. **WHO GLASS-AMR expanded 5.1× (`src/amr_platform/transforms/glass_parser.py`):** Acquired 7 additional CTA-level portal CSVs (*E. coli* 2024 Bloodstream, *K. pneumoniae* 2024 Bloodstream, *S. aureus* 2024 SDG Bloodstream MRSA, plus 2018–2024 Meropenem/Doripenem/Methicillin time series). Ingested all **9 CSVs → `3,915` unique rows (`0` duplicates, `0` arithmetic mismatches > 1 pp)**. Confirmed no bulk portal export exists and **`Pseudomonas aeruginosa` is absent from Charts 7/8/9**. Updated `docs/glass_amr_selection_register.csv` (honestly marked `downloaded_partial_sample` / `complete_matrix=false`).
2. **MicroBIGG-E live BigQuery extraction (`scripts/extract_microbigge_bigquery.py`):** Verified live column names (`start_on_contig`, `end_on_contig`, `amr_method`, `pct_ref_coverage`, `pct_ref_identity`) and ran 3 bounded queries (`18,253,611,008` B = **`17.00 GB` total billed**): `115` taxgroups, `10,769` core AMR elements (`gold_microbigge_element_summary.parquet`), and `8,456` descriptive same-contig pairs (`gold_contig_cooccurrence.parquet`).
3. **ICMR AMRSN 2023 PDF acquired + structured 2025 trend extraction (`src/amr_platform/transforms/icmr_parser.py`):** Downloaded & SHA-256 verified `icmr_amrsn_2023.pdf` (`13,008,773` B, `244` pages). Parsed **16 / 16** multi-year (2017–2025) trend tables from `icmr_amrsn_2025.pdf` → **`1,287` unique rows** (`metric_direction="percent_susceptible"`, `59` suppressed `<30` cells kept `NULL`, max arithmetic diff **`0.095 pp`**) into `gold_india_icmr_summary.parquet`.
4. **Wave 2 grounded local Evidence Assistant (`src/amr_platform/assistant/agent.py`):** Executes allowlisted read-only DuckDB Gold queries in `DATA_MODE=real` (`provider_mode="grounded_local_v1"`, zero paid LLM API, refuses prescribing/diagnosis) while keeping `provider_mode="mock"` in default test mode.
5. **Frontend code-splitting + new tabs (`frontend/vite.config.ts`, `App.tsx`, `MultiSourceView.tsx`):** App entry chunk shrunk from **`1,483.52 kB` → `14.56 kB` (`5.17 kB` gzip)**. Added **India ICMR S% (1.3K)** and **MicroBIGG-E Contigs (8.5K)** tabs and updated **GLASS-AMR Counts (3.9K)**.
6. **Expanded API, allowlist & DQ v2 (`75/75` checks):** `32` API routes, `22` Gold Parquet marts, `25` publishable artifacts, `25` active raw snapshots, **75 fail-closed DQ checks**.

---

## 3. Exact Verification Commands & Results

| Check | Exact Command | Result |
|---|---|---|
| WHO GLASS-AMR 9-CSV ingest | `$env:PYTHONPATH="src"` → `parse_all_glass_amr_portal_csvs(...)` | **exit 0** (`9` CSVs, `3,915` unique rows, `0` dups, `0` diffs > 1 pp) |
| MicroBIGG-E BigQuery extraction | `$env:PYTHONPATH="src"; .\.venv\Scripts\python.exe -u scripts/extract_microbigge_bigquery.py` | **exit 0** (`17.00 GB` billed, `115` / `10,769` / `8,456` rows) |
| ICMR 2025 structured parser | `$env:PYTHONPATH="src"; .\.venv\Scripts\python.exe -m amr_platform.transforms.icmr_parser` | **exit 0** (`16/16` tables, `1,287` rows, max diff `0.095 pp`) |
| Audit-grade DQ scorecard (`v2.0-audit-remediated`) | `.\.venv\Scripts\python.exe scripts/run_multisource_dq.py` | **75/75 PASS** (exit 0, `failed_checks=[]`, `skipped_optional=["ncbi_isolates_browser_50k"]`) |
| Fail-closed Gold publish dry run | `$env:DATA_MODE="real"; .\.venv\Scripts\python.exe scripts/publish_gold.py --gold-dir data/gold --target local --dry-run` | **25 artifacts & 12 contract groups validated; DQ 75/75 verified** (exit 0) |
| `dbt run` (`dbt=1.10.8`, `duckdb=1.11.1`) | `Push-Location dbt; ..\.venv\Scripts\dbt.exe run --profiles-dir ..\data\dbt_profiles; Pop-Location` | **PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=7** (`0.42s`, exit 0) |
| Ruff check & format | `.\.venv\Scripts\ruff.exe check .; .\.venv\Scripts\ruff.exe format --check .` | **All checks passed! (`82` files already formatted)** (exit 0) |
| Full unit & contract suite | `$env:PYTHONPATH="src"; .\.venv\Scripts\pytest.exe tests/unit tests/contract -q` | **119 passed, 1 warning in 10.20s** (exit 0) |
| Code-split frontend build | `Push-Location frontend; npx tsc --noEmit; npm run build; Pop-Location` | **exit 0 in `5.16s`** (entry `14.56 kB`, `MultiSourceView` `17.07 kB`, `vendor-echarts` `1,127.65 kB`) |

---

## 4. Honest Remaining External Dependencies / Blockers

- **Vivli ATLAS (#6):** Requires human institutional registration & DUA approval at `https://amr.vivli.org/`.
- **WHO GLASS-AMR remaining selections:** *Salmonella spp.*, *S. pneumoniae*, GI/Gonorrhoea/UTI, and remaining 2020–2023/antibiotic TS selections tracked in `docs/glass_amr_selection_register.csv` (`P. aeruginosa` confirmed absent from Charts 7/8/9; no bulk archive exists).
- **NCDC NARS-Net PDFs:** Official `ncdc.mohfw.gov.in` reports portal returned HTTP 404 at retrieval time.
- **ECharts chunk size:** Entry chunk is now `14.56 kB`; `vendor-echarts` stays isolated at `1,127.65 kB` (`378.98 kB` gzip) and can later switch to tree-shaken `echarts/core`.
- **Git / Governance:** New Wave 2 commits remain local on `demo` until explicitly authorized for push to `origin/demo`.
