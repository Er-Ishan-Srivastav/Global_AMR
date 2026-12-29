# Runbook — Phase 0 Decoupled Lakehouse + Cloud Hub

## 1. Configure local environment

Copy `.env.example` to `.env` and keep all real credentials out of Git. Recommended baseline on Windows 10/11 is Docker Desktop (WSL2 backend) using the pinned Python `3.11.18` + Temurin JDK 17 container.

## 2. Start local Wave 1 core profile (SeaweedFS + FastAPI)

```bash
cp -n .env.example .env 2>/dev/null || true
docker compose --profile core up -d --build

# One-shot admin bootstrap on a fresh SeaweedFS volume (attaches least-privilege S3 Tables policy)
docker compose --profile core exec \
  -e SEAWEED_ADMIN_ACCESS_KEY=amr_local_admin_key \
  -e SEAWEED_ADMIN_SECRET_KEY=amr_local_admin_secret_change_me \
  api python scripts/init_seaweedfs_table_policy.py
```

Expected local loopback endpoints (`127.0.0.1` only):
- FastAPI docs: `http://127.0.0.1:8000/docs`
- FastAPI health: `http://127.0.0.1:8000/health`
- SeaweedFS S3 API: `http://127.0.0.1:8333`
- SeaweedFS Iceberg REST Catalog: `http://127.0.0.1:8181`
- SeaweedFS Filer UI: `http://127.0.0.1:8888`
- SeaweedFS Master UI: `http://127.0.0.1:9333`

Start the web application in another terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open `http://localhost:5173`.

## 3. Validate code, contracts, least-privilege IAM, and Gate G2 Spark-Iceberg

```bash
docker compose --profile core exec api bash -c \
  "ruff check . && ruff format --check . && PYTHONPATH=src pytest -q && python scripts/phase0_preflight.py && python scripts/smoke_b1_seaweedfs.py"
```

Run the live Gate G2 Spark -> SeaweedFS Iceberg commit and restart-persistence proof:

```bash
docker compose --profile core exec api python scripts/verify_spark_iceberg_seaweedfs.py --phase write
docker compose --profile core restart seaweedfs && sleep 4
docker compose --profile core exec api python scripts/verify_spark_iceberg_seaweedfs.py --phase verify-persist
docker compose --profile core exec api python scripts/verify_spark_iceberg_seaweedfs.py --phase cleanup
```

## 4. Optional profiles (Wave 2 / Wave 3)

- MLflow tracking (Wave 2): `docker compose --profile core --profile mlops up -d`
- Kafka 4.4 KRaft (Wave 3): `docker compose --profile core --profile stream up -d`
- Airflow 3.4 + MLflow (Wave 3): `docker compose --profile core --profile orchestrate up -d`

Keep optional profiles off until Wave 1 core gates pass.

## 5. Data provenance and publication controls

Raw source files stay under `data/raw/` (gitignored). Stamp every real raw download into `docs/source_manifest.csv` using `scripts/register_raw_source.py` (which verifies SHA-256 and blocks synthetic CSV, TSV, JSONL, and Parquet files). Keep clinical (WHO GLASS / ECDC EARS-Net), hospital, and genomic (NCBI) metrics strictly separate. `scripts/publish_gold.py` enforces one relative-path allowlist across local and Hugging Face targets, blocks symlinks, and blocks synthetic metadata.

## 6. Assistant status

`POST /v1/ask` runs in deterministic `mock` mode during Wave 1 (`15/minute` rate limit). It refuses patient-specific diagnosis and antibiotic prescribing. Live Pydantic AI v2 + RAG tools are gated to Wave 2.
