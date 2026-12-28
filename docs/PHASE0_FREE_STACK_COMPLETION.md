# Phase-0 subscription-free execution guide

## Cost and deployment policy

The mandatory development and acceptance path uses local files and open-source software:
Python 3.11, PyArrow/Parquet, DuckDB, FastAPI, and the existing React/Vite frontend.
No paid subscription, hosted LLM, Cloudflare account, paid API key, or cloud object store
is required. MinIO and Iceberg are optional local infrastructure profiles. Cloudflare R2
is an optional publication destination and may incur charges; it is never required by
the local pipeline.

On a 16 GB workstation, start with the Python pipeline and local Parquet. Do not start
MinIO, Iceberg, Airflow, Kafka, MLflow and the API simultaneously. Enable optional
Docker profiles only when a specific test requires them.

## Real-source input workflow

This release accepts **user-downloaded source exports**. It does not scrape undocumented
WHO or NCBI endpoints, and it does not claim that an export is an official release until
the operator records and verifies its release identifier and terms.

1. Download the required WHO GLASS-AMR aggregate export from the official WHO platform.
2. Download isolate metadata from NCBI Pathogen Detection and finding-level data from
   MicroBIGG-E using the official NCBI interfaces.
3. Preserve the original downloads unchanged under `data/raw/`; record download date,
   source URL, release/version, and applicable reuse terms in your project log.
4. Run the local pipeline with the three CSV paths and a source release identifier.

```bash
python scripts/run_pipeline.py --mode real \
  --glass-csv data/raw/who_glass_export.csv \
  --ncbi-isolates-csv data/raw/ncbi_isolates.csv \
  --ncbi-findings-csv data/raw/microbigge_findings.csv \
  --source-release "RECORD_THE_EXACT_RELEASE_OR_EXPORT_DATE"
```

The NCBI adapter recognises a documented set of common header aliases and canonical
column names. It fails on missing required columns and unsupported finding types rather
than silently guessing. If a particular export differs, inspect its header and add a
reviewed alias to `src/amr_platform/ingestion/ncbi.py`. The GLASS adapter likewise maps
a conservative set of common names. Export layouts can change between releases.

The run writes to a unique `data/runs/<run-id>/` directory:
- `normalized/`: canonical CSV intermediates;
- `bronze/`: immutable source-aligned Parquet with SHA-256 and release metadata;
- `silver/`: typed isolate/finding tables and quarantine tables;
- `gold/`: separate clinical, genomic and coverage marts;
- `dq_scorecard.json`: explicit quality gate results;
- `release_metadata.json`: run and source provenance.

A failed run must be treated as failed even if intermediate files exist. Use a new
`--run-id` after correcting the input; never overwrite a previous run.

## Local Gold serving

The API exposes raw, separate-grain Gold endpoints when the configured Gold directory
contains the expected files:

- `GET /v1/gold/clinical`
- `GET /v1/gold/genomic`
- `GET /v1/gold/coverage`

These endpoints do not merge clinical and genomic records. The older `/v1/indicators`
feature endpoint remains a synthetic dashboard fixture path until its dimension mapping
is explicitly configured and reviewed.

Point the API at the selected run's Gold directory (PowerShell example):

```powershell
$env:AMR_GOLD_DIR = "data/runs/<run-id>/gold"
$env:DATA_MODE = "real"
```

Run the API locally:

```bash
uvicorn amr_platform.serving.api:app --app-dir src --host 127.0.0.1 --port 8000
```

## Local release packaging

```bash
python scripts/publish_gold.py \
  --gold-dir data/runs/<run-id>/gold \
  --output-dir data/releases
```

The publisher validates Parquet readability, copies artifacts locally, and creates a
SHA-256 `source_manifest.csv` plus `release_metadata.json`. Dry-run is side-effect-free:

```bash
python scripts/publish_gold.py --gold-dir data/runs/<run-id>/gold --dry-run
```

R2 is opt-in (`--target r2`) and requires user-supplied credentials. Check current
Cloudflare pricing and terms before enabling it. Do not put credentials in Git.

## Scientific and operational acceptance

- Clinical aggregate resistance and genomic gene-hit frequency remain separate.
- Genomic denominator includes all eligible assembled isolates in the group, including
  eligible isolates with no qualifying AMR gene hit.
- AMR gene hit requires `finding_type=gene`, `element_type=AMR`, and a non-empty gene.
- Null means unavailable; zero means measured zero.
- Quarantined, duplicate, orphaned, mismatched or schema-invalid rows are not silently
  promoted into Gold.
- Confidence intervals and internal confidence tiers are descriptive statistics, not
  official CLSI/M39 classifications.
- Gene sharing and contig co-occurrence are descriptive, not transmission evidence.
- No diagnosis, treatment recommendation, prescribing, dosing, or outbreak prediction.

## What this patch does not certify

A successful local run verifies the specific supplied files and local transformation
code. It does not independently certify WHO/NCBI source completeness, official export
semantics, permissions to redistribute, Iceberg catalog commits, a public cloud release,
production security, or a production deployment. Those require source-specific review
and infrastructure acceptance.
