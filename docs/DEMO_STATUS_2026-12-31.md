# Global AMR — Complete Wave 1 & Wave 2 Verification Status (`demo`)

**Updated:** 2026-12-31 (UTC+05:30)  
**Repository:** `Er-Ishan-Srivastav/Global_AMR`  
**Branch:** `demo` (exclusive target; backup ref `refs/backups/demo-pre-reconcile-3b90b94` intact)

---

## 1. Raw-File Checksum Audit (37 Active + 1 Optional — 100% SHA-256 Verified on Disk)

| Priority | Source ID | Status | Verified Scope |
|---|---|---|---|
| **#1** | `ncbi_ast_20261230` | **PASS** | `515,577` AST obs (`481,137` matched / `34,440` `unmatched_no_asm_acc`) |
| **#2** | `ncbi_isolates_20261230` | **PASS** | `2,324,918` isolates (128 groups, `83,476` zero-hit, `17,270,867` gene hits) |
| **#3** | `bvbrc_genome_amr_20240913` + `genome_summary` | **PASS** | `1,207,585` AMR rows (`duckdb_strict`, `0` quarantined) + `1,059,046` summary genomes |
| **#4** | `who_gho_amr` + `who_gho_amc` + `who_glass_amu` | **PASS** | GHO AMR `7,711` · GHO AMC `3,600` · GLASS-AMU Excel `60,591` |
| **#4** | `who_glass_amr_*` (**17 portal CSVs**) | **12/12 2024 COMPLETE** | **`6,468`** unique count rows (all 12 2024 pathogen × specimen combos + 5 TS); `0` dups, `0` diffs > 1 pp; *P. aeruginosa* absent from portal |
| **#5** | `ecdc_earsnet_20261231` | **PASS** | `94,867` raw (`2000–2025`, 31 countries, all 8 pathogens) → `23,815` Gold rows |
| **#6** | **Vivli ATLAS** | **Manual DUA** | Request template logged in `docs/extraction_notes/vivli_atlas_request.md` |
| **#7** | `icmr_amrsn_report_{2018..2025}` (**8 PDFs**) | **8-Year Archive + 2025 S%** | `1,551` total pages (`2018–2025`, citation-only) + **`1,287` structured 2017–2025 S% rows** (`0` diffs > 1 pp); NCDC HTTP 404 |
| **Ref** | `card_aro_reference_latest` | **PASS** | `6,463` entries, composite PK `(ARO Accession, Model ID)`, restricted McMaster terms |
| **Contig** | `microbigge_*_20261231` (3 BigQuery extracts) | **PASS** | `115` taxgroups · `10,769` core elements · `8,456` same-contig pairs (`17.00 GB` billed) |

---

## 2. Completed in This Milestone

1. **WHO GLASS-AMR 2024 Matrix Complete (`12/12` combinations + `5` TS = `17` CSVs, `6,468` rows):** Added `SDG Bloodstream E. coli` (`96`), `GI Salmonella spp.` (`307`), `GI Shigella spp.` (`118`), `Gonorrhoea N. gonorrhoeae` (`138`), `UTI E. coli` (`739`), and `UTI K. pneumoniae` (`671`). `0` duplicates, `0` arithmetic mismatches > 1 pp.
2. **Complete 8-Year ICMR AMRSN Archive (`2018–2025`, `1,551` pages):** Downloaded & SHA-256 verified `icmr_amrsn_{2018,2019,2020,2021}.pdf` alongside existing `2022–2025` reports (all kept strictly local, citation-only).
3. **Expanded `dbt-duckdb` Gold Parity & `dbt test` Suite (`12` models, `24` data tests):** Added `gold_india_icmr_summary.sql`, `gold_microbigge_element_summary.sql`, `gold_contig_cooccurrence.sql`, `gold_glass_amr_sample.sql`, `gold_bvbrc_amr_summary.sql`, `dbt/models/gold/schema.yml`, and 4 singular SQL invariant tests (`assert_icmr_arithmetic`, `assert_contig_canonical`, `assert_glass_amr_arithmetic`, `assert_bvbrc_denom`).
4. **Zero-Dependency Local BM25 Documentation RAG (`src/amr_platform/assistant/rag.py`):** Indexes versioned repo markdown docs by heading section (`README.md`, `architecture.md`, `data_dictionary.md`, `GOLD_MODEL_TO_MART_REGISTER.md`, `cloud_deployment.md`, `extraction_notes/*.md`) and integrates directly into `agent.py` (`provider_mode="grounded_local_rag_v1"`).
5. **Validated All 4 Docker Compose Profiles:** `core`, `mlops`, `stream`, and `orchestrate` all passed `docker compose --profile ... config --quiet` (exit 0).

---

## 3. Exact Verification Results (`95/95` DQ)

| Check | Result |
|---|---|
| `scripts/run_multisource_dq.py` | **exit 0 — `95/95 PASS`** (`37` active raw snapshots verified, `1` optional skipped) |
| `scripts/publish_gold.py --target local --dry-run` (`DATA_MODE=real`) | **exit 0 — `25` artifacts & `12` contract groups validated; DQ `95/95` verified** |
| `dbt run --profiles-dir ..\data\dbt_profiles` | **exit 0 — `PASS=12 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=12`** (`0.46s`) |
| `dbt test --profiles-dir ..\data\dbt_profiles` | **exit 0 — `PASS=24 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=24`** (`0.56s`) |
| `docker compose` profile validation | **exit 0** (`core=0 mlops=0 stream=0 orchestrate=0`) |
| `ruff check .` & `ruff format --check .` | **exit 0 — All checks passed! (`83` files already formatted)** |
| `pytest tests/unit tests/contract -q` | **exit 0 — `120 passed, 1 warning in 10.57s`** |
| `frontend`: `npx tsc --noEmit && npm run build` | **exit 0 in `6.26s`, zero warnings** (entry `14.61 kB`, `vendor-echarts` `565.43 kB`) |

---

## 4. Remaining External / Optional Items

- **Live Zone B Cloud Deployment:** Requires `HF_TOKEN` & `HF_DATASET_REPO` (`Dockerfile.api`, `render.yaml`, `frontend/public/_redirects`, `frontend/vercel.json` are ready).
- **Vivli ATLAS (#6):** Manual institutional DUA at `https://amr.vivli.org/`.
- **NCDC NARS-Net PDFs:** Official `ncdc.mohfw.gov.in` reports portal returned HTTP 404.
- **GitHub Branch Rulesets:** Admin must enable 1-human-approval enforcement on `main` & `develop`.
- **Optional Future Work:** Historical 2020–2023 WHO GLASS-AMR cross-sections / remaining TS antibiotics, ICMR 2018–2024 structured table extraction, external LLM synthesis (current assistant has local DuckDB + BM25 doc RAG), and promoting `demo` → `develop` → `main` via reviewed PR.
