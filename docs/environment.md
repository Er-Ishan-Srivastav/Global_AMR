# Reproducible environment baseline

## Authoritative runtime

- **Python 3.11.18** (pinned by `.python-version`, `Dockerfile`, and GitHub Actions CI).
- **Eclipse Temurin JDK 17** for PySpark 3.5.7.
- **Core Python pins (`requirements.txt`):** `pyspark==3.5.7`, `pyarrow==17.0.0`, `duckdb==2.0.1`, `dbt-duckdb==1.11.1`, `huggingface-hub==0.27.1`, `fastapi==0.115.6`, `pytest==8.3.4`, `ruff==0.9.6`.
- **Node.js 22** with `frontend/package-lock.json` (`npm ci`) for React 19 / Vite 6 / Apache ECharts 6.1.
- **Windows 10/11 contributors:** Use Docker Desktop with WSL2 backend (`docker compose --profile core`). Native Windows PySpark is not the supported batch baseline.

## Docker-first verification (recommended for all 6 team members)

```bash
cp .env.example .env
docker compose --profile core up -d --build
docker compose --profile core exec api bash -c \
  "python --version && ruff check . && PYTHONPATH=src pytest -q && python scripts/smoke_b1_seaweedfs.py"
```

## Optional local Python virtual environment (Windows Git Bash / WSL2)

Do not share a `.venv` across Windows and WSL2.

```bash
# Windows Git Bash: source .venv/Scripts/activate | WSL2/Linux: source .venv/bin/activate
uv venv .venv --python 3.11
source .venv/Scripts/activate
uv pip install -r requirements.txt
python scripts/check_environment.py
PYTHONPATH=src pytest -q
```

## Core services (`--profile core`)

- React frontend: `http://localhost:5173`
- FastAPI & OpenAPI: `http://localhost:8000/docs` (`/health`)
- SeaweedFS S3 Gateway: `http://localhost:8333`
- SeaweedFS Apache Iceberg REST Catalog: `http://localhost:8181`
- SeaweedFS Filer / Master UI: `http://localhost:8888` / `http://localhost:9333`

Optional profiles: `mlops` (MLflow `:5000`, Wave 2), `stream` (Kafka 4.4 KRaft `:9092`, Wave 3), and `orchestrate` (Airflow 3.4 `:8080`, Wave 3).

## Memory and path policy

`config/local.yaml` is authoritative for relative data paths and hardware caps (`spark.driver.memory: 3g`, `duckdb_memory_limit: 2GB`, `seaweedfs` `1g`, `api` `4g`). Never hardcode machine-specific paths or personal GCP project IDs in source code.
