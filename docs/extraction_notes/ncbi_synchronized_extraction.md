# NCBI synchronized extraction (demo branch)

This workflow creates a fresh, same-day pair of NCBI Pathogen Detection snapshots:
- isolate metadata from `pdbrowser.isolates`, retaining every record with a non-null assembly accession;
- AST observations by unnesting `AST_phenotypes` from the same isolate source and the same ten taxonomic groups.

## Prerequisites

1. A Google account and a Google Cloud project with BigQuery API enabled.
2. BigQuery Sandbox / applicable free query allowance. Google may still impose quotas or require billing for some project configurations; check your console before running.
3. Application Default Credentials configured locally:
   ```bash
   gcloud auth application-default login
   gcloud config set project YOUR_GCP_PROJECT_ID
   ```
4. Install the optional extraction dependency in your project environment:
   ```bash
   python -m pip install "google-cloud-bigquery>=3.25,<4"
   ```
   PyArrow is already pinned in the project requirements.

## Run both datasets

From the repository root on branch `demo`:

```bash
export GCP_PROJECT_ID="YOUR_GCP_PROJECT_ID"
python scripts/extract_ncbi_bigquery.py --dataset both --project "$GCP_PROJECT_ID"
```

On Windows PowerShell:

```powershell
$env:GCP_PROJECT_ID = "YOUR_GCP_PROJECT_ID"
python scripts/extract_ncbi_bigquery.py --dataset both --project $env:GCP_PROJECT_ID
```

The output is written under `data/raw/ncbi/` using the UTC snapshot date. Each Parquet file receives a JSON sidecar containing the query job ID, row/column counts, query scope, file size and SHA-256. Existing snapshots are never overwritten; choose a new `--snapshot-date` for a new extraction.

You can run one dataset at a time with `--dataset isolates` or `--dataset ast`.

## Important interpretation and limitations

- The isolate extract is assembly-backed: `asm_acc IS NOT NULL`. It deliberately does not filter out records with zero or null AMR genotype findings.
- The AST extract is observation-grain: one isolate can contribute multiple antibiotic/measurement rows. Its row count is not an isolate count.
- Both queries use the same ten taxonomic groups from the Wave 1 extraction playbook.
- BigQuery result transfer uses the BigQuery REST API (no BigQuery Storage API dependency). Very large results may take time and are subject to service quotas.
- The script does not automatically register a licence assertion. Confirm the exact current upstream terms, then register each raw file using the repository provenance tool.
- Do not publish or commit raw files. They are ignored by `.gitignore`.

## After extraction

For each file:
1. Inspect the generated metadata sidecar and Parquet schema.
2. Run row, key, null, duplicate and taxonomic-group profiling.
3. Verify isolate assembly accessions are unique (or document expected duplicates).
4. Verify AST rows retain measurement sign, measurement, units, testing method and standard; do not infer missing MIC values.
5. Register the raw file with `scripts/register_raw_source.py` using the exact upstream licence wording and source URL.
6. Write a detailed extraction note including SQL, query job ID, filters, schema and profiling outcomes.

Do not proceed to Bronze ingestion until both snapshots have been reviewed and the shared snapshot date and source coverage are recorded.
