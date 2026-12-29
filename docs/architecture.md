# Target Architecture Overview

This document summarizes the authoritative [Phase 0 Architecture Freeze](PHASE0_ARCHITECTURE_FREEZE.md). If a conflict is found, the freeze charter and a subsequently approved decision-log entry take precedence.

## Zone A — Local workstation Lakehouse

1. **Source adapters:** WHO GLASS-AMR/AMC, NCBI Isolates + MicroBIGG-E, CARD/ARO reference vocabulary.
2. **Bronze:** immutable source-faithful snapshots with source release, retrieval timestamp, licence, checksum and row count.
3. **Silver:** typed canonical records, original source values, mapping status, lineage and validation metadata.
4. **Quarantine:** invalid, unmapped, duplicate or semantically inconsistent records with reason codes and source references.
5. **Gold:** separate clinical, genomic, gene-sharing, same-contig co-occurrence and source-coverage marts. Optional ARMD hospital mart is separate and Wave 2.
6. **Analytics:** Wilson 95% intervals and documented confidence tiers; Median/MAD + CUSUM primary historical anomaly baselines; Isolation Forest and regularized XGBoost residual anomaly scoring as separately evaluated extensions.

Runtime: Python 3.11.x, Temurin JDK 17, PySpark 3.5.7, SeaweedFS, Apache Iceberg REST Catalog, Parquet, Great Expectations and dbt-duckdb. Resource defaults: WSL2 10 GB, Spark driver 3 GB, DuckDB 2 GB. Kafka and Airflow remain optional profiles.

## Publish bridge

The intended make publish-gold command is a release boundary, not a general file sync. It must fail closed unless contract, DQ, dbt and applicable model gates pass. It publishes allowlisted Gold artifacts, source_manifest.csv, release_metadata.json and DQ scorecards to Hugging Face Datasets (`hf://`). It never publishes raw source data, PHI, credentials or unapproved synthetic fixtures.

## Zone B — Online serving

Hugging Face Datasets (`hf://`) → read-only DuckDB 2.0 LTS → FastAPI/OpenAPI/slowapi → React 19 web hub. The online service reads only versioned, approved Gold releases and exposes provenance and data-release status. API filters are parameterized and allowlisted; arbitrary SQL and mutation endpoints are prohibited.

## Assistant — Wave 2

Pydantic AI v2 orchestrates a finite tool set. Exact numerical answers come from read-only Gold queries; definitions and methodology come from versioned knowledge documents. Every answer must validate source, denominator and citation support. Ollama is the local/offline option; hosted LLM is optional for online use. The assistant refuses diagnosis, prescribing, dosing and unsupported outbreak conclusions.

## Optional extensions

- **Wave 2:** ARMD CC0/de-identified hospital benchmark, MLflow tracking and grounded assistant.
- **Wave 3:** Kafka 4.4 KRaft replay, Airflow 3.4 orchestration, NCDC/MAHASAR PDF parsing.

No future resistance forecasting, wastewater, patient-level PHI, PostgreSQL service or Streamlit/Plotly dashboard is in the frozen scope.

## Scientific constraints

Clinical prevalence, genomic gene-hit frequency and hospital antibiogram rates retain distinct denominators and grains. Anomaly flags are review-priority signals only. Gene sharing and contig co-occurrence are descriptive, non-causal observations.\n\n## Implementation status clarification\n\nThis is a target architecture overview. It must not be read as evidence that all planned Gold marts, Great Expectations checkpoints, anomaly models or live publication are implemented. Consult `PHASE0_ACCEPTANCE_EVIDENCE.md` for the verified/pending matrix.\n