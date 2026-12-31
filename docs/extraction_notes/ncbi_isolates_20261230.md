# Extraction Note: `ncbi_isolates_20261230`

- **Source:** Google BigQuery public table `ncbi-pathogen-detect.pdbrowser.isolates` (`WHERE asm_acc IS NOT NULL`)
- **Snapshot Date:** `2026-12-30`
- **Local Raw Artifact (gitignored):** `data/raw/ncbi/ncbi_isolates_20261230.parquet`
- **Metadata Sidecar (gitignored):** `data/raw/ncbi/ncbi_isolates_20261230.metadata.json`
- **BigQuery Job ID:** `1e25f497-4935-4f9d-9a40-ffaee9a4fed6`
- **File Size:** `290,793,884` bytes
- **SHA-256:** `30b22b391d343c245ecac4f7540d277241b0e4a76d3aa6465dd59a350b3ba891`
- **Licence:** US Federal Public Domain (NCBI Pathogen Detection); verify upstream terms before redistribution.
- **Taxonomic Scope:** All `128` taxonomic groups returned by the source table (no organism allowlist).
- **Row Count / Grain:** `2,324,918` assembly-backed isolate rows (`45` columns, `884` row groups).

## Profiling & Zero-Hit Denominator Verification

- **Primary key integrity:** `2,324,918` distinct non-null `target_acc` (0 duplicates, 0 nulls); `2,324,918` distinct non-null `asm_acc` (0 duplicates, 0 nulls); `2,323,244` distinct `biosample_acc`.
- **Zero-hit eligible isolates retained:** **`83,476`** (`number_amr_genes = 0`, matching `empty_or_null_amr_genotypes = 83,476`).
- **Positive AMR-gene isolates:** `2,241,442` (`17,270,867` exploded `AMR_genotypes` annotations in Silver).
- **Null/missing metadata:** `222,736` missing `collection_date` (`9.58%`); `119,573` missing `geo_loc_name` (`5.14%`).
- **ISO-3 mapping (`config/country_iso_mapping.csv` v2):** `2,155,748` isolates mapped (`92.72%`).

## Note on Column Count & Historical Audit File

- Both `ncbi_isolates_20261230.parquet` and its sidecar contain **45 columns** (the older `ncbi_relational_audit_20261230.json` reported 50 columns from a prior inspection).
- `data/raw/ncbi/ncbi_ast_20261231_assembly_linked.parquet` (`1,174` bytes) has 0 rows / 0 row groups and was left untouched per raw-data preservation policy.

## Analytical Guardrails

- All `asm_acc IS NOT NULL` isolates (including all `83,476` zero-hit isolates) remain in genomic denominators.
- Genomic gene detection frequency is not equivalent to measured clinical resistance phenotype.
