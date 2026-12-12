# Contributing

## Runtime and execution environment
- The team baseline is Python 3.11.18 + Eclipse Temurin JDK 17.
- Docker Compose is the reference execution environment for all six laptops. Windows 10/11
  contributors use Docker Desktop with the WSL2 backend; run the repository from the WSL2
  filesystem for consistent file permissions and performance.
- Local virtual environments are supported only when they match the pinned Python/JDK baseline.
- Install exact dependencies from `requirements.txt`; do not introduce floating version ranges.
- `config/local.yaml` is the source of truth for data paths, pilot filters, and Spark driver memory.
  `.env.example` documents the small set of supported environment overrides. Never commit `.env`.

## Branches and releases
- `main` is protected and reserved for tagged checkpoints: `S0`, `CP1`, `CP2`, `CP3`, and `v1.0`.
- `develop` is the daily integration branch. All normal feature/fix/chore PRs target `develop`.
- Branch examples: `feat/p2-glass-adapter`, `fix/p4-iso3-quarantine`, `chore/p1-ci-gates`.
- Do not push directly to `main` or `develop`; open a pull request.
- Every PR into `develop` requires one approval from the assigned review pair and a green CI run.

## Ownership and mandatory review pairs
- P1: platform, repo, config, runner, CI, integration/release — reviewer P6.
- P2: WHO GLASS clinical ingestion — reviewer P3.
- P3: NCBI genomic ingestion — reviewer P2.
- P4: Spark Bronze/Silver/Gold and data quality — reviewer P5.
- P5: baselines, anomaly detection and model evaluation — reviewer P4.
- P6: DuckDB, Streamlit, QA, docs and demo — reviewer P1.
- Contract changes require producer and consumer review, even when a change is owned by one workstream.

## Required PR checks and definition of done
- CI status `CI / quality-gates` is green.
- Ruff lint and formatting, unit tests, all seven JSON schemas, and mock pipeline smoke pass.
- Input/output contract and record grain are unchanged or versioned with producer/consumer approval.
- Source provenance, data quality, null/duplicate/invalid-row behaviour are documented.
- No raw data, credentials, machine-specific absolute paths, Parquet outputs or local caches committed.
- Handoff note is posted and downstream consumer acknowledges receipt.
- Definition of Done: PR merged to `develop` + CI green + JSON contracts validated + handoff note
  posted + downstream consumer acknowledgement.

## Daily cadence
- 10:00 AM stand-up (15 minutes): blockers and contract flags.
- 18:00 integration merge window: merge approved PRs, then run the full mock pipeline.

## Scope control
Forecasting, wastewater, Kafka and Airflow are post-CP2 work. Do not merge PRs introducing these
features before Day 10 / CP2. Their schema fixtures may remain in `contracts/` for compatibility
and contract testing; fixture presence does not enable implementation or deployment.
