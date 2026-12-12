# Global AMR Surveillance & Early-Warning Analytics Platform

A six-member starter scaffold for a 15-working-day MVP. This is not a completed surveillance
pipeline. WHO GLASS and NCBI adapters, Spark transformations and model stages remain workstream
implementation tasks.

## Day-0 baseline

- Python 3.11.18 + Eclipse Temurin JDK 17.
- PySpark 3.5.7 (the requested lock) + DuckDB 2.0.1; every direct dependency is pinned in
  `requirements.txt`. PySpark 3.5.10 is a newer available patch; upgrade only after the team
  completes a regression test and updates the pinned baseline.
- Docker Compose is the reference environment for all six machines. Windows 10/11 uses Docker
  Desktop with WSL2 backend; native Windows PySpark is not the supported team baseline.
- `config/local.yaml` owns data paths, pilot filters and `spark.driver.memory: 4g`.
- All generated and sample records are synthetic. Do not interpret them as real AMR surveillance.

## First run

```bash
cp .env.example .env
docker compose build
docker compose run --rm --entrypoint bash app -lc \
  "ruff check . && ruff format --check . && pytest tests/unit -q && pytest tests/contract -q"
docker compose run --rm --entrypoint python app scripts/run_pipeline.py \
  --config config/local.yaml --mode mock --stage all
docker compose up
```

Open the dashboard at `http://localhost:8501` after the Compose service starts.

For a local WSL2 environment, install Python 3.11.18 and Temurin JDK 17, create/activate `.venv`,
then run `make setup`, `make test`, `make pipeline-smoke`, and `make app`.

## Shared contracts and fixtures

The seven JSON Schema files in `contracts/` are the contract freeze baseline. The contract suite
validates the WHO GLASS and NCBI sample CSVs, plus JSONL fixtures for the Silver/Gold outputs,
anomaly signal, forecast eligibility status and optional wastewater-association contract. The
`contracts/mock/` pack provides source-shaped Bronze CSVs and canonical Silver/Gold JSONL examples
so downstream workstreams can develop without waiting for external data acquisition.

`make mock` regenerates the deterministic Gold-feature CSV. The synthetic feature fixture contains
45 countries × 2 organisms × 2 antibiotic classes × 9 years. Synthetic shifts and sparse-coverage
examples exist only to exercise tests. They are not epidemiological findings.

## MVP scope and exclusions

Core MVP: WHO GLASS clinical aggregates, NCBI Pathogen Detection isolate/gene metadata, immutable
source manifest, PySpark Bronze/Silver/Gold, Parquet, DuckDB, coverage-aware metrics, baselines,
Isolation Forest and Streamlit/Plotly dashboard.

Forecasting, wastewater, Kafka and Airflow are post-CP2 (after Day 10). PostgreSQL/PostGIS,
OpenFlights connectivity, required wastewater ingestion, genotype-to-phenotype prediction and
outbreak prediction are not MVP requirements. The `gold_forecast` and optional wastewater schemas
remain present only for contract compatibility; the optional feature flags are off.

## Six workstreams

1. P1 — Platform / integration lead: repo, config, runner, CI, release.
2. P2 — Clinical source pipeline: WHO GLASS-AMR.
3. P3 — Genomic source pipeline: NCBI Pathogen Detection.
4. P4 — PySpark Bronze / Silver / Gold, features and data quality.
5. P5 — Baselines, anomaly detection and model evaluation.
6. P6 — DuckDB, Streamlit / Plotly, QA, documentation and demo.

Review pairs: P2 ↔ P3, P4 ↔ P5, P1 ↔ P6. Stand-up is 10:00 AM; integration window is 18:00.
See `CONTRIBUTING.md` and `docs/day0_readiness.md`.

## GitHub setup still required

The local Git repository has `main` and `develop` branches. The remote must still be created and
connected, and an owner/admin must enable branch protection, required review and status checks.
Follow `docs/github_repository_setup.md` and then create the S0, S1, CP1, CP2, CP3 and v1.0
milestones with `scripts/create_github_milestones.sh`.

## Data and provenance rules

- Raw source data stays under the configured raw data path and is never committed.
- Only small, synthetic fixtures under `data/sample/` and `contracts/mock/` are versioned.
- Before downloading real data, add a manifest row with `source_id`, `source_url`,
  `release_version`, `retrieval_date`, `licence`, and `sha256`.
- Keep clinical AMR outcomes and genomic gene findings at separate analytical grains.
- Null means unavailable; zero means measured zero.
- Unknown country or organism mappings are quarantined, not guessed.
- Never call an anomaly an outbreak prediction.
