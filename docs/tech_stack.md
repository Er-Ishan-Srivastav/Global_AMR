# Global AMR Data Hub — Frozen Technology Stack

The authoritative scope and version policy are in docs/PHASE0_ARCHITECTURE_FREEZE.md. This file summarizes the stack; it does not imply installed or verified runtime compatibility.

| Layer | Frozen target | Deployment / wave |
|---|---|---|
| Runtime | Python 3.11.x, Eclipse Temurin JDK 17, Node.js 22 LTS, uv | Local and containers |
| Ingestion/contracts | Python source adapters, HTTPX/Requests, JSON Schema, Pydantic, SHA-256 manifests | Wave 1 |
| Lakehouse storage | SeaweedFS S3, Apache Iceberg REST Catalog, Parquet | Local core |
| Distributed processing | Apache Spark / PySpark 3.5.7 | Local core |
| Data quality | JSON Schema, Great Expectations, pytest | Wave 1 |
| Gold transformation | dbt-duckdb | Wave 1 |
| Query/serving | DuckDB 2.0 LTS, FastAPI, OpenAPI, slowapi | Online serving |
| Statistical analysis | Wilson 95% intervals, documented confidence tiers, Median/MAD, CUSUM | Wave 1 |
| Anomaly ML | scikit-learn Isolation Forest, regularized XGBoost residual anomaly scoring, TreeSHAP | Wave 1 after statistical baselines |
| Model tracking | MLflow | Wave 2 |
| Event streaming | Apache Kafka 4.4 KRaft + Spark Structured Streaming | Wave 3 conditional |
| Workflow orchestration | Apache Airflow 3.4 | Wave 3 conditional |
| Gold publication | boto3 S3 client, Hugging Face Datasets (`hf://`) | Wave 1 |
| Assistant | Pydantic AI v2; Ollama Qwen2.5-7B local/offline option; hosted LLM online option | Wave 2 |
| RAG | Versioned knowledge corpus, retrieval/index technology selected by P6 after evaluation | Wave 2 |
| Frontend | React 19, Vite, TypeScript, Tailwind, shadcn/ui, Apache ECharts 6.1, TanStack Query/Table | Wave 1 |
| CI/CD | GitHub Actions, uv, Node 22, pytest, Ruff, TypeScript build | All waves |

## Workstation resource envelope

- Host baseline: 16 GB RAM.
- WSL2 cap: 10 GB RAM.
- Spark driver: 3 GB.
- DuckDB configured memory limit: 2 GB.
- Kafka and Airflow profiles must not run together with all heavy core services on the constrained laptop unless resource testing explicitly approves it.
- Run Ollama natively on the workstation GPU; do not bake model weights or API keys into application images.

## Version and compatibility freeze

Before S0, P1 must confirm exact patch versions and compatible dependency pins in the dependency lock. Any upgrade after freeze requires a regression plan and an ADR update. A target version in this document is not proof of installation or verification.