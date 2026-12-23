# Global AMR Data Hub — technology stack

| Layer | Baseline technology | Deployment |
|---|---|---|
| Runtime | Python 3.11.x, Eclipse Temurin JDK 17, uv | Local + containers |
| Ingestion and contracts | Python adapters, HTTPX/Requests, JSON Schema, Pydantic, SHA-256 | Local |
| Lakehouse storage | MinIO S3, Apache Iceberg, REST Catalog, Parquet | Local Docker profile core |
| Distributed processing | Apache Spark / PySpark 3.5.7, Structured Streaming later | Local; stream profile is optional |
| Data quality | Pandera, JSON Schema, pytest; Great Expectations/Soda adapters can be added | Local/CI |
| Gold transformation | dbt-duckdb, DuckDB 2.x | Local |
| Analytics / ML | SciPy/statistical baselines, scikit-learn Isolation Forest, XGBoost, SHAP | Local |
| Model tracking | MLflow | Optional orchestrate profile |
| Event streaming | Apache Kafka 4.4 KRaft | Optional stream profile |
| Workflow orchestration | Apache Airflow 3.4 | Optional orchestrate profile |
| Gold publication | boto3 S3 client, Cloudflare R2 | Local-to-cloud bridge |
| API | FastAPI, OpenAPI, Pydantic, slowapi | Online serving |
| Assistant | Pydantic AI; Ollama local model or hosted LLM | API-side only |
| RAG extension | Qdrant/vector store, embedding model, hybrid retrieval/reranking | Planned extension; not in current mock endpoint |
| Frontend | React 19, Vite, TypeScript, Tailwind CSS, Apache ECharts 6.1, TanStack Query/Table | Vercel or Cloudflare Pages |
| CI/CD | GitHub Actions, uv, Node 22, pytest, Ruff, TypeScript build | GitHub-hosted runners |

## Memory-aware local defaults

- Spark driver: 3 GB.
- DuckDB: 2 GB configured limit.
- Core API container: 4 GB memory limit.
- Kafka and Airflow/MLflow are separate profiles; do not enable all profiles on a memory-constrained laptop at once.
- Run Ollama natively on the workstation GPU for development. Do not package the model weights into the API image.
