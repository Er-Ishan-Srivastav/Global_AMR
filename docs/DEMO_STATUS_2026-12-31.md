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

## 2. Final Publication Integrity & Audit Remediation (Bundle `b05f891` Follow-Up)

1. **Enforced fail-closed DQ scorecard & provenance gates in `scripts/publish_gold.py`:** Real releases (`DATA_MODE != 'mock'` or `target == 'huggingface'`) now require `multisource_dq_scorecard.json` (`scorecard_version == "2.0-audit-remediated"`, `passed == true`, `checks_passed == checks_total`, empty `failed_checks`, all mandatory checks present), enforce freshness (`max_age_hours=168`, `built_at_utc >= latest Parquet mtime`, and exact SHA-256 binding to every published Gold Parquet mart, `docs/source_manifest.csv`, and Silver ingest reports), require `data_status="source"` + non-empty `data_source` + non-empty `source_release` on every published Parquet artifact, and forbid `--allow-synthetic` from bypassing real-data or Hugging Face gates (synthetic releases are restricted to isolated `gold-synthetic-isolated-*` local `DATA_MODE=mock` runs).
2. **Enforced manifest completeness in `scripts/run_multisource_dq.py` (`49/49` checks):** Added `REQUIRED_MANIFEST_SOURCE_IDS` (14 active sources), explicit `OPTIONAL_MANIFEST_SOURCE_IDS` (`ncbi_isolates_browser_50k` → `status="skipped_optional"`), duplicate `source_id` detection, missing required `source_id` detection, unknown `source_id` failure, blank `sha256` rejection, and blank/non-integer tabular `row_count` rejection. Added deterministic `pipeline_run_id`, `manifest_sha256`, `gold_artifact_sha256`, and `silver_report_sha256` bindings. **Actual run result: `49/49 PASS` (`failed_checks=[]`, `skipped_optional_sources=["ncbi_isolates_browser_50k"]`, `pipeline_run_id=c2bcc8454c022392515e33549c4dccfa7b0cb2ecfa9695f7dfcbf64d05251e0f`).**
3. **Documented BV-BRC fallback physical-line assumption** in `src/amr_platform/transforms/multisource_medallion.py` (`ingest_bvbrc_strict_tsv()`).
4. **Expanded synthetic regression suite (`tests/unit/test_audit_remediation.py`, `19` tests total):** Added 10 new zero-raw-data tests covering missing/failed/stale/hash-mismatched/passing DQ scorecards, missing mandatory/duplicate/unknown-vs-optional/blank-checksum/blank-row-count manifest entries, and `--allow-synthetic` refusal on real/HF targets. Updated `gold_ok` fixture in `tests/unit/test_security_release_integrity.py` to supply a valid bound scorecard.

### Prior Audit Remediation Preserved (`b05f891`, `e55cab8`, `94d5647`)

- Strict BV-BRC FTPS ingest (`ingest_bvbrc_strict_tsv()`, `parse_mode="duckdb_strict"`, `1,207,585` raw == accepted, `0` quarantined).
- Hardened CARD/ARO extraction (`extract_and_validate_card_aro()`, composite PK `(ARO Accession, Model ID)` `6,463/6,463` unique, `6,458` distinct AROs, verbatim McMaster non-commercial licence).
- WHO GLASS-AMR selection register (`docs/glass_amr_selection_register.csv`, partial sample status enforced) and persistent `glass_amr_percentage_arithmetic` check.
- Formal 19-mart vs 7-dbt-model register (`docs/GOLD_MODEL_TO_MART_REGISTER.md`).
- WHO `GLASS-AMU_2016-24_dataset.xlsx` (`60,591` rows), ICMR AMRSN 2022/2024/2025 table index (`141` lines), and FastAPI/React multi-source endpoints.

---

## 3. Exact Verification Commands & Results (Final Publication Remediation)

| Check | Exact Command | Result |
|---|---|---|
| Audit-grade DQ scorecard (`v2.0-audit-remediated`) | `.\.venv\Scripts\python.exe scripts/run_multisource_dq.py` | **49/49 PASS** (exit 0, `failed_checks=[]`, `skipped_optional=["ncbi_isolates_browser_50k"]`) |
| Fail-closed Gold publish dry run | `$env:DATA_MODE="real"; .\.venv\Scripts\python.exe scripts/publish_gold.py --gold-dir data/gold --target local --dry-run` | **22 artifacts & 12 contract groups validated; DQ 49/49 verified** (exit 0) |
| Ruff check | `.\.venv\Scripts\ruff.exe check .` | **All checks passed!** (exit 0) |
| Ruff format check | `.\.venv\Scripts\ruff.exe format --check .` | **79 files already formatted** (exit 0) |
| Audit-remediation regression tests | `$env:PYTHONPATH="src"; .\.venv\Scripts\pytest.exe tests/unit/test_audit_remediation.py -q` | **19 passed in 4.11s** (exit 0) |
| Full unit & contract suite | `$env:PYTHONPATH="src"; .\.venv\Scripts\pytest.exe tests/unit tests/contract -q` | **114 passed, 1 warning in 9.55s** (exit 0) |
| `dbt run` (`dbt=1.10.8`, `duckdb=1.11.1`) | `Push-Location dbt; ..\.venv\Scripts\dbt.exe run --profiles-dir ..\data\dbt_profiles; Pop-Location` | **PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=7** (`0.37s`, exit 0) |

*(Note: `scripts/run_multisource_pipeline.py` and `frontend` TypeScript/Vite build were verified at `b05f891` and not modified in this publication-integrity remediation pass.)*

---

## 4. Honest Remaining External Dependencies / Blockers

- **Vivli ATLAS (#6):** Requires human institutional registration & DUA approval at `https://amr.vivli.org/`.
- **WHO GLASS-AMR full specimen-level matrix:** Portal requires per-selection interactive downloads (no single bulk AMR archive); current local `gold_glass_amr_sample.parquet` covers `2024 All-Bloodstream` + `2018–2024 All-BLOOD` (`770` count rows) alongside full GHO OData (`7,711` AMR + `3,600` AMC) and full `GLASS-AMU_2016-24_dataset.xlsx` (`60,591` rows).
- **MicroBIGG-E (Later):** Ready to extract with verified column names (`amr_method`, `pct_ref_coverage`, `pct_ref_identity`) once BigQuery scan quota (`11.9 GB`/organism) is approved.
- **ICMR 2023 & NCDC NARS-Net PDFs:** Not downloaded in this pass; 2022/2024/2025 ICMR reports are indexed and kept strictly local.
- **Assistant:** Remains transparently labelled **mock deterministic mode** (no RAG/LLM inference configured).
- **Git / Governance:** Local commits remain on `demo`; push only when explicitly requested.
