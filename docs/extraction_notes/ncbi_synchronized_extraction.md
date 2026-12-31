# NCBI complete-organism acquisition (demo branch)

## Scope and data-governance rule

The final Wave 1 NCBI acquisition covers **every taxonomic group available** in
`ncbi-pathogen-detect.pdbrowser.isolates`. Source acquisition must not apply a
taxonomic-group allowlist or exclude organism groups. The previous ten-group,
50,000-isolate Phase 0 cohort is a validation subset, not the complete source
snapshot.

- The isolate snapshot retains all records with a non-null `asm_acc`, including
  isolates with zero or null AMR genotype findings.
- The AST snapshot unnests every non-empty `AST_phenotypes` array across all
  taxonomic groups. It does not impose the isolate assembly filter.
- Preserve `taxgroup_name` and `scientific_name` in both datasets.
- Apply bacterial, clinical, or organism-specific cohort restrictions only in
  downstream Silver/Gold analytical datasets, and record the exclusion rules.
- Record row counts, nulls, duplicates, taxonomic-group counts, query job IDs,
  retrieval timestamps, schemas, file sizes, and SHA-256 hashes.

## Live source schema verified for this extraction

The live nested `AST_phenotypes` schema currently exposes `antibiotic` and
`phenotype`. Do not claim that this source supplies MIC measurements, units,
measurement signs, laboratory methods, or testing standards unless a future
schema inspection confirms those fields.

The isolate query selects fields verified against the live table schema,
including assembly, collection, location, host, genotype, AST summary,
sequencing, and assembly metadata. Re-check the live schema before future
runs because the upstream table can change.

## Prerequisites

1. A Google Cloud project with the BigQuery API enabled.
2. Application Default Credentials:
   ```bash
   gcloud auth application-default login
   gcloud config set project YOUR_GCP_PROJECT_ID
   ```
3. The repository Python 3.11 virtual environment with project requirements and
   optional extraction dependencies installed. The tested compatible extraction
   dependency set is:
   ```text
   google-cloud-bigquery==3.25.0
   google-api-core>=2.11,<2.28
   protobuf>=5,<6
   ```
4. Check BigQuery Sandbox eligibility, quota, and billing before running.
   Public source data does not imply that query processing or result transfer
   is free.

## Cost-controlled dry run

From the repository root in Git Bash:

```bash
export GCP_PROJECT_ID="YOUR_GCP_PROJECT_ID"

python scripts/extract_ncbi_bigquery.py \
  --dataset both \
  --project "$GCP_PROJECT_ID" \
  --dry-run
```

Dry run estimates bytes processed for both queries and does not download rows.
Review the estimates and your billing/quota position before proceeding.

## Complete synchronized extraction

Choose a per-query ceiling that is higher than the dry-run estimate and within
your acceptable billing limit. The extractor refuses actual execution unless
`--maximum-bytes-billed` is supplied.

```bash
python scripts/extract_ncbi_bigquery.py \
  --dataset both \
  --project "$GCP_PROJECT_ID" \
  --maximum-bytes-billed MAX_BYTES_PER_QUERY
```

The same UTC snapshot date is applied to both outputs. Each dataset is
retrieved through paginated BigQuery REST results and appended to one Parquet
writer, so the full result is never materialized in memory. Each file is
published only after its row count matches BigQuery's reported total and the
Parquet metadata. Existing snapshots are immutable and are never overwritten.

If a query completed but local result retrieval failed, recover the existing
job instead of submitting the query again. For the isolate job already
submitted on 2026-12-30, use its recorded job ID:

```bash
python scripts/extract_ncbi_bigquery.py \
  --dataset isolates \
  --project "$GCP_PROJECT_ID" \
  --resume-job-id 1e25f497-4935-4f9d-9a40-ffaee9a4fed6
```

The resume path validates the project and SQL before retrieving the completed
job's result pages. It does not submit a new BigQuery query and does not require
a new maximum-bytes-billed value. After the isolate file and sidecar are
verified, run the AST extraction normally with a suitable bytes-billed ceiling.


Outputs are written to `data/raw/ncbi/`:
- `ncbi_isolates_YYYYMMDD.parquet`
- `ncbi_isolates_YYYYMMDD.metadata.json`
- `ncbi_ast_YYYYMMDD.parquet`
- `ncbi_ast_YYYYMMDD.metadata.json`

Raw files are ignored by Git and must not be committed or publicly redistributed
without checking current upstream terms.


## Relational reconciliation and AST assembly-link classification

After both immutable Parquet snapshots have been downloaded and verified, run
the streaming relational audit. It builds a temporary SQLite index of isolate
assembly accessions, reads the AST Parquet in batches, and writes a separate
classified AST derivative. The original raw AST snapshot is never modified.

From the repository root in Git Bash:

```bash
python scripts/audit_ncbi_relations.py \\
  --isolates data/raw/ncbi/ncbi_isolates_20261230.parquet \\
  --ast data/raw/ncbi/ncbi_ast_20261230.parquet \\
  --snapshot-date 2026-12-30
```

The derivative is
`data/raw/ncbi/ncbi_ast_20261230_assembly_linked.parquet`; the report is
`data/raw/ncbi/ncbi_relational_audit_20261230.json`. Both outputs are
immutable and the command refuses to overwrite them.

Every AST observation receives exactly one `assembly_link_status` value:

- `matched_by_asm_acc`: its non-null assembly accession exists in the isolate
  snapshot.
- `unmatched_no_asm_acc`: the AST source row has no assembly accession.
- `unmatched_assembly_not_in_isolates`: it has an assembly accession that is
  absent from the isolate snapshot.

All AST observations are retained. In particular, an AST row without an
assembly accession is a source-level linkage limitation, not a failed
extraction and not a reason to drop the observation. Do not force-match using
`target_acc` or `biosample_acc`: those identifiers are not guaranteed to be
unique or equivalent across source records. The report records per-status
counts, distinct unmatched target count, AST taxonomic-group distribution,
input/output hashes, and a preservation check.

The classified AST file is a derived audit artifact, not a replacement for the
immutable raw snapshot. Downstream Bronze ingestion should preserve the status
field and keep unmatched observations available for analyses that do not
require an assembly-level join.

## Interpretation

- Isolates are assembly-backed (`asm_acc IS NOT NULL)); this is an explicit
  eligibility condition, not a taxonomic filter.
- AST is observation-grain: one isolate can contribute multiple antibiotic /
  phenotype observations. Its row count is not an isolate count.
- AST rows are not guaranteed to have an assembly accession; retain available
  observations rather than silently dropping them.
- Categorical phenotype values must not be re-labelled as quantitative MIC
  measurements or interpreted beyond the source's documented semantics.
- The ten-group Phase 0 cohort remains a reproducible subset for regression
  tests and comparison, not the complete NCBI acquisition.

## Post-extraction acceptance checks

For both files:

1. Verify Parquet schema, row count, file size, SHA-256, and sidecar.
2. Report all `taxgroup_name` values and their row counts; investigate null or
   unexpected groups without silently dropping them.
3. Profile nulls and duplicates at the appropriate grain.
4. For isolates, assess `asm_acc` uniqueness and quantify zero-hit isolates.
5. For AST, inspect antibiotic and phenotype distributions, missing identifiers,
   and duplicate observations. Do not assume one AST row per isolate.
6. Compare shared accession coverage between isolate and AST datasets without
   requiring every AST row to have an assembly accession.
7. Register raw sources with the repository provenance tool using verified
   upstream licence wording and source URL.
8. Write a dated extraction note with SQL, query job IDs, schema, filters,
   source coverage, and profiling results.

Do not begin Bronze ingestion until the paired snapshots have passed these
checks and their common snapshot date and full taxonomic coverage are recorded.
