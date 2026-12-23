# Global AMR Data Hub — Decoupled Lakehouse & Cloud Serving Platform

A six-member Big Data Engineering and surveillance analytics platform for evidence-aware exploration of WHO GLASS clinical surveillance, NCBI Pathogen Detection / MicroBIGG-E genomic findings, and CARD/ARO reference vocabulary.

> **Implementation status:** this repository is a staged engineering baseline. Mock fixtures and API scaffolding are not live surveillance. Live source acquisition, Spark/Iceberg Bronze-Silver-Gold processing, Great Expectations gates, dbt Gold marts, validated anomaly workflows, R2 read-through and grounded assistant execution are not yet verified as complete.

## Revised proposal scope

- **Wave 1 core:** WHO GLASS-AMR/AMC, NCBI Isolates + MicroBIGG-E, CARD/ARO; PySpark 3.5; MinIO + Apache Iceberg; quarantine and Great Expectations; dbt-duckdb Gold marts; Wilson 95% intervals and CLSI M39-aligned confidence tiers; historical anomaly review; Cloudflare R2 publication; DuckDB/FastAPI and React/ECharts hub.
- **Wave 2:** Pydantic AI grounded explain-and-cite assistant, MLflow, optional de-identified ARMD benchmark.
- **Wave 3 conditional:** Kafka replay, Airflow orchestration, and NCDC/MAHASAR PDF adapters. These must not block the Wave 1 core release.

Future resistance forecasting, clinical diagnosis, antibiotic prescribing and patient-level EMR/PHI integration are out of scope. Wastewater is not part of the revised committed waves.

## Architecture

The local workstation Lakehouse owns ingestion and processing. MinIO + Iceberg retain source and medallion data. Spark handles distributed Bronze/Silver processing; unknown or invalid records are quarantined. dbt-duckdb produces separate-grain Gold marts.

Only validated Gold datasets, release metadata, provenance manifests and DQ scorecards are published to Cloudflare R2. The online tier serves approved artifacts through a read-only DuckDB/FastAPI API, with a React 19 + Vite + TypeScript + Tailwind + ECharts frontend.

## Scientific invariants

- WHO clinical resistance prevalence uses resistant_n / tested_n.
- NCBI genomic gene-hit frequency uses eligible assembled isolates as denominator (`asm_acc IS NOT NULL`), including eligible isolates with zero AMR hits.
- Clinical, genomic and hospital-specific measurements remain separate; never blend rates with incompatible denominators.
- Every percentage carries denominator, source release, confidence and coverage.
- Null means unavailable; zero means measured zero.
- Cross-species gene sharing and same-contig co-occurrence are review signals, not proof of transmission.
- Anomaly flags mean “review closer,” not “outbreak confirmed.”
- Synthetic fixtures are for development and testing only, never evidence.

## Implementation status

See [docs/REPO_AUDIT.md](docs/REPO_AUDIT.md) for the component-by-component audit and outstanding delivery gates. The current source adapters and medallion transforms contain placeholders; the API explicitly marks mock fixture responses and does not synthesize NCBI gene-hit outputs. A real data mode does not imply that real readers are already implemented.

## Technology baseline

| Area | Technology |
|---|---|
| Runtime | Python 3.11.x, Eclipse Temurin JDK 17, uv |
| Lakehouse | PySpark 3.5.7, MinIO, Apache Iceberg REST Catalog |
| Gold / query | dbt-duckdb, DuckDB 2.0.1 LTS |
| Data quality | Great Expectations, JSON Schema, pytest |
| Analytics / ML | Median/MAD, CUSUM, Isolation Forest, XGBoost residuals, TreeSHAP, MLflow |
| API / assistant | FastAPI, OpenAPI, slowapi, Pydantic AI, Ollama / cloud provider adapters |
| Frontend | React 19, Vite, TypeScript, Tailwind, Apache ECharts, TanStack |
| Optional profiles | Kafka 4.4 KRaft, Airflow 3.4 |
| Delivery | Docker Compose profiles, GitHub Actions CI |

## Local development

Install Python 3.11.x, Eclipse Temurin JDK 17, Node.js 22 and Docker Desktop (WSL2 backend on Windows). Create a platform-native virtual environment; do not share a Windows virtual environment with WSL2.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python scripts/check_environment.py
pytest tests/unit -q
pytest tests/contract -q
python scripts/run_pipeline.py --config config/local.yaml --mode mock --stage all
```

Start the resource-bounded core services:

```bash
cp .env.example .env
docker compose --profile core up -d --build
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

- Frontend: http://localhost:5173
- API docs: http://localhost:8000/docs
- API health: http://localhost:8000/health
- MinIO console: http://localhost:9001

Kafka and Airflow profiles are conditional and should remain off during core bring-up.

## Six workstreams

| Part | Responsibility | Review pair |
|---|---|---|
| P1 | Platform, lakehouse infrastructure, CI, publication bridge and API foundation | P6 |
| P2 | WHO GLASS clinical and AMC pipeline | P3 |
| P3 | NCBI isolates, MicroBIGG-E and CARD/ARO mappings | P2 |
| P4 | PySpark Bronze/Silver/Quarantine, DQ and dbt Gold marts | P5 |
| P5 | Statistical confidence, anomaly detection, model evaluation and MLflow | P4 |
| P6 | React hub, grounded assistant, integration QA and demo | P1 |

## Governance and delivery

Every real source snapshot must record source URL, release, retrieval date, licence, SHA-256 and row count in `docs/source_manifest.csv`. Raw source snapshots and secrets are not committed to Git.

Definition of Done: green CI, validated source contracts, passing dbt/DQ tests, peer-pair approval and an updated [Stage Iteration Log](docs/STAGE_ITERATION_LOG.md). `main` is reserved for reviewed release checkpoints; daily integration targets `develop`.
