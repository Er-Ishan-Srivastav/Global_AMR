# Stage Iteration Log

**Active baseline:** Day 0 — Decoupled Lakehouse + Cloud Serving  
**Working branch:** chore/p1-day0-lakehouse-baseline  
**Target integration branch:** develop  
**Date:** 2026-12-23

## Day-0 baseline checklist

- [x] Python 3.11.x / Temurin JDK 17 baseline documented and checked by scripts/check_environment.py.
- [x] Spark driver cap set to 3 GB.
- [x] MinIO, Iceberg REST Catalog, Cloudflare R2 and assistant configuration blocks added.
- [x] Streamlit entry point removed from the target branch; React/Vite/ECharts frontend scaffold added.
- [x] FastAPI read-only API shell and mock assistant endpoint added.
- [x] Mock assistant refuses patient-specific prescribing and labels its limitations.
- [x] R2 publication bridge added with contract validation, release manifest, SHA-256 inventory and synthetic-publish guard.
- [x] Docker Compose split into core, stream and orchestrate profiles.
- [x] dbt-duckdb, Airflow DAG placeholder and technology documentation added.
- [x] MicroBIGG-E findings schema extended; gene-sharing and contig co-occurrence Gold schemas and synthetic fixtures added.
- [x] Backend and frontend CI jobs defined.

## Verification still required on a clean clone

- [ ] Python 3.11 dependency installation on Windows and WSL2.
- [ ] Ruff lint/format, unit tests, 14 contract groups and mock pipeline in the current branch CI.
- [ ] Docker Compose config validation and core image build.
- [ ] Frontend npm install, TypeScript check and Vite build.
- [ ] MinIO bucket initialization and Iceberg REST Catalog connectivity.
- [ ] DuckDB query against an actual Gold artifact.
- [ ] R2 dry-run followed by a private test-bucket publish (never publish synthetic data publicly).
- [ ] Live Ollama/cloud LLM execution, RAG retrieval and assistant evaluation.

## Explicit non-claims

No live WHO/NCBI source ingestion, validated clinical/hospital surveillance release, trained anomaly model, live RAG vector index or public cloud API is claimed by this Day-0 scaffold. Kafka, Airflow, forecasting and optional hospital/national sources remain gated until the corresponding integration and quality checks pass.

## Change ledger

| Date | Stage | Summary |
|---|---|---|
| 2026-12-23 | Day 0 | Migrated project direction from Streamlit-only to a decoupled local lakehouse and cloud-serving baseline. |
