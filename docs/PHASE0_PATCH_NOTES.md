# Phase-0 implementation notes

This implementation establishes a tested local Parquet Bronze-to-Silver-to-Gold transformation path for synthetic NCBI-shaped inputs and a WHO GLASS-style clinical sample. It is an initial implementation milestone, not a production-ready AMR surveillance platform.

## Implemented

### 1. Bronze ingestion

- CSV-to-Parquet ingestion with source values preserved as strings.
- SHA-256 source-file provenance and UTC ingestion timestamps.
- Source release and data-source metadata stored in Parquet schema metadata.
- Reserved metadata-column checks and malformed CSV rejection.
- Snappy compression and create-if-absent output semantics.
- Refusal to overwrite existing Bronze outputs.

### 2. Silver transformation

- NCBI isolate and AMR finding normalization from immutable Bronze Parquet.
- JSON Schema validation using the repository's canonical NCBI contracts.
- Empty optional strings normalized to null; date/year normalization and consistency checks.
- Assembly eligibility retained as an explicit attribute. Isolates without assembly accessions remain in Silver but are marked ineligible for the genomic denominator.
- Finding-to-isolate, source-release, data-source, and optional assembly-accession consistency checks.
- Conservative AMR gene classification: `finding_type=gene`, `element_type=AMR`, and a non-empty `gene_symbol` are all required.
- Duplicate, invalid, orphan, and mismatched records written to separate quarantine Parquet outputs with `_quarantine_reason`.
- Source hashes and release metadata propagated to Silver outputs.
- No-overwrite output semantics and rollback of files created by a failed multi-output write.

### 3. Gold transformation

- Separate clinical trend, genomic gene-summary, and data-coverage Parquet outputs.
- Clinical resistance proportions calculated from resistant and tested counts.
- Wilson 95% confidence intervals calculated for binomial proportions.
- Genomic detection rates calculated using distinct eligible isolates within country, collection-year, and organism groups.
- Genomic denominators include eligible isolates with zero qualifying AMR gene findings.
- Duplicate gene findings do not inflate the distinct-isolate numerator.
- Ineligible isolates are excluded from genomic denominators but included in source-coverage accounting.
- Coverage metrics include source record counts, eligible record counts, eligibility percentages, and missing geography/year/date percentages.
- Explicit handling of unavailable date completeness and empty-source coverage values.
- Stable output schemas, source-release checks, metadata validation, and refusal to overwrite existing Gold outputs.

### 4. Statistical metrics and contracts

- `wilson_95_ci()` implements the two-sided 95% Wilson score interval.
- `confidence_tier()` provides an internal sample-size and interval-width heuristic. It is not an official CLSI or M39 classification.
- Gold contracts distinguish percentage scales from proportions:
  - Clinical resistance percentages and confidence bounds use a 0–100 scale.
  - Genomic detection rates and confidence bounds use a 0–1 scale.
  - Coverage percentages use a 0–100 scale.
- Forecast and optional wastewater contracts are not mandatory Phase-0 validation requirements.

### 5. Tests and validation

The current implementation was validated locally with:

- Python 3.11.9
- Ruff lint checks
- JSON contract and fixture validation
- Unit tests for Bronze, Silver, Gold, confidence metrics, and coverage calculations
- API smoke and assistant guardrail tests

Latest recorded test result: **45 passed, 1 third-party deprecation warning**.

## Scientific and data-quality boundaries

- Bronze, Silver, and Gold currently use local Parquet files. This is not an Apache Iceberg table commit, catalog registration, or object-store transaction.
- The supplied sample data is synthetic. Outputs derived from it must not be presented as real AMR surveillance evidence.
- The supplied sample findings do not contain `element_type`; consequently, their gene rows are retained but are not classified as qualifying AMR gene findings. This is intentional fail-closed behavior.
- Genomic denominators require eligible assembled isolates. Isolates without assembly accessions are retained in Silver but excluded from the eligible genomic denominator.
- Gene-hit detection is based on distinct eligible isolates, not raw finding-row counts.
- Clinical and genomic measures represent different analytical grains and must not be combined into a single denominator.
- Missing or unavailable values must not be interpreted as measured zero.
- The confidence-tier thresholds are internal analytical heuristics and must not be represented as official CLSI M39 thresholds.
- Gene sharing and contig co-occurrence, where implemented, must remain descriptive and must not be interpreted as evidence of transmission.

## Remaining implementation work

- Implement and verify real WHO GLASS and NCBI ingestion adapters, including source-specific pagination, release capture, provenance, and reproducible ingestion.
- Verify source-field mappings and eligibility rules against the actual upstream data documentation.
- Integrate Great Expectations and/or Soda quality checks into the transformation workflow.
- Migrate local Parquet outputs to the frozen Iceberg/MinIO lakehouse architecture.
- Implement and verify the Gold publication bridge, including validated release artifacts, source manifests, metadata, and quality scorecards.
- Separate clinical and genomic serving paths in the API and ensure each query uses the correct Gold mart.
- Integrate the serving layer with published, validated Gold artifacts.
- Complete deployment, operational monitoring, and end-to-end acceptance testing.

`scripts/run_pipeline.py --mode real` remains blocked rather than silently claiming to perform real ingestion. Do not enable real-source production execution until source adapters, data mappings, quality checks, and release-level validation have been implemented and tested.

The API's current combined mock feature fixture is for UI demonstration only. Its `n_isolates` field must not be treated as the authoritative genomic eligible-assembly denominator. Real-data serving must use the separate, validated clinical and genomic Gold outputs.

## Local invocation

Activate the project's Python 3.11 virtual environment and run the pipeline stages separately.

### Bronze

```python
from amr_platform.transforms.bronze import build_bronze

result = build_bronze(
    "data/sample/ncbi_isolates.csv",
    "data/bronze/ncbi/synthetic-fixture-1/isolates.parquet",
    data_source="SYNTHETIC_FIXTURE",
    source_release="synthetic-fixture-1",
)
print(result)
```

Run the equivalent ingestion for the AMR findings CSV using a separate output path.

### Silver

```python
from amr_platform.transforms.silver import build_silver

result = build_silver(
    "data/bronze/ncbi/synthetic-fixture-1/isolates.parquet",
    "data/bronze/ncbi/synthetic-fixture-1/amr_findings.parquet",
    "data/silver/ncbi/synthetic-fixture-1",
)
print(result)
```

### Gold

```python
from amr_platform.transforms.gold import build_gold

result = build_gold(
    clinical_csv="PATH_TO_CLINICAL_SAMPLE.csv",
    silver_isolates="data/silver/ncbi/synthetic-fixture-1/isolates.parquet",
    silver_findings="data/silver/ncbi/synthetic-fixture-1/amr_findings.parquet",
    output_dir="data/gold/synthetic-fixture-1",
)
print(result)
```

Replace `PATH_TO_CLINICAL_SAMPLE.csv` with the actual clinical sample path. Use a new output directory for every run because the transformations refuse to overwrite existing outputs.

## Validation commands

```bash
python -m ruff check .
python -m pytest -v
git diff --check
```


## Subscription-free execution additions

The follow-on patch adds local CSV adapters for user-downloaded WHO GLASS, NCBI isolate,
and MicroBIGG-E finding exports; a real-mode local pipeline; a Parquet-based quality
scorecard; direct read-only API endpoints for the separate clinical, genomic, and
coverage Gold tables; and local release packaging with SHA-256 manifests. R2 upload is
now explicitly opt-in in the publisher. See `docs/PHASE0_FREE_STACK_COMPLETION.md` for
the operational workflow, cost policy, limitations, and acceptance boundaries.

The adapters intentionally do not scrape undocumented endpoints or claim to validate
the official meaning of every release-specific export column. Header aliases must be
reviewed against the actual downloaded release. The real-mode pipeline is therefore a
local export-ingestion path, not a certified automatic WHO/NCBI harvesting service.
