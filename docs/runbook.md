# Runbook — Phase 0 Decoupled Lakehouse + Cloud Hub

## 1. Configure local environment

Copy `.env.example` to `.env` and keep all real credentials out of Git. Recommended baseline on Windows 10/11 is Docker Desktop (WSL2 backend) using the pinned Python `3.11.18` + Temurin JDK 17 container.

## 2. Start local Wave 1 core profile (SeaweedFS + FastAPI)

```bash
cp .env.example .env
docker compose --profile core up -d --build
```

Expected local endpoints:
- FastAPI docs: `http://localhost:8000/docs`
- FastAPI health: `http://localhost:8000/health`
- SeaweedFS S3 API: `http://localhost:8333`
- SeaweedFS Iceberg REST Catalog: `http://localhost:8181`
- SeaweedFS Filer UI: `http://localhost:8888`
- SeaweedFS Master UI: `http://localhost:9333`

Start the web application in another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`.

## 3. Validate code, contracts, and SeaweedFS live runtime

```bash
docker compose --profile core exec api bash -c \
  "ruff check . && PYTHONPATH=src pytest -q && python scripts/phase0_preflight.py && python scripts/smoke_b1_seaweedfs.py"
```

Run an isolated mock pipeline + fail-closed publish dry-run without overwriting tracked sample fixtures:

```bash
make docker-mock
```

## 4. Optional profiles (Wave 2 / Wave 3)

- MLflow tracking (Wave 2): `docker compose --profile core --profile mlops up -d`
- Kafka 4.4 KRaft (Wave 3): `docker compose --profile core --profile stream up -d`
- Airflow 3.4 + MLflow (Wave 3): `docker compose --profile core --profile orchestrate up -d`

Keep optional profiles off until Wave 1 core gates pass.

## 5. Data provenance and publication controls

Raw source files stay under `data/raw/` (gitignored). Stamp every real raw download into `docs/source_manifest.csv` using `scripts/register_raw_source.py` (which verifies SHA-256 and refuses synthetic fixtures). Keep clinical (WHO GLASS / ECDC EARS-Net), hospital, and genomic (NCBI) metrics strictly separate. `scripts/publish_gold.py --target huggingface` blocks synthetic `DATA_MODE=mock`, synthetic Parquet metadata, and non-allowlisted files.

## 6. Assistant status

`POST /v1/ask` runs in deterministic `mock` mode during Wave 1. It refuses patient-specific diagnosis and antibiotic prescribing. Live Pydantic AI v2 + RAG tools are gated to Wave 2.
