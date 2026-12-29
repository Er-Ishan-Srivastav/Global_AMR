> **Status Amendment (2026-12-29 — Phase 0 Complete / Wave 1 Active):** This Day-0 charter is retained as the historical architecture-freeze record. Phase 0 platform implementation is now complete on `develop` (`ceb837b`) and `main` (`71b5d9f`). Two ratified zero-cost amendments supersede the original Day-0 infrastructure references below (see `docs/decisions.md`):
> - **ADR-002:** Digest-pinned **SeaweedFS** (`weed mini`: S3 `:8333` + Iceberg REST `:8181`) replaces archived MinIO Community Edition.
> - **ADR-008:** Fail-closed **Hugging Face Datasets (`hf://`)** replaces credit-card-gated Cloudflare R2.
> - See `docs/PHASE0_ACCEPTANCE_EVIDENCE.md` and `docs/STAGE_ITERATION_LOG.md` for current implementation status and explicit non-claims.

# Phase 0 — Architecture & Project Readiness Freeze

**Project:** Global AMR Data Hub — Decoupled Lakehouse & Cloud Serving Platform  
**Phase:** Day 0 / Pre-Build  
**Status:** Proposed frozen baseline; implementation has not started  
**Authority:** Project lead and P1–P6 team sign-off required before S0  
**Canonical companion documents:** `PROJECT_EXECUTION_BLUEPRINT.md`, `REQUIREMENTS_TRACEABILITY.md`, `decisions.md`

## 1. Purpose and freeze boundary

Phase 0 prepares the team to begin implementation. It freezes the system boundaries, technology choices, source priorities, analytical semantics, contracts, ownership, dependencies, delivery gates and cut order.

**No production feature implementation is authorized during Phase 0.** Existing code, API shells, UI scaffolds and synthetic fixtures are reference/bootstrap assets only. Their presence does not mean a capability is implemented or accepted.

A change to a frozen decision requires a documented decision-log entry with: problem, alternatives, impact on contracts/workstreams, owner, reviewer and approval. Do not silently change architecture in code.

## 2. Frozen system architecture

### Zone A — Local workstation Lakehouse (system of record for processing)

- Docker Compose profiles: `core`, `stream`, `orchestrate`.
- Python 3.11.x, Eclipse Temurin JDK 17, Node.js 22 LTS; `uv` for Python dependency management.
- PySpark 3.5.7 for distributed batch processing.
- MinIO S3-compatible object storage + Apache Iceberg REST Catalog; Parquet is the portable file format.
- Medallion layers: immutable Bronze, canonical Silver, explicit Silver quarantine, governed Gold.
- Great Expectations quality checks and dbt-duckdb Gold modelling.
- Statistical confidence and anomaly-review outputs, with MLflow tracking when the relevant wave is reached.

The 16 GB workstation constraint is a design input: WSL2 memory cap 10 GB, Spark driver 3 GB, DuckDB default limit 2 GB. Do not run all optional profiles simultaneously.

### Publish bridge — controlled local-to-cloud release

One release command, `make publish-gold`, is the intended publication interface. It must run contract tests, dbt tests and required DQ/model gates before publishing only approved Gold artifacts, `source_manifest.csv`, `release_metadata.json` and DQ scorecards to Cloudflare R2.

R2 is a versioned serving mirror, not the raw-data system of record. Raw snapshots, credentials and PHI must never be published. A failed gate must fail closed.

### Zone B — Online read-only serving

- Cloudflare R2: approved Gold artifacts and release metadata.
- DuckDB 2.0 LTS: read-only analytical access to approved Gold data.
- FastAPI + OpenAPI + slowapi: versioned, parameterized, read-only API.
- React 19 + Vite + TypeScript + Tailwind + shadcn/ui + Apache ECharts 6.1 + TanStack Query/Table.
- Hosting target: Vercel or Cloudflare Pages for frontend; FastAPI hosting choice to be finalized by P1 before deployment.
- No browser-visible secrets, R2 credentials, arbitrary SQL execution or mutation endpoints.

The local processing plane and public serving plane are independently deployable. The online hub must continue serving the latest approved Gold release even when the local workstation is offline.

## 3. Source scope and delivery waves

### Wave 1 — protected core

1. WHO GLASS-AMR and AMC (clinical surveillance and consumption remain separate indicators).
2. NCBI Pathogen Detection Isolates and MicroBIGG-E AMR findings.
3. CARD/ARO as a reference vocabulary/mapping source, not a surveillance denominator.
4. Spark Bronze/Silver/quarantine, MinIO/Iceberg, Great Expectations, dbt-duckdb Gold.
5. Separate clinical and genomic indicators, coverage, gene sharing and same-contig co-occurrence.
6. Confidence framework, non-forecasting anomaly review, R2 publication, API and analytical web hub.

### Wave 2 — after core data and serving gates

- Pydantic AI v2 explain-and-cite assistant with allowlisted read-only tools.
- Fixed 15–20 question evaluation set.
- MLflow registry/run tracking.
- Optional ARMD CC0/de-identified hospital benchmark, subject to licence, access and resource review. ARMD is not a prerequisite for Wave 1 and its hospital grain remains separate.

### Wave 3 — conditional extensions

- Kafka 4.4 KRaft event replay and Spark Structured Streaming.
- Airflow 3.4 orchestration.
- NCDC NARS-Net / MAHASAR PDF extraction, subject to licence and data feasibility.

Wave 3 is not allowed to block the core release.

## 4. Explicit exclusions

- Multi-year future resistance forecasting or future-outcome prediction.
- Wastewater raw reads or wastewater association pipeline.
- Streamlit/Plotly dashboard and PostgreSQL service.
- Live hospital EMR, patient-level PHI or identifiable patient records.
- Clinical diagnosis, treatment recommendations, antibiotic prescribing/dosing.
- Outbreak prediction or causal/transmission claims from co-occurrence.
- Genotype-to-phenotype prediction unless separately proposed, reviewed and approved.

Anomaly detection is in scope as a **historical review-priority signal**, not forecasting or outbreak prediction. XGBoost residual anomaly scoring is permitted only as a separately evaluated anomaly method.

## 5. Non-negotiable scientific invariants

1. **Clinical prevalence:** resistant isolates / tested isolates, preserving the WHO GLASS reporting grain and antimicrobial/specimen context.
2. **Genomic gene-hit frequency:** isolates with the relevant finding / eligible assembled isolates. The denominator includes eligible isolates with zero AMR findings; the eligibility rule must be frozen in the NCBI contract (including `asm_acc IS NOT NULL` where required).
3. **Hospital indicators:** independent hospital/site/ward/time grain; never blended into national clinical or genomic rates.
4. Never compare percentages without showing numerator, denominator, population, source, release and coverage.
5. Null means unavailable/not reported; zero means observed zero. Never coerce one into the other.
6. Unknown country, organism, antimicrobial or gene mappings are quarantined with reason and source lineage.
7. Cross-species gene sharing means observed shared gene presence; same-contig co-occurrence means observed contig-level co-location. Neither proves transmission or plasmid transfer.
8. Wilson 95% confidence intervals accompany eligible rate indicators. CLSI M39-aligned sample-size tiers are a project interpretation and must be documented with the exact rule and caveat; do not imply formal CLSI endorsement of an invented threshold.
9. Every anomaly carries method/version, eligible history, input grain, score, confidence/limitations and review reason. It is not an outbreak alert.
10. Synthetic fixtures are for interface/contract testing only and are never surveillance evidence.

## 6. Frozen technology baseline

| Layer | Decision |
|---|---|
| Runtime | Python 3.11.x, Temurin JDK 17, Node.js 22 LTS, uv |
| Compute | PySpark 3.5.7 |
| Lakehouse | MinIO, Apache Iceberg REST Catalog, Parquet |
| Data quality | JSON Schema, Great Expectations, pytest |
| Gold modelling | dbt-duckdb |
| Query/serving | DuckDB 2.0 LTS, FastAPI, OpenAPI, slowapi |
| Analytics | Wilson intervals, Median/MAD, CUSUM, Isolation Forest, regularized XGBoost residual anomaly scoring, TreeSHAP |
| Tracking | MLflow |
| Publication | Cloudflare R2 |
| Assistant | Pydantic AI v2; Ollama Qwen2.5-7B local/offline option; hosted LLM online option |
| Frontend | React 19, Vite, TypeScript, Tailwind, shadcn/ui, ECharts 6.1, TanStack |
| Optional | Kafka 4.4 KRaft, Airflow 3.4 |
| Delivery | Docker Compose, GitHub Actions |

Exact patch versions, compatible dependency pins and hosting provider must be validated in the environment lock before S0. A version written in this charter is a target baseline, not proof of runtime verification.

## 7. Frozen interfaces

- Source adapter output must conform to versioned Bronze/Silver contracts and update provenance manifest.
- Silver output includes canonical keys, original source values, mapping status, validation status and lineage.
- Quarantine includes source identifier, raw record reference, failure rule, reason, timestamp and contract version.
- Gold marts are separately versioned by analytical grain and expose numerator/denominator where applicable.
- Publish bridge accepts only a validated release directory and emits immutable release metadata.
- API reads only allowlisted Gold views and exposes data release/mode/provenance.
- Frontend consumes the API contract; it must not derive epidemiological metrics from raw fixtures.
- Assistant numeric answers must come from allowlisted Gold queries; explanatory definitions come from versioned knowledge sources.

Detailed field-level definitions are maintained in the contract schemas and `contract_index.md`. No workstream may invent a parallel schema.

## 8. Six workstreams and review pairs

| Workstream | Accountability | Review pair |
|---|---|---|
| P1 | Platform, environments, CI, Lakehouse infrastructure, publish bridge, API integration | P6 |
| P2 | WHO GLASS-AMR/AMC source profiling and clinical ingestion | P3 |
| P3 | NCBI Isolates, MicroBIGG-E, CARD/ARO and genomic ingestion | P2 |
| P4 | Bronze/Silver/quarantine, DQ, Iceberg and dbt Gold | P5 |
| P5 | Statistical confidence, anomaly methods, evaluation and MLflow | P4 |
| P6 | Web hub, API integration, assistant Wave 2, QA and demo | P1 |

The named team-member assignment and exact module ownership are recorded in `team_workstreams.md`; each owner must acknowledge their scope before S0.

## 9. Fixed cut order

If the schedule or machine capacity becomes constrained, defer in this order:

1. Airflow 3.4.
2. Kafka 4.4 / Structured Streaming.
3. NCDC/MAHASAR and optional ARMD.
4. Iceberg REST only if a documented technical blocker requires a reviewed fallback to MinIO Parquet; do not silently remove table-format guarantees.
5. Hosted/cloud LLM; retain deterministic mock and local Ollama option.

Do not cut provenance, denominator correctness, quarantine, contract validation, clinical/genomic grain separation or the core publish/read-only serving path.

## 10. Freeze acceptance gate

The architecture is frozen only when:
- P1–P6 approve this charter and the execution blueprint.
- Every source, Gold mart, API view and frontend page has an owner and consumer.
- Contract index and field-level schemas agree.
- Scope, dependencies, delivery gates and cut order are acknowledged.
- Day-0 readiness checklist is signed off.
- The repository has only the two agreed long-lived branches: `main` and `develop`.

A freeze is a planning baseline, not a claim that the platform is implemented, tested, deployed or scientifically validated.
