# Workstream Integration and Acceptance Checklist

This checklist defines future implementation hand-offs. It is not a Day-0 build task list.

## Before a workstream hand-off
- [ ] Owner and paired reviewer are named.
- [ ] Inputs, outputs, grain, keys, units and nullability match the canonical contract.
- [ ] Source release, licence, retrieval date, checksum and row count are recorded.
- [ ] Original source values and canonical mappings are both retained.
- [ ] Missing, duplicate, invalid, unmapped and zero-denominator cases are handled explicitly.
- [ ] Quarantine includes source reference, rule ID and reason.
- [ ] Tests cover valid and invalid cases; deterministic mock tests are labelled synthetic.
- [ ] No raw data, PHI, secrets, local absolute paths or generated Parquet is committed.
- [ ] Data dictionary, manifest, runbook and Stage Iteration Log are updated.
- [ ] Downstream consumer accepts the hand-off.

## Wave 1 end-to-end acceptance
- [ ] WHO GLASS-AMR and AMC adapters preserve their separate units and grains.
- [ ] NCBI Isolates universe includes eligible assembled isolates with zero AMR findings.
- [ ] MicroBIGG-E findings join to eligible isolates without dropping zero-hit isolates from denominator.
- [ ] CARD/ARO mappings are versioned and retain mapping provenance/confidence.
- [ ] Spark writes Bronze, Silver and quarantine to SeaweedFS/Iceberg.
- [ ] Great Expectations gates and DQ scorecards run with documented thresholds.
- [ ] dbt Gold marts pass tests and retain separate clinical/genomic/hospital grains.
- [ ] Wilson intervals and documented confidence tiers pass formula tests.
- [ ] Historical anomaly methods pass synthetic-shift tests and are labelled review signals.
- [ ] Release publisher fails closed and publishes only approved Gold artifacts to Hugging Face Datasets (`hf://`).
- [ ] DuckDB/FastAPI reads the approved release; no arbitrary SQL or mutation tools.
- [ ] React pages consume API contracts and display source, denominator, release, coverage and uncertainty.

## Wave 2 acceptance
- [ ] Assistant numeric responses are backed by allowlisted Gold query tools.
- [ ] Definitions/methodology retrieval carries source/version citations.
- [ ] Fixed 15–20 question benchmark covers numeric exactness, citations, tool selection and refusals.
- [ ] ARMD has licence/access/de-identification approval and remains a separate hospital grain.

## Wave 3 acceptance
- [ ] Kafka replay is idempotent and does not alter batch source-of-truth semantics.
- [ ] Airflow retries/backfills and resource limits are verified.
- [ ] NCDC/MAHASAR extracted values retain PDF page/table provenance and human validation.

No optional wave may block the protected Wave 1 core.