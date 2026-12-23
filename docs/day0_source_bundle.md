# Day-0 repository baseline and source bundle

The repository is maintained directly through GitHub. Use develop for active integration and main for reviewed release checkpoints. Do not copy an old Streamlit-era archive over the updated branch.

The current baseline includes:
- Python 3.11.x + Eclipse Temurin JDK 17 and a memory-aware Spark configuration.
- MinIO + Iceberg REST Catalog local lakehouse profiles.
- FastAPI API, DuckDB local fixture query path and a deterministic mock assistant boundary.
- React 19 + Vite + TypeScript + Tailwind + ECharts frontend.
- Cloudflare R2 publishing scaffold and source provenance metadata.
- dbt-duckdb, optional Airflow/MLflow and Kafka KRaft scaffolds.
- Expanded NCBI MicroBIGG-E and Gold genomic contracts.
- Backend and frontend CI gates, runbooks and Mermaid architecture documentation.

## Important limits

This is a staged architecture baseline, not a completed production surveillance pipeline. Real WHO/NCBI source adapters, complete Spark/Iceberg transformations, R2 production read-through, live RAG/vector retrieval and live LLM provider integration remain implementation tasks. Synthetic fixtures are for contract and UI development only and must not be interpreted as real AMR surveillance.

## Contributor handoff

1. Fetch develop and create a feature branch.
2. Use the Python 3.11 / Temurin JDK 17 runtime described in docs/environment.md.
3. Run backend lint/tests/contracts/mock pipeline and frontend TypeScript/Vite build.
4. Keep raw data and credentials out of Git.
5. Preserve clinical, genomic and hospital metric grains separately.
6. Submit a pull request to develop with test results, DQ metrics and downstream handoff notes.
