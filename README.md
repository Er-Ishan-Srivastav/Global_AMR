# Global AMR Data Hub
<p align="center">
  <strong>Building an evidence-aware, open data foundation for antimicrobial resistance.</strong><br/>
  <em>From trusted public surveillance data to transparent, reproducible insights.</em>
</p>

<p align="center">
  <a href="https://github.com/Er-Ishan-Srivastav/Global_AMR"><img src="https://img.shields.io/badge/project-Global%20AMR-0f766e?style=for-the-badge" alt="Global AMR"/></a>
  <img src="https://img.shields.io/badge/phase-Architecture%20Freeze-2563eb?style=for-the-badge" alt="Architecture Freeze"/>
  <img src="https://img.shields.io/badge/status-Preparing%20for%20implementation-f59e0b?style=for-the-badge" alt="Preparing for implementation"/>
  <img src="https://img.shields.io/badge/license-TBD-lightgrey?style=for-the-badge" alt="License to be determined"/>
</p>

---

## The mission

Antimicrobial resistance (AMR) is a complex global challenge. Its data is distributed across surveillance programmes, pathogen-isolate repositories and reference knowledge bases—each with different populations, methods and denominators.

**Global AMR Data Hub** is a six-member Big Data Engineering initiative to build a reproducible data platform that brings selected public AMR evidence into a coherent, carefully governed analytical experience—without erasing the context that makes each dataset meaningful.

Our goal is not simply to aggregate data. It is to make the provenance, quality, limitations and meaning of every published measure visible.

> **One platform. Distinct evidence. Transparent methodology.**

## Project status

| Milestone | Status |
|---|---|
| Proposal and scope review | Complete |
| Phase 0 architecture freeze | Complete |
| Data contracts and scientific guardrails | Documented |
| Repository governance and contributor workflow | Configured |
| Implementation and source ingestion | Upcoming |
| Validated Gold releases and public hub | Planned |

**Current phase:** Day 0 — architecture and project-readiness freeze. Existing scaffolds, API/UI shells and synthetic fixtures are bootstrap/reference assets; they are not accepted end-to-end capabilities or surveillance evidence.

## What we're building

The platform is organized into two independently deployable zones connected by a controlled release boundary.

| Zone | Purpose | Core technologies |
|---|---|---|
| **A — Local Lakehouse** | Ingest, validate, standardize and model source data | PySpark, MinIO, Apache Iceberg, Parquet, Great Expectations, dbt-duckdb |
| **Release bridge** | Publish only validated analytical artifacts with provenance and quality metadata | Fail-closed `make publish-gold`, Cloudflare R2 |
| **B — Cloud serving** | Serve read-only, documented analytical views and a public web experience | DuckDB, FastAPI, React, TypeScript, Vite, ECharts |

### Data lifecycle

```text
Public AMR sources
       |
       v
  Source adapters
       |
       v
  BRONZE — immutable source-aligned records
       |
       v
  SILVER — canonical records + quarantine
       |
       v
  GOLD — separate-grain analytical marts
       |
       v
  Validated release + manifest + DQ scorecards
       |
       v
  Cloud object storage → read-only API → web hub
```

A Wave 2 assistant is planned to explain and cite information from approved Gold data and versioned methodology documents. It will use finite, allowlisted, read-only tools.

## Data roadmap

- **Wave 1 — Core evidence:** WHO GLASS-AMR/AMC, NCBI Pathogen Detection Isolates and MicroBIGG-E, and CARD/ARO reference mappings.
- **Wave 2 — Explainability and evaluation:** grounded explain-and-cite assistant, MLflow tracking, and an optional CC0/de-identified hospital benchmark where feasibility permits.
- **Wave 3 — Conditional extensions:** Kafka replay, Airflow orchestration, and NCDC/MAHASAR document ingestion, subject to source access and project capacity.

The roadmap is staged: optional waves do not delay or silently expand the core deliverable.

## Scientific and data-governance commitments

These are platform invariants—not optional presentation choices.

- **Keep evidence populations separate.** Clinical, antimicrobial-consumption, genomic and hospital measures are not blended into incompatible denominators.
- **Make denominators explicit.** Genomic gene-hit frequency uses the eligible assembled-isolate universe, including eligible isolates with zero AMR findings.
- **Preserve missingness.** Null means unavailable; zero means measured zero.
- **Quarantine uncertainty.** Unknown or ambiguous mappings are not silently guessed.
- **Expose provenance.** Published measures retain source/release, numerator, denominator, coverage and confidence context.
- **Avoid causal overclaiming.** Gene sharing or same-contig co-occurrence is not proof of transmission.
- **Keep synthetic data labelled.** Synthetic fixtures support engineering tests; they are never surveillance evidence.

### Explicitly out of scope

No patient-level EMR/PHI, clinical diagnosis or prescribing, outbreak prediction, wastewater surveillance, or resistance forecasting in the current scope. Anomaly detection, if implemented, is historical review-priority analysis—not forecasting.

## Team and workstreams

Six coordinated workstreams (P1–P6) structure delivery. Pair review is part of the engineering workflow.

| Workstream | Focus | Review partner |
|---|---|---|
| **P1** | Platform, Lakehouse infrastructure, CI, release bridge and API | P6 |
| **P2** | WHO GLASS clinical/AMC and optional hospital/national adapters | P3 |
| **P3** | NCBI Isolates, MicroBIGG-E, CARD/ARO and conditional event replay | P2 |
| **P4** | Bronze/Silver/Quarantine, data quality and dbt Gold marts | P5 |
| **P5** | Statistical confidence, anomaly review, evaluation and MLflow | P4 |
| **P6** | Web hub, Wave 2 assistant, integration QA and demonstration | P1 |

## Getting oriented

Before making implementation changes, use these project documents as the source of truth:

1. [Phase 0 Architecture Freeze](docs/PHASE0_ARCHITECTURE_FREEZE.md)
2. [Project Execution Blueprint](docs/PROJECT_EXECUTION_BLUEPRINT.md)
3. [Requirements Traceability](docs/REQUIREMENTS_TRACEABILITY.md)
4. [Architecture overview](docs/architecture.md) · [Architecture diagram source](docs/architecture_diagram.md)
5. [Contract index](docs/contract_index.md) · [Data dictionary](docs/data_dictionary.md)
6. [Team workstreams](docs/team_workstreams.md) · [P1–P6 task board](docs/P1_P6_TASK_BOARD.md)
7. [Day-0 readiness](docs/day0_readiness.md) · [Source feasibility register](docs/SOURCE_FEASIBILITY_REGISTER.md)
8. [Branch and contribution workflow](docs/branch_workflow.md)

## Development workflow

The two long-lived branches are:

- `main` — approved release baseline.
- `develop` — shared integration branch.

Contributors work in their assigned `feature/*` branches and open pull requests into `develop`. Reviewed and validated changes are promoted from `develop` to `main`. Branch rulesets enforce pull-request review, required checks, conversation resolution and protection against force-pushes/deletion.

Please read the [branch workflow](docs/branch_workflow.md) before contributing. Do not commit directly to `main` or `develop`.

## A note on responsible interpretation

This project is an engineering and public-health data initiative. It is intended to support transparent exploration of published evidence—not to replace clinical judgement, laboratory standards, public-health authorities or source-provider documentation.

---

<p align="center">
  <strong>Global AMR Data Hub</strong><br/>
  <em>Turning fragmented AMR data into transparent, reproducible evidence.</em><br/><br/>
  <sub>Architecture first. Evidence always. Build together.</sub>
</p>
