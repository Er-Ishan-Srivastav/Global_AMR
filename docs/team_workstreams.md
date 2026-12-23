# Six Workstreams and Review Pairs

| Part | Accountability | Wave 1 deliverables | Later-wave responsibilities | Reviewer |
|---|---|---|---|---|
| P1 | Platform, Lakehouse infrastructure and integration lead | Runtime/config, Compose core, MinIO/Iceberg baseline, CI, publish bridge, FastAPI read-only foundation | Airflow profile, deployment and release operations | P6 |
| P2 | Clinical and hospital data | WHO GLASS-AMR/AMC source profiling, acquisition, mappings and contracts | Optional ARMD Wave 2; NCDC/MAHASAR Wave 3 | P3 |
| P3 | Genomic and reference data | NCBI Isolates, MicroBIGG-E, CARD/ARO, genomic denominator and mapping contracts | Kafka event simulator/replay Wave 3 | P2 |
| P4 | Medallion, data quality and Gold modelling | Spark Bronze/Silver/quarantine, MinIO/Iceberg, Great Expectations, dbt-duckdb Gold marts | Streaming integration with P3 if Wave 3 approved | P5 |
| P5 | Statistics, anomaly review and MLOps | Wilson intervals, documented confidence tiers, Median/MAD, CUSUM, anomaly extensions and evaluation | MLflow registry/run tracking Wave 2 | P4 |
| P6 | Web hub, serving integration and QA | React/ECharts/TanStack views, API integration, provenance/export, clean-clone QA | Pydantic AI grounded assistant Wave 2 and demo | P1 |

## Review pairs
- P2 ↔ P3: source dimensions, country/taxonomy/drug mappings and data grain.
- P4 ↔ P5: numerator/denominator, Gold features, confidence and anomaly contracts.
- P1 ↔ P6: API, deployment, publication, UI and release integration.

## Required owner acknowledgement
Before S0, each member confirms: owned modules, upstream dependency, output contract, downstream consumer, reviewer, acceptance evidence and expected hand-off. The proposal currently identifies Ishan Srivastav as P1/Tech & Team Lead; remaining assignments must be confirmed with the team rather than inferred from placeholders.

## Delivery sequence
Day 0 freeze → S1 source feasibility → CP1 first vertical slice → CP2 Wave 1 data core → CP3 serving integration → Wave 2 assistant/optional ARMD → Wave 3 conditional extensions → v1.0.