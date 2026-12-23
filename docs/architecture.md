# Decoupled Lakehouse & Cloud Serving Architecture

## Deployment boundaries

The platform separates heavy data preparation from lightweight public serving.

### 1. Local workstation Lakehouse

Wave 1 sources are WHO GLASS-AMR/AMC, NCBI Pathogen Detection (Isolates + MicroBIGG-E), and CARD/ARO as a reference vocabulary. Raw source snapshots must be immutable and provenance-stamped.

PySpark 3.5 transforms source snapshots into:
- **Bronze:** source-faithful immutable snapshots.
- **Silver:** typed canonical tables, controlled ISO-3/taxonomy/drug mappings, alignment checks and explicit quarantine.
- **Gold:** separate clinical, genomic gene-hit, gene-sharing, same-contig co-occurrence and source-coverage marts.

MinIO provides S3-compatible storage. Apache Iceberg with a REST Catalog provides table snapshots/versioning. Parquet is the columnar format. dbt-duckdb defines tested Gold marts.

### 2. Analytics and ML — review, not forecasting

- Clinical prevalence numerator/denominator: resistant_n / tested_n from WHO GLASS.
- Genomic gene-hit numerator/denominator: isolates carrying a gene / eligible assembled isolates (asm_acc IS NOT NULL), including eligible isolates with zero AMR findings.
- CLSI M39-aligned confidence tiers and Wilson 95% confidence intervals accompany rate indicators.
- Median/MAD and CUSUM are the primary statistical review baselines. Isolation Forest and regularized XGBoost residual scoring with TreeSHAP are extensions only after baseline and synthetic-shift tests pass.
- Every alert means review closer; it is not an outbreak prediction.

**Future resistance forecasting is explicitly out of scope** across code, contracts, UI, diagrams and assistant prompts.

### 3. Gold publication bridge

The release command must validate contracts and dbt tests, create release metadata plus provenance/DQ inventory, then sync approved Gold artifacts to Cloudflare R2. Raw source data and PHI are never published. R2 is a serving mirror, not the Lakehouse source of truth.

### 4. Online serving

FastAPI provides versioned read-only endpoints and OpenAPI documentation. DuckDB queries only approved Gold artifacts. The public React application is deployed separately to Vercel or Cloudflare Pages and calls the API over HTTPS. CORS is restricted to configured frontend origins.

### 5. Grounded assistant — Wave 2

The assistant activates only after Wave 1 contracts and real-data pipelines pass the integration checkpoint. It must use:
- allowlisted read-only Gold query tools for numeric answers;
- retrieval over versioned project/source documentation for definitions and methodology;
- explicit table/source/denominator citations and sample-size caveats;
- refusal before query execution for clinical diagnosis, prescribing or dosing.

Default development mode remains deterministic mock. Ollama and cloud providers must not be described as live until integration and the fixed 15–20 question evaluation set pass.

## Delivery waves

- **Wave 1 core:** WHO GLASS, NCBI Isolates + MicroBIGG-E, CARD/ARO; Spark/Iceberg; DQ and quarantine; dbt Gold; confidence intervals; anomaly review; R2 publishing; read-only API and web hub.
- **Wave 2:** grounded explain-and-cite assistant, MLflow and optional ARMD benchmark.
- **Wave 3 conditional:** Kafka replay, Airflow orchestration, and NCDC/MAHASAR PDF parsing. These must never block the core release.

## Scientific and safety constraints

1. Never directly merge clinical prevalence, genomic gene-hit frequency or hospital-specific antibiogram rates.
2. Display denominator, source, release, confidence and coverage caveats with every metric.
3. Quarantine unknown mappings and invalid denominator records.
4. Treat anomalies as review signals, not outbreak predictions.
5. The assistant is not a diagnostic or antibiotic-prescribing system.
6. The online API and agent are read-only; never expose arbitrary SQL or write tools.
