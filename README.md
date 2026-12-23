# Global AMR Data Hub — Decoupled Lakehouse & Cloud Serving Platform

A six-member Big Data Engineering and surveillance analytics platform integrating public clinical surveillance (WHO GLASS-AMR/AMC), isolate and genomic resistance findings (NCBI Pathogen Detection / MicroBIGG-E), and CARD/ARO reference vocabulary. The platform is designed around a reproducible local lakehouse and a separately deployable read-only web-serving tier.

> **Implementation status:** this repository is a staged implementation baseline. The deterministic synthetic fixture path and contracts are available for development. Real source acquisition, complete Spark/Iceberg transformations, live R2 publication, trained model workflows, and live LLM provider execution must be verified as individual workstreams deliver them. Synthetic records are not surveillance evidence.

## Target architecture

- **Local workstation lakehouse:** Docker Compose core, stream, and orchestrate profiles. Core contains MinIO (S3-compatible object storage), Iceberg REST Catalog, and FastAPI. PySpark is the batch compute runtime; Parquet/Iceberg are the lakehouse formats. dbt-duckdb provides a Gold-mart modeling path.
- **Optional stream and orchestration profiles:** Kafka 4.4 in KRaft mode and Airflow 3.4 + MLflow. Keep these disabled during the core MVP until the CP2 gates are met.
- **Cloud publication:** make publish-gold validates contracts and prepares a release manifest; with configured Cloudflare R2 credentials it publishes Gold artifacts and provenance metadata to the configured bucket/prefix. The public API should expose only validated read-only artifacts.
- **Serving and assistant:** FastAPI + OpenAPI + slowapi, DuckDB read-only analytical queries, and a Pydantic AI-compatible assistant boundary. Default provider is mock; local Ollama or a hosted LLM must be explicitly configured and tested.
- **Web interface:** React 19 + Vite + TypeScript + Tailwind CSS + Apache ECharts + TanStack Query/Table. The frontend is hosted separately (Vercel or Cloudflare Pages) and communicates with the API using VITE_API_BASE_URL.

## Technology baseline

| Area | Technology |
|---|---|
| Runtime | Python 3.11.x, Eclipse Temurin JDK 17, uv |
| Ingestion/contracts | Python adapters, JSON Schema, Pydantic, SHA-256 manifests |
| Lakehouse | PySpark 3.5.7, MinIO, Apache Iceberg REST Catalog, Parquet |
| Gold modeling | DuckDB 2.0.1, dbt-duckdb |
| Data quality | Pandera, pytest; Great Expectations can be added when its rules are adopted |
| Analytics/ML | Median/MAD, CUSUM, Isolation Forest, XGBoost, SHAP, MLflow |
| API/assistant | FastAPI, OpenAPI, slowapi, Pydantic AI, Ollama/cloud provider adapter |
| Frontend | React 19, Vite, TypeScript, Tailwind, ECharts, TanStack Query/Table |
| Optional services | Kafka 4.4 KRaft, Airflow 3.4 |
| Delivery/observability | Docker Compose, GitHub Actions; add OpenTelemetry/Prometheus/Grafana during deployment hardening |

## Local development

### Windows Git Bash

Install Python 3.11.x (64-bit), Eclipse Temurin JDK 17, Node.js 22, and Docker Desktop with WSL2 backend. Python virtual environments created on Windows use Scripts, not bin.

~~~bash
cd /d/amr_implementation_kit
py -3.11 -m venv .venv
source .venv/Scripts/activate
python --version
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python scripts/check_environment.py
pytest tests/unit -q
pytest tests/contract -q
python scripts/run_pipeline.py --config config/local.yaml --mode mock --stage all
~~~

### WSL2 / Linux

Install Python 3.11.x, Eclipse Temurin JDK 17, Node.js 22, GNU Make and Docker. Create a Linux-native virtual environment (do not reuse a Windows .venv).

~~~bash
python3.11 -m venv .venv
source .venv/bin/activate
make setup
make test
make pipeline-smoke
~~~

### Start services

~~~bash
cp .env.example .env
docker compose --profile core up -d --build
cd frontend && npm install && npm run dev
~~~

- Frontend: http://localhost:5173
- API docs: http://localhost:8000/docs
- API health: http://localhost:8000/health
- MinIO console: http://localhost:9001

Start optional profiles only when needed:

~~~bash
docker compose --profile core --profile stream up -d
docker compose --profile core --profile orchestrate up -d
~~~

## Data semantics and governance

- Keep WHO clinical resistance prevalence, hospital antibiogram indicators, and NCBI genomic gene-hit frequency in separate analytical grains.
- Every percentage must expose its denominator and source release.
- Null means unavailable; zero means measured zero.
- Unknown country, organism, gene or drug mappings are quarantined, not guessed.
- Raw source snapshots are immutable and are not committed to Git.
- Only small synthetic fixtures under data/sample/ and contracts/mock/ are versioned.
- Every real source snapshot requires source URL, release, retrieval date, licence and SHA-256 in docs/source_manifest.csv.
- Anomaly flags are review signals, not outbreak predictions. The platform does not diagnose or prescribe.

## Six workstreams

| Part | Responsibility | Review pair |
|---|---|---|
| P1 | Platform, lakehouse infrastructure, CI, publication bridge and API foundation | P6 |
| P2 | WHO GLASS clinical and AMC pipeline | P3 |
| P3 | NCBI isolates, MicroBIGG-E and CARD/ARO mappings | P2 |
| P4 | PySpark Bronze/Silver/Quarantine, data quality and dbt Gold marts | P5 |
| P5 | Statistical baselines, anomaly detection, model evaluation and MLflow | P4 |
| P6 | React hub, serving integration, grounded assistant, QA and demo | P1 |

See docs/architecture.md, docs/team_workstreams.md, docs/day0_readiness.md and CONTRIBUTING.md.
