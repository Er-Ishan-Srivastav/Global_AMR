# Global AMR Data Hub — architecture diagram source

The diagram below represents the target deployment boundaries. Kafka and Airflow are opt-in profiles; the first working milestone remains batch-first.

~~~mermaid
flowchart LR
  subgraph GOV["Orchestration and governance"]
    AIR["Airflow 3.4 DAGs<br/>optional post-CP2"]
    MLflow["MLflow model registry"]
    DQ["JSON Schema · Pandera<br/>Great Expectations/Soda adapters later"]
  end

  subgraph SRC["Data sources"]
    GLASS["WHO GLASS-AMR / AMC"]
    NCBI["NCBI Isolates + MicroBIGG-E"]
    CARD["CARD / ARO ontology"]
    ARMD["ARMD / NCDC benchmarks<br/>optional extensions"]
    SIM["Isolate event simulator"]
    KAFKA["Kafka 4.4 KRaft<br/>optional streaming profile"]
    SIM --> KAFKA
  end

  subgraph LOCAL["Local workstation lakehouse"]
    ADAPT["Python source adapters<br/>contracts + SHA-256 manifests"]
    BRONZE["BRONZE<br/>immutable source snapshots"]
    SILVER["SILVER<br/>ISO-3 · taxonomy · DQ gates"]
    QUAR["QUARANTINE<br/>invalid / unmapped records"]
    GOLD["GOLD marts · dbt-duckdb<br/>clinical · genomic · hospital · coverage"]
    ML["Median/MAD + CUSUM<br/>Isolation Forest · XGBoost/SHAP"]
    MINIO["MinIO S3"]
    ICE["Apache Iceberg + REST Catalog"]
    SPARK["Apache Spark 3.5"]
    GLASS --> ADAPT
    NCBI --> ADAPT
    CARD --> ADAPT
    ARMD -. optional .-> ADAPT
    ADAPT --> BRONZE
    BRONZE --> SILVER
    SILVER --> QUAR
    SILVER --> GOLD
    GOLD --> ML
    SPARK --- BRONZE
    SPARK --- SILVER
    SPARK --- GOLD
    MINIO --- ICE
    ICE --- BRONZE
    ICE --- SILVER
    ICE --- GOLD
  end

  subgraph CLOUD["Online serving tier"]
    PUB["Validated Gold + manifest<br/>publish bridge"]
    R2["Cloudflare R2<br/>versioned Gold artifacts"]
    DUCK["DuckDB read-only serving"]
    API["FastAPI + OpenAPI + slowapi"]
    ASSIST["Pydantic AI assistant<br/>mock → local Ollama / cloud LLM"]
    WEB["React 19 + Vite + TypeScript<br/>ECharts · TanStack"]
    PUB --> R2 --> DUCK --> API
    API --> ASSIST
    API --> WEB
  end

  GOLD --> PUB
  ML --> MLflow
  DQ -. validates .-> SILVER
  DQ -. validates .-> GOLD
  AIR -. orchestrates .-> ADAPT
  AIR -. orchestrates .-> ML
  KAFKA -. optional feed .-> SPARK
~~~

## Metric-grain rule

Clinical prevalence, hospital antibiogram rates and genomic gene-hit frequency remain in separate Gold marts and retain their own denominators. A viewer can inspect these measures side by side, but the platform must not imply that the measurements are interchangeable.

## Runtime note

The local lakehouse and cloud serving tier are independently deployable. Local model inference can use Ollama for development/viva; a hosted model can be configured for a public deployment. Never expose R2 credentials or model API keys to the browser.
