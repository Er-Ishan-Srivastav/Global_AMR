# Reproducible environment baseline

## Authoritative runtime

- Python **3.11.18** (pinned by `.python-version`, Docker image and GitHub Actions).
- Eclipse Temurin **JDK 17** (container, CI and local WSL2 environment).
- PySpark **3.5.7** (the explicitly requested lock) and DuckDB **2.0.1**, plus all other direct
  dependencies pinned exactly in `requirements.txt`. PySpark 3.5.10 is now available as a newer
  patch; retain 3.5.7 for this baseline until the team performs a deliberate Spark regression test.
- Docker Compose is the reference environment across the six laptops. Windows 10/11 contributors
  run Docker Desktop with its WSL2 backend. Do not use native Windows PySpark as the team baseline;
  this avoids per-machine Hadoop `winutils.exe` / `hadoop.dll` setup.

## Build and run

```bash
cp .env.example .env
# Build the pinned image.
docker compose build
# Run contract/unit tests inside the same container used by the team.
docker compose run --rm --entrypoint bash app -lc \
  "ruff check . && ruff format --check . && pytest tests/unit -q && pytest tests/contract -q"
# Generate deterministic mock data and validate its contract fixtures.
docker compose run --rm --entrypoint python app scripts/run_pipeline.py \
  --config config/local.yaml --mode mock --stage all
# Start the dashboard.
docker compose up
```

For local WSL2 development, install Python 3.11.18 and Eclipse Temurin JDK 17, create `.venv`,
run `make setup`, then `make test` and `make pipeline-smoke`. `make env-check` fails fast if the
Python or Java baseline differs.

## Memory and path policy

`config/local.yaml` is authoritative for paths, pilot country/organism/antibiotic filters, and
`spark.driver.memory: 4g`. The 4 GB driver cap is the default for 8 GB laptops. `.env.example`
contains supported runtime overrides only. Code must resolve data paths through the shared config
helper; machine-specific absolute paths in source code or PR descriptions are not acceptable.
