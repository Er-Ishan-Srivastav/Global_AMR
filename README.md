# Global AMR Data Hub

**Phase:** Day 0 — Architecture & Project Readiness Freeze  
**Implementation status:** Not started. Existing code, API/UI shells and synthetic fixtures are bootstrap/reference assets, not accepted end-to-end capabilities.

The Global AMR Data Hub is a six-member Big Data Engineering project to build an evidence-aware AMR Lakehouse and a separately deployable, read-only public web hub. It will harmonize selected public clinical and genomic AMR sources while preserving their distinct populations, measures and denominators.

## Start here

Read these documents before implementation begins:

1. [Phase 0 Architecture Freeze](docs/PHASE0_ARCHITECTURE_FREEZE.md) — authoritative boundaries, technology choices, scope and scientific invariants.
2. [Project Execution Blueprint](docs/PROJECT_EXECUTION_BLUEPRINT.md) — dependency chain, hand-offs, gates, risks and Definition of Done.
3. [Requirements Traceability](docs/REQUIREMENTS_TRACEABILITY.md) — proposal requirements mapped to components, owners and acceptance evidence.
4. [Architecture overview](docs/architecture.md) and [diagram source](docs/architecture_diagram.md).
5. [Contract index](docs/contract_index.md) and [data dictionary](docs/data_dictionary.md).
6. [Team workstreams](docs/team_workstreams.md), [Day-0 readiness](docs/day0_readiness.md) and [branch workflow](docs/branch_workflow.md).

## Target architecture

**Zone A — Local workstation Lakehouse:** source adapters → immutable Bronze → canonical Silver + quarantine → separate-grain Gold marts, using PySpark 3.5.7, MinIO, Apache Iceberg REST Catalog, Parquet, Great Expectations and dbt-duckdb.

**Release bridge:** make publish-gold is the planned fail-closed release interface. It will publish only validated Gold artifacts, release metadata, source manifest and DQ scorecards to Cloudflare R2.

**Zone B — Online serving:** read-only DuckDB 2.0 LTS → FastAPI/OpenAPI/slowapi → React 19/Vite/TypeScript/Tailwind/shadcn/ui/ECharts/TanStack. The local processing plane and cloud serving plane are independently deployable.

**Wave 2 assistant:** Pydantic AI v2 with allowlisted read-only Gold query tools and versioned knowledge retrieval. It is not a clinical decision-support system.

## Source waves

- **Wave 1 core:** WHO GLASS-AMR/AMC, NCBI Pathogen Detection Isolates + MicroBIGG-E, CARD/ARO reference mappings.
- **Wave 2:** grounded explain-and-cite assistant, MLflow tracking and optional ARMD CC0/de-identified hospital benchmark.
- **Wave 3 conditional:** Kafka replay, Airflow orchestration, NCDC/MAHASAR PDF parsing.

Future resistance forecasting, wastewater, patient-level EMR/PHI, clinical diagnosis/prescribing and outbreak prediction are excluded. Anomaly detection is historical review-priority analysis, not forecasting.

## Six workstreams

| Workstream | Responsibility | Review pair |
|---|---|---|
| P1 | Platform, Lakehouse infrastructure, CI, release bridge and API | P6 |
| P2 | WHO GLASS clinical/AMC and optional hospital/national adapters | P3 |
| P3 | NCBI Isolates, MicroBIGG-E, CARD/ARO and conditional event replay | P2 |
| P4 | Bronze/Silver/Quarantine, DQ and dbt Gold marts | P5 |
| P5 | Statistical confidence, anomaly review, evaluation and MLflow | P4 |
| P6 | Web hub, assistant Wave 2, integration QA and demo | P1 |

## Scientific invariants

- Clinical, genomic and hospital measures remain separate; never blend incompatible denominators.
- Genomic gene-hit frequency uses the eligible assembled-isolate universe, including eligible isolates with zero AMR findings.
- Every rate exposes numerator, denominator, source/release, coverage and confidence.
- Null means unavailable; zero means measured zero.
- Unknown mappings are quarantined, not guessed.
- Gene sharing and same-contig co-occurrence do not prove transmission.
- Synthetic fixtures are never surveillance evidence.

## Repository governance

The only long-lived remote branches are main and develop. Develop is the shared integration branch; main is the approved release baseline. See [branch workflow](docs/branch_workflow.md).

**This repository is being organized for the build. Do not interpret existing scaffolds or synthetic outputs as proof of completed implementation.**