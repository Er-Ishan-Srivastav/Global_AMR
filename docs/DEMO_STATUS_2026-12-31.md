# Global AMR — Demo Branch Progress & Multi-Source Acquisition Status

**Updated:** 2026-12-31 (UTC+05:30)  
**Repository:** `Er-Ishan-Srivastav/Global_AMR`  
**Branch:** `demo` (exclusive demo target; backup ref `refs/backups/demo-pre-reconcile-3b90b94` preserved)

---

## 1. Wave 1 Data Extraction Playbook — Complete Status

| Priority | Source | Status | Local Raw Artifact (`data/raw/`, gitignored) | Verified Volume | Gold Mart (`data/gold/`) |
|---|---|---|---|---:|---|
| **#1** | **NCBI AST** (BigQuery) | **Active (Real)** | `ncbi/ncbi_ast_20261230.parquet` | `515,577` obs (60 groups, 146 drugs) | `gold_ncbi_ast_summary` (`14,482`), `gold_ncbi_ast_annual` (`8,063`), `gold_trend_reliability` (`1,140`) |
| **#2** | **NCBI Isolates** (BigQuery) | **Active (Real)** | `ncbi/ncbi_isolates_20261230.parquet` | `2,324,918` isolates (128 groups, `83,476` zero-hit, `17,270,867` gene hits) | `gold_organism_summary` (`128`), `genomic_gene_summary` (`30,345`), `gold_genomic_ncbi` (`44,369`), `gold_gene_sharing` (`1,377`), `gold_geo_summary` (`133`), `gold_coverage_matrix` (`188`), `data_coverage` (`2`) |
| **#3** | **BV-BRC FTPS** (`RELEASE_NOTES`) | **Active (Real)** | `bvbrc/PATRIC_genomes_AMR.txt` (`142 MB`) + `bvbrc/genome_summary.tsv` (`157 MB`) | `1,207,585` AMR rows (`122,157` genomes, `759,916` MIC/disk); `1,059,046` summary genomes (`99.98%` overlap) | `gold_bvbrc_amr_summary` (`1,675`) |
| **#4** | **WHO GLASS-AMR & GLASS-AMU / GHO** | **Active (Real)** | `glass/who_gho_amr_20261231.csv`, `glass/who_gho_amc_20261231.csv`, `glass/GLASS-AMU_2016-24_dataset.xlsx` (6 sheets), 2 portal bloodstream CSVs (`810` rows) | `7,711` GHO AMR + `3,600` GHO AMC rows + `3.58 MB` AMU Excel | `gold_who_gho_amr` (`7,711`), `gold_who_gho_amc` (`3,600`) |
| **#5** | **ECDC EARS-Net** (Surveillance Atlas) | **Active (Real)** | `earsnet/ecdc_earsnet_20261231.csv` (`13.86 MB`) | `94,867` raw rows (2000–2025, 31 countries, **all 8 pathogens**) | `gold_benchmark_earsnet` (`23,815`) |
| **#6** | **Vivli ATLAS** (Pfizer MIC) | **DUA Required (Manual)** | Pending institutional approval (`docs/extraction_notes/vivli_atlas_request.md`) | — | — |
| **#7** | **ICMR AMRSN Annual Reports** | **Local PDFs Verified** | `india_reports/icmr_amrsn_{2022,2024,2025}.pdf` (`52.8 MB` total, `%PDF-` verified) | 3 annual reports (citation-only, non-redistributable) | — |
| **+** | **CARD / ARO Reference Ontology** | **Active (Reference)** | `card/card_data_latest.tar.bz2` (`4.37 MB`) | `6,463` curated ARO entries (**never a surveillance denominator**) | `gold_card_aro_summary` (`559`) |
| **Later** | **MicroBIGG-E** (BigQuery) | **Schema Verified & Dry-Run Validated** | Not downloaded (`11.9 GB`/organism dry-run; awaiting quota/cost approval) | — | — |

---

## 2. Key Schema & Acquisition Catches Found Against Playbook

1. **BV-BRC FTPS filename:** Actual upstream file is **`PATRIC_genomes_AMR.txt`** (plural `genomes`), not `PATRIC_genome_AMR.txt`.
2. **MicroBIGG-E live BigQuery schema:** Uses `amr_method`, `pct_ref_coverage`, and `pct_ref_identity` (not `method`, `pct_coverage_of_reference`, or `pct_identity_to_reference`).
3. **NCBI AST live BigQuery schema:** `AST_phenotypes` exposes `antibiotic` and `phenotype` only (no quantitative MIC fields — quantitative MIC/disk values come from BV-BRC `PATRIC_genomes_AMR.txt`!).
4. **WHO GLASS-AMR bulk portal:** Unlike `GLASS-AMU_2016-24_dataset.xlsx` (single bulk Excel download), the GLASS-AMR Shiny portal (`#!/amr`) filters downloads per UI selection (year/infection type/pathogen); WHO GHO OData API fills automated country-level SDG 3.d.2, WHO-GASP, and GLASS-AMC coverage with zero login.
5. **CARD/ARO commercial terms:** `CARD-Download-README.txt` restricts certain commercial uses; flagged in `docs/extraction_notes/card_aro_20261231.md`.
6. **Zero-row NCBI derivative:** `data/raw/ncbi/ncbi_ast_20261231_assembly_linked.parquet` (`1,174` bytes) has 0 rows; left untouched per raw-data preservation policy.

---

## 3. Extraction Notes Written (`docs/extraction_notes/`)

- `ncbi_ast_20261230.md`
- `ncbi_isolates_20261230.md`
- `bvbrc_amr_20240913.md`
- `who_gho_20261231.md`
- `ecdc_earsnet_20261231.md`
- `india_icmr_ncdc_20261231.md`
- `card_aro_20261231.md`
- `microbigge_dryrun_20261231.md`
- `vivli_atlas_request.md`

---

## 4. Verification Evidence

- **Ruff (`check` + `format --check`):** 0 errors, all Python files formatted.
- **`pytest tests/unit tests/contract -q`:** **93 passed, 1 warning**.
- **Multi-source pipeline (`scripts/run_multisource_pipeline.py`):** **5 new Gold marts built cleanly** (`23,815` EARS-Net + `7,711` WHO GHO AMR + `3,600` WHO GHO AMC + `1,675` BV-BRC summary + `559` CARD/ARO summary).
- **NCBI medallion pipeline (`scripts/run_ncbi_demo_pipeline.py`):** **10/10 DQ gates passed, 10 Gold marts built**.
- **Fail-closed publisher dry-run (`DATA_MODE=real`):** all allowlisted Gold artifacts & 12 contract groups validated.
- **FastAPI live smoke check:** `/v1/gold/{earsnet,who-amr,who-amc,bvbrc,card-aro}` all returned HTTP 200 with `data_status: "source"`.
- **Frontend (`tsc --noEmit && npm run build`):** exit 0 (`dist/assets/index-E00w-jYg.js`, `1,480.16 kB`), with new **Multi-Source Benchmarks** workspace tab.

---

## 5. Run Locally

```powershell
# Re-run NCBI + multi-source medallion pipelines if raw files change
.\.venv\Scripts\python.exe scripts/run_ncbi_demo_pipeline.py --memory-limit 2GB --threads 4 --allow-overwrite
.\.venv\Scripts\python.exe scripts/run_multisource_pipeline.py

# Start FastAPI (port 8000)
$env:PYTHONPATH = "src"
.\.venv\Scripts\uvicorn.exe amr_platform.serving.api:app --host 127.0.0.1 --port 8000

# Start React 19 dashboard (separate terminal, port 5173)
cd frontend; npm run dev
```

## 6. Remaining Manual / Quota-Gated Items

- **Vivli ATLAS (#6):** Submit institutional DUA request at `https://amr.vivli.org/`.
- **WHO GLASS-AMR full specimen-level CSVs:** Only 2 portal chart samples (`810` rows) downloaded alongside complete GHO OData (`7,711` AMR + `3,600` AMC) & full `GLASS-AMU_2016-24_dataset.xlsx`; full pathogen×year matrix requires per-selection portal downloads.
- **ICMR AMRSN 2023 & NCDC NARS-Net PDFs:** Verify exact PDF URLs on `iamrsn.icmr.org.in` / `ncdc.mohfw.gov.in`; extract structured tables carefully noting **% Susceptible vs % Resistant**.
- **MicroBIGG-E (Later):** Confirm BigQuery quota/billing before executing `11.9 GB`/organism extracts (`amr_method`, `pct_ref_coverage`, `pct_ref_identity`).
- **WHO `GLASS-AMU_2016-24_dataset.xlsx` parser:** Raw Excel saved & registered; tabular sheet ingestion into Gold requires adding `openpyxl` (or standard XML parser) as a follow-up.
