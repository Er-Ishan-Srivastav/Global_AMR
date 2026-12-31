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

## 2. Audit Remediation Completed (Bundle `94d5647` Follow-Up)

1. **Upgraded multi-source DQ scorecard to `v2.0-audit-remediated` (`scripts/run_multisource_dq.py`):** Expanded from 11 checks to **45 fail-closed checks**, each recording `name`, `passed`, `expected`, `observed`, `detail`, `source_id`, and `executed_at_utc`. Added manifest SHA-256 & row-count checks, raw→Bronze→Silver→Gold conservation/aggregate checks, duplicate key checks, ISO-3 mapping checks, WHO AMR/AMC domain disjointness, persistent `glass_amr_percentage_arithmetic` validation, BV-BRC null-phenotype preservation, CARD/ARO composite PK verification, and Gold Parquet provenance metadata consistency. **Result: `45/45 PASS` (`DQ_EXIT=0`).**
2. **Removed silent `ignore_errors=true` in BV-BRC FTPS ingestion (`src/amr_platform/transforms/multisource_medallion.py`):** Added `ingest_bvbrc_strict_tsv()` which attempts strict DuckDB TSV parsing (`ignore_errors=false, strict_mode=true`) first and falls back to streaming Python line-by-line quarantine (`_quarantine_reason`, `rejected_amr_rows.parquet`). Enforces `raw_rows == accepted_rows + quarantined_rows` and writes `data/silver/bvbrc_20240913/quarantine/bvbrc_ingest_report.json`. **Actual run result:** `parse_mode="duckdb_strict"`, `strict_mode_succeeded=true`, `raw_rows=1,207,585`, `accepted_rows=1,207,585`, `quarantined_rows=0`, `row_conservation_verified=true`.
3. **Hardened CARD/ARO archive extraction & corrected primary key (`src/amr_platform/transforms/multisource_medallion.py`):** Added `extract_and_validate_card_aro()` rejecting path traversal/symlinks/hardlinks, enforcing a 100 MB member cap, validating expected headers and `aro_index.tsv` SHA-256 (`f13a7c09ddcd8e759db98f6d9e835cbbae23b691fc7963934797b1f82d65bc39`), preserving the verbatim McMaster non-commercial licence restriction, and writing `data/silver/card_aro/card_aro_extraction_report.json`. Inspection of the real archive showed `6,463` rows with `6,458` distinct `ARO Accession` values (`5` ARO accessions legitimately map to two distinct detection `Model ID`s); enforced composite PK **`(ARO Accession, Model ID)`** (`6,463/6,463` unique, `0` nulls).
4. **Added WHO GLASS-AMR selection-level acquisition register (`docs/glass_amr_selection_register.csv`):** Explicitly tracks the two downloaded partial exports as `downloaded_partial_sample` and unextracted organism/specimen selections as `pending_portal_extraction` (never marked `complete`). Percentage arithmetic is now enforced persistently in `run_multisource_dq.py`.
5. **Reconciled all 19 Gold Parquet marts against the 7 `dbt` SQL models (`docs/GOLD_MODEL_TO_MART_REGISTER.md`):** Formal register documenting producing pipeline, matching `dbt` model (if any — no redundant models added), authoritative transform, grain, and reconciliation method (`7` dbt-covered, `12` intentionally Python-authoritative).
6. **Added 9 synthetic audit-remediation regression tests (`tests/unit/test_audit_remediation.py`):** Zero raw-data dependency; covers clean/malformed/missing BV-BRC TSV & quarantine conservation, GLASS-AMR arithmetic mismatch, manifest SHA-256 & row-count mismatches, CARD/ARO path traversal/missing member/bad header/duplicate composite PK/valid archives, partial GLASS selection register status, and fail-closed `publish_gold.py`.

### Prior Wave 1 Fixes Preserved (`e55cab8`, `94d5647`)

- Corrected CARD/ARO licence verbatim from `CARD-Download-README.txt` + citation (`Alcock et al. 2023, NAR`).
- Parsed WHO `GLASS-AMU_2016-24_dataset.xlsx` (`60,591` rows) & GLASS-AMR portal CSVs (`770` partial sample rows) in `src/amr_platform/transforms/glass_parser.py`.
- Indexed ICMR AMRSN 2022/2024/2025 PDFs (`docs/extraction_notes/icmr_amrsn_table_index.md`, 141 lines).
- Added BV-BRC FTPS vs JSON API comparison (`docs/extraction_notes/bvbrc_amr_20240913.md`).
- Executed 7 `dbt` models against DuckDB (`data/dbt_profiles/amr_dbt_demo.duckdb`, keeping `data/gold/` clean) and exposed `/v1/gold/glass-amr-sample` & `/v1/gold/glass-amu-aware` in FastAPI + `MultiSourceView.tsx`.

---

## 3. Exact Verification Commands & Results (Remediation Run)

| Check | Exact Command | Result |
|---|---|---|
| Hardened multi-source pipeline | `.\.venv\Scripts\python.exe scripts/run_multisource_pipeline.py` | **exit 0** (`bvbrc: duckdb_strict, quarantined=0`; `card_aro: 6,463 rows, 6,463 unique (ARO, Model ID)`) |
| Audit-grade DQ scorecard (`v2.0-audit-remediated`) | `.\.venv\Scripts\python.exe scripts/run_multisource_dq.py` | **45/45 PASS** (exit 0, `failed_checks=[]`) |
| Ruff check | `.\.venv\Scripts\ruff.exe check .` | **All checks passed!** (exit 0) |
| Ruff format check | `.\.venv\Scripts\ruff.exe format --check .` | **79 files already formatted** (exit 0) |
| Unit & contract tests | `$env:PYTHONPATH="src"; .\.venv\Scripts\pytest.exe tests/unit tests/contract -q` | **104 passed, 1 warning in 6.67s** (exit 0; includes 9 new tests) |
| `dbt run` (`dbt=1.10.8`, `duckdb=1.11.1`) | `Push-Location dbt; ..\.venv\Scripts\dbt.exe run --profiles-dir ..\data\dbt_profiles; Pop-Location` | **PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=7** (`0.44s`, exit 0) |
| Fail-closed Gold publish dry run | `$env:DATA_MODE="real"; .\.venv\Scripts\python.exe scripts/publish_gold.py --gold-dir data/gold --target local --dry-run` | **22 artifacts & 12 contract groups validated** (exit 0) |
| Frontend TypeScript + Vite build | `Push-Location frontend; npx tsc --noEmit; npm run build; Pop-Location` | **exit 0** (`dist/assets/index-ClAiYA6v.js`, `1,483.52 kB`, `11.94s`) |

*(Note: NCBI `scripts/run_ncbi_demo_pipeline.py` 10/10 DQ scorecard was verified prior to this remediation pass and unchanged; its raw manifest SHA-256 and row-count checks were re-verified inside `run_multisource_dq.py` 45/45.)*

---

## 4. Honest Remaining External Dependencies / Blockers

- **Vivli ATLAS (#6):** Requires human institutional registration & DUA approval at `https://amr.vivli.org/`.
- **WHO GLASS-AMR full specimen-level matrix:** Portal requires per-selection interactive downloads (no single bulk AMR archive); current local `gold_glass_amr_sample.parquet` covers `2024 All-Bloodstream` + `2018–2024 All-BLOOD` (`770` count rows) alongside full GHO OData (`7,711` AMR + `3,600` AMC) and full `GLASS-AMU_2016-24_dataset.xlsx` (`60,591` rows).
- **MicroBIGG-E (Later):** Ready to extract with verified column names (`amr_method`, `pct_ref_coverage`, `pct_ref_identity`) once BigQuery scan quota (`11.9 GB`/organism) is approved.
- **ICMR 2023 & NCDC NARS-Net PDFs:** Not downloaded in this pass; 2022/2024/2025 ICMR reports are indexed and kept strictly local.
- **Assistant:** Remains transparently labelled **mock deterministic mode** (no RAG/LLM inference configured).
- **Git / Governance:** Local commits remain on `demo`; push only when explicitly requested.
