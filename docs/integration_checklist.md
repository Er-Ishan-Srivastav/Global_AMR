# Integration checklist

## Before merging a module

- [ ] Changes are inside the owner's workstream or owner approval is recorded.
- [ ] Input and output paths come from `config/local.yaml` / shared config helpers.
- [ ] Output schema and grain match the published contract.
- [ ] All changed JSON contracts and sample outputs pass the contract suite.
- [ ] Missing values, duplicates, invalid rows and quarantine counts are explicit.
- [ ] Unit tests pass; deterministic mock pipeline smoke test passes.
- [ ] No raw data, credentials, local absolute paths, cache files or generated Parquet committed.
- [ ] Source manifest, data dictionary and runbook updated where needed.
- [ ] Review pair approves PR and downstream consumer acknowledges handoff.
- [ ] No pre-CP2 forecasting, wastewater, Kafka or Airflow implementation is introduced.

## Core end-to-end gate

- [ ] NCBI adapter creates canonical staged files.
- [ ] WHO GLASS adapter creates canonical staged files.
- [ ] Spark writes Bronze, Silver and Gold Parquet outputs.
- [ ] Clinical prevalence and genomic gene frequency remain separate.
- [ ] DQ / reconciliation / coverage report is generated.
- [ ] Baseline and Isolation Forest write outputs, or explicitly report ineligible data.
- [ ] DuckDB query layer reads Gold Parquet.
- [ ] Streamlit loads from a clean clone and shows source, sample-size and coverage notes.
- [ ] Wastewater absence does not block the core run.
- [ ] No outbreak prediction / causal claims are made.
