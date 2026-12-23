# Six workstreams and review pairs — updated architecture

| Part | Role | Primary deliverables | Reviewer |
|---|---|---|---|
| P1 | Platform, Lakehouse Infra & Integration | Docker Compose profiles, config, uv/Python baseline, CI, R2 publication bridge, FastAPI foundation; Airflow after CP2 | P6 |
| P2 | Clinical & Hospital Batch Pipelines | WHO GLASS-AMR/AMC adapter, ISO-3/drug mappings, provenance manifest; optional ARMD/NCDC benchmark after core | P3 |
| P3 | Genomic & Reference Data Pipelines | NCBI isolates + MicroBIGG-E extracts, CARD/ARO mappings; Kafka replay after CP2 | P2 |
| P4 | Medallion Engineering & Data Quality | PySpark Bronze/Silver/Quarantine, validation rules, dbt-duckdb Gold marts and gene-sharing marts | P5 |
| P5 | Analytics, ML & MLOps | Median/MAD + CUSUM, Isolation Forest, XGBoost residual models, SHAP review outputs, gated forecasts and MLflow | P4 |
| P6 | Web Hub, Serving & Grounded Assistant | React + ECharts UI, FastAPI/DuckDB integration, assistant interface, RAG knowledge base, QA and demo | P1 |

## Review pairs

- **P2 ↔ P3:** country, organism, source-release and antibiotic/gene dimensions; preserve independent analytical grains.
- **P4 ↔ P5:** feature definitions, denominator rules, anomaly/model input contracts and evaluation.
- **P1 ↔ P6:** startup profiles, API/frontend integration, publication and release readiness.

## Delivery sequence

- **Day 0 / S0:** clean environment, pinned dependencies, contracts, diagrams and reproducible mock path.
- **S1:** source profiling and real-data feasibility.
- **CP1:** one end-to-end pilot through Gold.
- **CP2:** core batch platform and analytical dashboard.
- **CP3:** optional stream/orchestration profiles and grounded assistant integration.
- **v1.0:** stabilization, model cards, provenance and team viva.

Forecasting, wastewater, Kafka, Airflow and optional hospital/national benchmarks remain explicitly gated until the team has passed the relevant core-data checkpoint.
