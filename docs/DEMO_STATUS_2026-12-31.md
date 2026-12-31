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

## 2. Audit Fixes Completed in This Pass

1. **Corrected CARD/ARO licence in `docs/source_manifest.csv` & extraction note:** Replaced placeholder CC-BY 4.0 wording with the verbatim restriction from `CARD-Download-README.txt` (commercial use prohibited without written McMaster University licence and user fee) + citation (`Alcock et al. 2023, NAR`).
2. **Parsed WHO `GLASS-AMU_2016-24_dataset.xlsx` into Silver & Gold Parquet** (`src/amr_platform/transforms/glass_parser.py`, zero external dependencies via stdlib XML): `635` contextual rows, `57,560` ATC4 rows, `2,396` AWaRe rows.
3. **Parsed WHO GLASS-AMR portal CSVs into Silver & Gold Parquet:** `770` country×year×pathogen×antibiotic count rows (`InterpretableAST` & `Resistant`), **`0` arithmetic mismatches > 1 pp**.
4. **Built real ICMR AMRSN PDF Table Index (`docs/extraction_notes/icmr_amrsn_table_index.md`):** Extracted table headings, page numbers, and `% Susceptible (S)` vs `% Resistant (R)` warnings across 2022, 2024, and 2025 PDFs via `pypdf`.
5. **Executed `dbt debug`, `dbt compile`, and `dbt run` (`dbt=1.10.8`, `duckdb=1.11.1`):** Added `gold_benchmark_earsnet.sql`, `gold_glass_amu_aware.sql`, and `gold_card_aro_summary.sql`. **Result: `PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=7` in `0.34s`** (local DB kept out of `data/gold/` under gitignored `data/dbt_profiles/`).
6. **Added BV-BRC FTPS vs JSON API comparison** in `docs/extraction_notes/bvbrc_amr_20240913.md`.
7. **Built fail-closed multi-source DQ scorecard (`scripts/run_multisource_dq.py`):** **11/11 checks passed** (all 8 EARS-Net pathogens, ISO-3 mapping, Wilson CI bounds, AMR/AMC disjointness, GLASS-AMU/AMR counts, BV-BRC validity, CARD/ARO non-null accessions).
8. **Exposed `/v1/gold/glass-amr-sample` & `/v1/gold/glass-amu-aware`** in FastAPI + added matching tabs in `MultiSourceView.tsx`.
9. **Kept `data/gold/` 100% pure & publishable:** Moved local dbt DuckDB cache file to gitignored `data/dbt_profiles/`; `publish_gold.py --dry-run` validated **22 artifacts & 12 contract groups** (exit 0).
10. **Added regression tests (`tests/unit/test_multisource_integration.py`).**

---

## 3. Exact Verification Commands & Results

| Check | Result |
|---|---|
| Raw SHA-256 manifest audit (14 active files) | **14/14 PASS** |
| `scripts/run_ncbi_demo_pipeline.py` DQ scorecard | **10/10 PASS** (`2,324,918` iso, `83,476` zero-hit, `515,577` AST, `17,270,867` gene hits) |
| `scripts/run_multisource_dq.py` | **11/11 PASS** |
| `dbt debug` / `dbt compile` / `dbt run` | **PASS=7 WARN=0 ERROR=0** (`0.34s`) |
| `ruff check .` | **All checks passed!** (exit 0) |
| `ruff format --check .` | **78 files already formatted** (exit 0) |
| `pytest tests/unit tests/contract -q` | **95 passed, 1 warning in 5.75s** (exit 0) |
| `publish_gold.py --gold-dir data/gold --target local --dry-run` (`DATA_MODE=real`) | **22 artifacts & 12 contract groups validated** (exit 0) |
| `frontend`: `npx tsc --noEmit && npm run build` | **exit 0** (`dist/assets/index-ClAiYA6v.js`, `1,483.52 kB`, `11.62s`) |

---

## 4. Honest Remaining External Dependencies / Blockers

- **Vivli ATLAS (#6):** Requires human institutional registration & DUA approval at `https://amr.vivli.org/`.
- **WHO GLASS-AMR full specimen-level matrix:** Portal requires per-selection interactive downloads (no single bulk AMR archive); current local `gold_glass_amr_sample.parquet` covers `2024 All-Bloodstream` + `2018–2024 All-BLOOD` (`770` count rows) alongside full GHO OData (`7,711` AMR + `3,600` AMC) and full `GLASS-AMU_2016-24_dataset.xlsx` (`60,591` rows).
- **MicroBIGG-E (Later):** Ready to extract with verified column names (`amr_method`, `pct_ref_coverage`, `pct_ref_identity`) once BigQuery scan quota (`11.9 GB`/organism) is approved.
- **ICMR 2023 & NCDC NARS-Net PDFs:** Not downloaded in this pass; 2022/2024/2025 ICMR reports are indexed and kept strictly local.
- **Assistant:** Remains transparently labelled **mock deterministic mode** (no RAG/LLM inference configured).
- **Git / Governance:** Local commits remain on `demo`; push only when explicitly requested.
