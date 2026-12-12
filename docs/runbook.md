# Runbook (Day-0 baseline)

1. Copy `.env.example` to `.env`; do not commit `.env`.
2. Build the authoritative environment with `docker compose build`. Windows 10/11 uses the WSL2 backend.
3. Run `docker compose run --rm --entrypoint bash app -lc "ruff check . && ruff format --check . && pytest tests/unit -q && pytest tests/contract -q"`.
4. Run `docker compose run --rm --entrypoint python app scripts/run_pipeline.py --config config/local.yaml --mode mock --stage all`. This validates fixture contracts and regenerates the deterministic Gold-feature CSV.
5. Start the dashboard with `docker compose up`; the mock Gold-feature CSV is shown with an explicit synthetic-data warning.
6. Place real source files only under configured raw data paths and record source URL, release, retrieval date, licence and SHA-256 in `docs/source_manifest.csv` before ingestion. Do not commit raw data.
7. The real Bronze/Silver/Gold/model stages are not complete until P2/P3/P4/P5 implement their adapters and transforms. `make pipeline` intentionally exits non-zero until then; do not claim a real-data end-to-end run.
8. Confirm data-source labels, sample sizes, coverage and limitation messages before demo.
