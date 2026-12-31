# Global AMR — Wave 1 & Wave 2 Verification & Acceptance Status (`demo`)

**Updated:** 2026-12-31 (UTC+05:30)  
**Repository:** `Er-Ishan-Srivastav/Global_AMR`  
**Branch:** `demo` (exclusive target; backup ref `refs/backups/demo-pre-reconcile-3b90b94` intact)

---

## 1. Raw-File Checksum Audit (27 Active + 1 Optional — 100% SHA-256 Verified on Disk)

Every active raw snapshot listed in `docs/source_manifest.csv` passed bitwise SHA-256 verification against local files under `data/raw/` (**27/27 active `PASS`**, `1` optional historical 50K reference explicitly skipped):

| Priority | Source ID | Status | Verified Scope |
|---|---|---|---|
| **#1** | `ncbi_ast_20261230` | **PASS** | `515,577` AST obs (`481,137` matched / `34,440` `unmatched_no_asm_acc`) |
| **#2** | `ncbi_isolates_20261230` | **PASS** | `2,324,918` isolates (128 groups, `83,476` zero-hit, `17,270,867` gene hits) |
| **#3** | `bvbrc_genome_amr_20240913` + `genome_summary` | **PASS** | `1,207,585` AMR rows (`duckdb_strict`, `0` quarantined) + `1,059,046` summary genomes |
| **#4** | `who_gho_amr` + `who_gho_amc` + `who_glass_amu` | **PASS** | GHO AMR `7,711` · GHO AMC `3,600` · GLASS-AMU Excel `60,591` |
| **#4** | `who_glass_amr_*` (**11 portal CSVs**) | **All 6 Bloodstream/SDG Done** | **`4,399`** unique count rows (*Acinetobacter*, *E. coli*, *K. pneumoniae*, *Salmonella spp.*, *S. pneumoniae*, *S. aureus*); `0` diffs > 1 pp; *P. aeruginosa* absent from portal; GI/UTI/Gonorrhoea/SDG-*E. coli* pending |
| **#5** | `ecdc_earsnet_20261231` | **PASS** | `94,867` raw (`2000–2025`, 31 countries, all 8 pathogens) → `23,815` Gold rows |
| **#6** | **Vivli ATLAS** | **Manual DUA** | Request template logged in `docs/extraction_notes/vivli_atlas_request.md` |
| **#7** | `icmr_amrsn_report_{2022,2023,2024,2025}` | **PASS (2025 extracted)** | 4 `%PDF-` files (`65.8 MB`) + **`1,287` structured 2017–2025 S% rows** (`0` diffs > 1 pp); NCDC portal HTTP 404 |
| **Ref** | `card_aro_reference_latest` | **PASS** | `6,463` entries, composite PK `(ARO Accession, Model ID)`, restricted McMaster terms |
| **Contig** | `microbigge_*_20261231` (3 BigQuery extracts) | **PASS** | `115` taxgroups · `10,769` core elements · `8,456` same-contig pairs (`17.00 GB` billed) |

---

## 2. Completed Additions in Final Polish & Deployment Readiness Pass

1. **WHO GLASS-AMR 2024 Bloodstream Complete (11 CSVs, `4,399` rows):** Added `Salmonella spp.` (`267` rows) and `Streptococcus pneumoniae` (`217` rows), completing **100% of all 6 Bloodstream/SDG pathogens** offered on Charts 8/9 (`0` duplicates, `0` arithmetic mismatches > 1 pp). Remaining 6 non-bloodstream/SDG-*E. coli* exports hit a post-restart browser perception glitch and remain honestly marked `pending_portal_extraction` in `docs/glass_amr_selection_register.csv`.
2. **Zone B Zero-Cost Deployment Blueprint Ready:** Added slim serving-only `Dockerfile.api` (zero JDK/PySpark, pre-installed DuckDB `httpfs`), `render.yaml` (free Render web service blueprint), `frontend/public/_redirects` (Cloudflare Pages SPA fallback alongside `frontend/vercel.json`), and `HF_DATASET_PREFIX` support in `src/amr_platform/serving/duckdb.py`. *(No external upload performed — `HF_TOKEN` / `HF_DATASET_REPO` are not set in this environment.)*
3. **Repo Hygiene Completed:** Removed unused `frontend/src/components/TrendChart.tsx`, added `*.csv` / `*.sh` LF rules to `.gitattributes`, normalized `docs/source_manifest.csv` to LF (eliminating CRLF warnings), and added `make demo` / `make demo-mock` targets to `Makefile`.
4. **Prior Verified Foundation Preserved (`d39bed8`):** Tree-shaken `echarts/core` (`vendor-echarts` `565.43 kB`, entry `14.59 kB`, zero warnings), turnkey `start_demo.ps1`/`start_demo.sh`, live browser verification, and `grounded_local_v1` assistant (`blaNDM-1` filter fixed).

---

## 3. Exact Verification Results (`79/79` DQ)

| Check | Result |
|---|---|
| `scripts/run_multisource_dq.py` | **exit 0 — `79/79 PASS`** (`failed_checks=[]`, `skipped_optional=["ncbi_isolates_browser_50k"]`) |
| `scripts/publish_gold.py --target local --dry-run` (`DATA_MODE=real`) | **exit 0 — `25` artifacts & `12` contract groups validated; DQ `79/79` verified** |
| `dbt run --profiles-dir ..\data\dbt_profiles` | **exit 0 — `PASS=7 WARN=0 ERROR=0 SKIP=0 NO-OP=0 TOTAL=7`** (`0.38s`) |
| `ruff check .` & `ruff format --check .` | **exit 0 — All checks passed! (`82` files already formatted)** |
| `pytest tests/unit tests/contract -q` | **exit 0 — `119 passed, 1 warning in 10.28s`** |
| `frontend`: `npx tsc --noEmit && npm run build` | **exit 0 in `6.52s`, zero warnings** (entry `14.60 kB`, `vendor-echarts` `565.43 kB`) |

---

## 4. Remaining External Actions (Requires Human Credentials/Approval)

- **Push live to Hugging Face Datasets + Render/Vercel:** Set `HF_TOKEN` & `HF_DATASET_REPO` locally, confirm public/private dataset visibility, then run `DATA_MODE=real PYTHONPATH=src python scripts/publish_gold.py --gold-dir data/gold --target huggingface --hf-prefix v1`.
- **Remaining 6 WHO GLASS-AMR 2024 CSVs:** `SDG Bloodstream E. coli`, `GI Salmonella/Shigella`, `Gonorrhoea`, and `UTI E. coli/K. pneumoniae` (tracked in `docs/glass_amr_selection_register.csv`).
- **Vivli ATLAS (#6):** Manual institutional DUA at `https://amr.vivli.org/`.
- **NCDC NARS-Net PDFs:** Official `ncdc.mohfw.gov.in` reports portal returned HTTP 404.
