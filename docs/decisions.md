# Architecture decision log

| Date / gate | Decision | Rationale | Owner |
|---|---|---|---|
| Day 1 | Batch-first Python + PySpark baseline | Source cadence and delivery window; keep Kafka/Airflow optional | P1/P4 |
| Day 1 | DuckDB serves approved Gold Parquet | Embedded analytical serving with low local operations overhead | P1/P6 |
| Day 1 | Parquet + Iceberg on MinIO | Open columnar files plus snapshot/table metadata and S3-compatible local storage | P1/P4 |
| Day 2 | Deterministic source-shaped fixtures for all contracts | Workstreams can develop in parallel before real data acquisition | P1/P4 |
| Day 3 | Freeze canonical source contracts | Prevent schema drift across workstreams | All |
| Day 3 | Clinical, hospital and genomic measures remain separate | Different source populations, grains and denominators; avoids false equivalence | P2/P3/P4 |
| Day 5 | Prove one real pilot vertical slice | Surface ingestion-to-serving defects before broadening scope | All |
| CP2 | Kafka and Airflow remain gated profiles | Add operational complexity only after batch lakehouse acceptance | P1/P3 |
| CP3 | Grounded assistant uses read-only tools and cited evidence | Numeric answers must come from Gold SQL; definitions from versioned documents | P6 |
| v1.0 | Separate local and online deployment | Local GPU/MinIO fallback; cloud serves versioned Gold artifacts | P1/P6 |
