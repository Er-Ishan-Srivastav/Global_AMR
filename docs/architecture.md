# Decoupled Lakehouse & Cloud Serving Architecture

## Deployment boundaries

The platform separates heavy data preparation from lightweight public serving.

### 1. Local workstation lakehouse

Source-specific Python adapters acquire WHO GLASS-AMR/AMC, NCBI Pathogen Detection / MicroBIGG-E and CARD/ARO reference data. Raw files are preserved with source manifests and SHA-256 checksums.

PySpark transforms source snapshots into:
- **Bronze:** immutable, source-faithful snapshots.
- **Silver:** typed canonical tables, controlled ISO-3/taxonomy mappings, validation and quarantine.
- **Gold:** separate clinical, genomic, hospital and coverage marts.

MinIO provides S3-compatible object storage. Apache Iceberg with a REST Catalog provides table metadata and snapshot/version management. Parquet is the columnar storage format. dbt-duckdb is the Gold modeling path for analytical serving marts.

### 2. Analytics and ML

Clinical and genomic indicators remain separate:
- Clinical prevalence denominator: tested isolates (tested_n).
- Genomic frequency denominator: eligible assembled isolates/genomes (for example asm_acc IS NOT NULL).

Median/MAD and CUSUM provide explainable baseline signals. Isolation Forest and regularized XGBoost residual models are additional, separately evaluated anomaly methods. SHAP explanations and MLflow model/run metadata support review. Forecasts remain disabled until the minimum time-series history, coverage and back-testing eligibility gates pass.

### 3. Gold publication bridge

The publication command validates contracts, creates release metadata and publishes approved Gold artifacts, manifest and DQ scorecards to Cloudflare R2 when credentials are configured. The R2 bucket is a serving mirror, not the source of truth for raw ingestion. Publication must be versioned and must not upload raw data or PHI.

### 4. Online serving

FastAPI provides read-only /v1/* endpoints and OpenAPI documentation. DuckDB queries approved Gold artifacts. The public React application is deployed separately to Vercel or Cloudflare Pages and calls the API over HTTPS. CORS is restricted to configured frontend origins.

### 5. Grounded assistant

The assistant boundary receives viewer context and user questions. It must combine:
- structured read-only queries over approved Gold views for numeric answers;
- retrieval over versioned project/source documentation for definitions and methodology;
- evidence validation and explicit citations before answer generation.

The provider defaults to deterministic mock mode. Ollama and cloud model providers are optional adapters and must not be described as live until the integration and guardrail tests pass. RAG/vector-index deployment is a later implementation step, not implied by a working /v1/ask mock endpoint.

## Optional profiles

- stream: Kafka 4.4 KRaft for event replay and later Spark Structured Streaming integration.
- orchestrate: Airflow 3.4 and MLflow for scheduled DAG execution and model lifecycle tracking.

Keep both profiles off during initial local bring-up. Core batch-first development does not require Kafka or Airflow.

## Scientific and safety constraints

1. Never directly merge clinical prevalence, genomic gene-hit frequency or hospital-specific antibiogram rates.
2. Display denominator, source, release and coverage caveats with every metric.
3. Quarantine unknown mappings and invalid denominator records.
4. Treat anomalies as review signals, not outbreak predictions.
5. The assistant is not a diagnostic or antibiotic-prescribing system.
6. The online API and agent are read-only; never expose arbitrary SQL or write tools.
