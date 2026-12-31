# Global AMR — Complete Wave 1 & Wave 2 Verification Status (`demo`)

**Updated:** 2026-12-31 (UTC+05:30)  
**Repository:** `Er-Ishan-Srivastav/Global_AMR`  
**Branch:** `demo` (exclusive target; backup ref `refs/backups/demo-pre-reconcile-3b90b94` intact)

---

## 1. Raw-File Checksum Audit (61 Active + 1 Optional — 100% SHA-256 Verified on Disk)

| Priority | Source ID | Status | Verified Scope |
|---|---|---|---|
| **#1** | `ncbi_ast_20261230` | **PASS** | `515,577` AST obs (`481,137` matched / `34,440` `unmatched_no_asm_acc`) |
| **#2** | `ncbi_isolates_20261230` | **PASS** | `2,324,918` isolates (128 groups, `83,476` zero-hit, `17,270,867` gene hits) |
| **#3** | `bvbrc_genome_amr_20240913` + `genome_summary` | **PASS** | `1,207,585` AMR rows (`duckdb_strict`, `0` quarantined) + `1,059,046` summary genomes |
| **#4** | `who_gho_amr` + `who_gho_amc` + `who_glass_amu` | **PASS** | GHO AMR `7,711` · GHO AMC `3,600` · GLASS-AMU Excel `60,591` |
| **#4** | `who_glass_amr_*` (**41 portal CSVs**) | **5-YR 2020–2024 COMPLETE** | **`16,154`** unique count rows (12/12 2024 matrix + full 5-yr 2020–2024 Bloodstream/SDG + 5 TS 2018–2024); `0` dups, `0` diffs > 1 pp; *P. aeruginosa* absent from portal |
| **#5** | `ecdc_earsnet_20261231` | **PASS** | `94,867` raw (`2000–2025`, 31 countries, all 8 pathogens) → `23,815` Gold rows |
| **#6** | **Vivli ATLAS** | **Manual DUA** | Request template logged in `docs/extraction_notes/vivli_atlas_request.md` |
| **#7** | `icmr_amrsn_report_{2018..2025}` (**8 PDFs**) | **8-Yr Archive + 45/45 Hist Tables** | `1,551` pages (citation-only) + `1,287` (2025) + **`2,786` historical** (`2024: 1,224`, `2023: 609`, `2022: 870`, `2021: 83`; 2 flagged `9017/113156` typos); NCDC HTTP 404 |
| **Ref** | `card_aro_reference_latest` | **PASS** | `6,463` entries, composite PK `(ARO Accession, Model ID)`, restricted McMaster terms |
| **Contig** | `microbigge_*_20261231` (3 BigQuery extracts) | **PASS** | `115` taxgroups · `10,769` core elements · `8,456` same-contig pairs (`17.00 GB` billed) |

---

## 2. Completed in This Milestone

1. **WHO GLASS-AMR Full 5-Year Bloodstream/SDG Panel (`2020–2024`, `41` CSVs, `16,154` rows):** Added all 12 `2020–2021` Bloodstream/SDG CSVs (`Acinetobacter`, `E. coli`, `K. pneumoniae`, `Salmonella spp.`, `S. pneumoniae` Bloodstream + `S. aureus` SDG MRSA). By year: `2018: 151`, `2019: 220`, `2020: 2,479`, `2021: 2,572`, `2022: 2,721`, `2023: 2,924`, `2024: 5,087`. `0` duplicates, `0` arithmetic mismatches > 1 pp.
2. **ICMR 2022 Layout Parser Fix & Full `45/45` Historical Table Extraction (`2,786` rows):** Extended `parse_trend_table_text()` to handle space-delimited `Year 2017` headers, bare `*s/t` suppressed cells, optional `(pct%)`, lowercase `n=`, and multi-table page anchors. Added 10 verified ICMR 2022 specs (`5.3`, `5.6`, `5.9`, `5.12`, `6.4`, `6.8`, `6.9`, `6.11`, `6.15`, `6.17`). Historical total rose `1,640 → 2,786` (`2024: 1,224`, `2023: 609`, `2022: 870`, `2021: 83`), `0` suspicious labels. Both `arithmetic_diff_pp > 1` rows trace to the exact same verbatim upstream ICMR typo (`9017 / 113156 = 68.5%` in 2022 `Table 5.3` p.129 and 2023 `Table 4.6` p.118, corrected to `13156` in 2025) and remain flagged via `upstream_pdf_arithmetic_flag=True`.
3. **Optional Grounded LLM Synthesis Adapter (`src/amr_platform/assistant/llm.py`):** Preserved & verified (strictly opt-in via `LLM_PROVIDER=ollama` or `openai_compat`, stdlib `urllib`, zero new dependencies).
4. **Expanded `dbt-duckdb` Gold Parity (`12` models, `24` data tests) & Local BM25 RAG:** Preserved and re-verified against all 23 Gold Parquet marts.
5. **Validated All 4 Docker Compose Profiles:** `core`, `mlops`, `stream`, and `orchestrate` all passed `docker compose --profile ... config --quiet` (exit 0).

---

## 3. Exact Verification Results (`144/144` DQ)

| Check | Result |
|---|---|
| `scripts/run_multisource_dq.py` | **exit 0 — `144/144 PASS`** (`61` active raw snapshots verified, `1` optional skipped) |
| `scripts/publish_gold.py --target local --dry-run` (`DATA_MODE=real`) | **exit 0 — `26` artifacts & `12` contract groups validated; DQ `144/144` verified** |
| `dbt run --profiles-dir ..\data\dbt_profiles` | **exit 0 — `PASS=12 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=12`** (`0.55s`) |
| `dbt test --profiles-dir ..\data\dbt_profiles` | **exit 0 — `PASS=24 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=24`** (`0.74s`) |
| `docker compose` profile validation | **exit 0** (`core=0 mlops=0 stream=0 orchestrate=0`) |
| `ruff check .` & `ruff format --check .` | **exit 0 — All checks passed! (`84` files already formatted)** |
| `pytest tests/unit tests/contract -q` | **exit 0 — `121 passed, 1 warning in 13.87s`** (clean default env) |
| `frontend`: `npx tsc --noEmit && npm run build` | **exit 0 in `7.38s`, zero warnings** (entry `14.61 kB`, `vendor-echarts` `565.43 kB`) |

---

## 4. Remaining External / Optional Items

- **Live Zone B Cloud Deployment:** Requires `HF_TOKEN` & `HF_DATASET_REPO` (`Dockerfile.api`, `render.yaml`, `frontend/public/_redirects`, `frontend/vercel.json` are ready).
- **Vivli ATLAS (#6):** Manual institutional DUA at `https://amr.vivli.org/`.
- **NCDC NARS-Net PDFs:** Official `ncdc.mohfw.gov.in` reports portal returned HTTP 404.
- **GitHub Branch Rulesets:** Admin must enable 1-human-approval enforcement on `main` & `develop`.
- **Optional Future Work:** Pre-2020 WHO GLASS-AMR cross-sections / non-Bloodstream 2020–2023 / remaining TS drugs, ICMR 2018–2020 PDF table extraction, and promoting `demo` → `develop` → `main` via reviewed PR.
