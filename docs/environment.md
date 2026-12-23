# Reproducible environment baseline

## Authoritative runtime

- Python 3.11.x (pinned by .python-version, Docker image and CI).
- Eclipse Temurin JDK 17 for Spark.
- PySpark 3.5.7, Py4J 0.10.9.7, DuckDB 2.0.1. PyArrow is pinned to 12.0.1 to remain within the documented PySpark 3.5.7 Arrow integration range.
- dbt-duckdb 1.11.1 is the maintained adapter pin; avoid the yanked 1.9.1 release.
- Node.js 22 for the React/Vite frontend.
- Windows 10/11 contributors should use Docker Desktop with WSL2 backend. Native Windows PySpark is not the supported batch baseline.

## Windows Git Bash setup

Python virtual environments created on Windows use Scripts, not bin.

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

GNU Make is not required for Windows Git Bash. Run the Python commands directly, or install GNU Make separately. WSL2 uses .venv/bin/activate and may use the Makefile targets.

## Core services

~~~bash
cp .env.example .env
docker compose --profile core up -d --build
cd frontend && npm install && npm run dev
~~~

- React frontend: http://localhost:5173
- FastAPI and OpenAPI: http://localhost:8000/docs
- Health: http://localhost:8000/health
- MinIO console: http://localhost:9001

The stream profile adds Kafka 4.4 KRaft. The orchestrate profile adds Airflow 3.4 and MLflow. Do not enable these profiles during initial core bring-up.

## Memory and path policy

config/local.yaml is authoritative for pilot filters and relative data paths. Spark driver memory is capped at 3g; DuckDB is configured for 2GB. Do not hardcode machine-specific paths. .env.example contains environment placeholders only; never commit real secrets.
