# Phase-0 implementation patch notes

This patch adds a usable local Parquet Bronze-to-Silver path for the NCBI-shaped
sample inputs. It does not claim that the repository is production-ready.

## Included

- NCBI Silver normalization from immutable Bronze Parquet.
- JSON Schema validation using the repository's canonical NCBI contracts.
- Empty optional strings normalized to null; date/year normalization.
- Assembly eligibility retained as an explicit attribute; ineligible isolates
  remain in the denominator input dataset but are marked ineligible.
- Finding-to-isolate and source-release checks.
- Conservative AMR gene classification: `finding_type=gene`,
  `element_type=AMR`, and a non-empty `gene_symbol` are all required.
- Duplicate, invalid, orphan, and mismatched records written to separate
  quarantine Parquet outputs with `_quarantine_reason`.
- No-overwrite output semantics and rollback of files created by a failed
  multi-output write.
- Unit tests for blank normalization, eligibility, invalid-date quarantine,
  orphan findings, and release mismatch.

## Known implementation boundaries

- Bronze and Silver currently use local Parquet files. This is not an Iceberg
  table commit, catalog registration, or object-store transaction.
- The sample CSVs are explicitly synthetic. The resulting Silver outputs must
  not be presented as real AMR surveillance evidence.
- The supplied sample findings do not contain `element_type`; consequently,
  gene rows in those samples are retained but are **not** classified as AMR
  gene findings. This is intentional fail-closed behavior.
- The NCBI and WHO ingestion adapters, Gold transformations, and quality-check
  orchestration remain incomplete. Real source API access, source-specific
  pagination/release capture, Gold denominator calculations, and deployment
  integration require separate implementation and source verification.
- `scripts/run_pipeline.py --mode real` remains blocked rather than silently
  claiming to run real ingestion. Do not change it to production mode until
  source adapters and Gold outputs are implemented and tested.
- The API's current combined mock feature fixture is for UI demonstration only.
  Its `n_isolates` field must not be treated as the authoritative genomic
  eligible-assembly denominator. Clinical and genomic serving paths still need
  separate Gold views before real-data serving is enabled.

## Local invocation

After applying the patch and activating the project's Python 3.11 virtualenv:

```bash
PYTHONPATH=src python - <<'PY'
from amr_platform.transforms.silver import build_silver

result = build_silver(
    "data/bronze/ncbi/synthetic-fixture-1/isolates.parquet",
    "data/bronze/ncbi/synthetic-fixture-1/amr_findings.parquet",
    "data/silver/ncbi/synthetic-fixture-1",
)
print(result)
PY
```

The output directory contains `isolates.parquet`, `amr_findings.parquet`, and
`quarantine/` with the corresponding rejected records. The function refuses
to overwrite existing outputs; use a new release/output directory for reruns.

Run validation:

```bash
python -m ruff check src/amr_platform/transforms/bronze.py src/amr_platform/transforms/silver.py tests/unit/test_bronze.py tests/unit/test_silver.py
python -m pytest tests/unit/test_bronze.py tests/unit/test_silver.py tests/contract -q
```
