<!--
  GLOBAL AMR DATA HUB
  Product vision + engineering entry point.
  Product capabilities below are roadmap intent unless explicitly marked implemented.
-->

<div align="center">

# GLOBAL AMR
### AMR Intelligence & Evidence Platform

**A unified workspace for exploring antimicrobial resistance evidence — from global surveillance signals to genomic context.**

[![Project](https://img.shields.io/badge/PROJECT-GLOBAL_AMR-0F766E?style=for-the-badge)](https://github.com/Er-Ishan-Srivastav/Global_AMR)
[![Stage](https://img.shields.io/badge/STAGE-PHASE_0_COMPLETE-2563EB?style=for-the-badge)](docs/PHASE0_ACCEPTANCE_EVIDENCE.md)
[![Build](https://img.shields.io/badge/BUILD-WAVE_1_ACTIVE-0D9488?style=for-the-badge)](docs/STAGE_ITERATION_LOG.md)
[![Governance](https://img.shields.io/badge/GOVERNANCE-PR--PROTECTED-15803D?style=for-the-badge)](docs/branch_workflow.md)

**Discover. Compare. Understand. Trace the evidence.**

[Team quickstart](docs/TEAM_QUICKSTART.md) · [Product vision](#the-product) · [Platform architecture](#a-look-inside-the-platform) · [Roadmap](#product-roadmap) · [Contribute](#build-with-us)

</div>

---

## The challenge

Antimicrobial resistance data is abundant, but fragmented. Surveillance datasets, antimicrobial consumption indicators, pathogen-isolate repositories and resistance reference catalogues describe different populations, geographies, time periods and laboratory contexts.

That fragmentation makes it difficult to explore the bigger picture without losing the details that make the evidence trustworthy.

## The product

**Global AMR is envisioned as a SaaS-style AMR intelligence workspace** that turns selected, trusted public datasets into an accessible, transparent and reproducible analytical experience.

It is designed for public-health researchers, epidemiology teams, microbiology and bioinformatics learners, data analysts, and institutions that need to explore published AMR evidence—not for automated clinical decision-making.

### The experience we're working toward

| Workspace | What users should be able to do |
|---|---|
| **AMR Overview** | Understand the current published evidence landscape, dataset coverage, release freshness and quality at a glance. |
| **Geographic Explorer** | Explore available country and regional evidence, compare coverage and inspect the source behind each observation. |
| **Resistance Trends** | Examine historical patterns by organism, antimicrobial, setting and period where source data supports comparison. |
| **Pathogen & Drug Explorer** | Move from organism to antimicrobial evidence with explicit tested and resistant counts, rates and confidence context. |
| **Genomic Intelligence** | Explore eligible isolate cohorts, AMR gene hits, reference mappings, gene sharing and same-contig co-occurrence as descriptive evidence. |
| **Antimicrobial Consumption** | Inspect AMC indicators as a distinct evidence domain, with their own units, population and denominators. |
| **Data Quality & Provenance** | Inspect source releases, coverage, validation results, quarantine summaries, lineage and methodology. |
| **Reports & Exports** | Generate reproducible, source-attributed extracts and summaries from approved analytical releases. |
| **Evidence Assistant** *(Wave 2)* | Ask questions in natural language and receive grounded explanations with citations to approved data and methodology. |

> **A coherent experience does not mean combining incomparable evidence.** Every view must preserve the source population, measurement grain, denominator and limitations.

*These are intended product capabilities, not claims that the modules are already implemented or deployed.*

## Product principles

- **Evidence before aesthetics.** Every chart and headline measure must be traceable to a published source and an approved data release.
- **Explore without losing context.** Filters and comparisons must retain the population, setting, period and denominator behind a result.
- **Make uncertainty visible.** Coverage gaps, missing values, confidence intervals and data-quality warnings are part of the product—not footnotes.
- **Separate what should not be combined.** Clinical AMR, AMC, genomic findings and optional hospital data remain distinct analytical domains.
- **Read-only by design.** The public serving plane exposes approved analytical data, not raw ingestion systems or arbitrary SQL.
- **Explain, don't prescribe.** The assistant is for evidence navigation and methodology explanation, never diagnosis, prescribing or dosing.

---

## A look inside the platform

The target experience is backed by a two-zone architecture with a controlled publication boundary.

```mermaid
flowchart TB
    subgraph INPUTS["01 · TRUSTED EVIDENCE SOURCES"]
      A["WHO GLASS-AMR / AMC + ECDC EARS-Net"]
      B["NCBI Isolates + MicroBIGG-E"]
      C["CARD / ARO reference data"]
    end

    subgraph LAKE["02 · ZONE A — LOCAL LAKEHOUSE"]
      D["Source adapters & contracts"]
      E["BRONZE · Immutable source snapshots"]
      F["SILVER · Canonical typed records"]
      G["QUARANTINE · Invalid / unmapped"]
      H["GOLD · Separate-grain analytical marts"]
      I["Quality gates · Statistics · Evaluation"]
      D --> E --> F --> H
      F --> G
      H --> I
    end

    subgraph RELEASE["03 · CONTROLLED RELEASE"]
      J["Fail-closed release validation"]
      K["Manifest · Metadata · DQ scorecards"]
      L[("Hugging Face Datasets · hf:// Approved Gold only")]
      J --> K --> L
    end

    subgraph SAAS["04 · ZONE B — ONLINE PRODUCT"]
      M["DuckDB · Read-only query layer"]
      N["FastAPI · Governed API"]
      O["AMR Intelligence Web Workspace"]
      P["Evidence Assistant · Wave 2"]
      M --> N --> O
      N --> P
    end

    INPUTS --> D
    H --> J
    L --> M

    classDef source fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    classDef lake fill:#dcfce7,stroke:#15803d,color:#14532d
    classDef release fill:#fef3c7,stroke:#d97706,color:#78350f
    classDef cloud fill:#ccfbf1,stroke:#0f766e,color:#134e4a
    class A,B,C source
    class D,E,F,G,H,I lake
    class J,K,L release
    class M,N,O,P cloud
```

### Zone A — The evidence factory

A local, resource-aware Lakehouse ingests and validates source data before producing analytical marts.

- **Processing:** PySpark 3.5.7
- **Object storage & catalog:** SeaweedFS (`weed mini`: S3 API `:8333` + Apache Iceberg REST `:8181`)
- **File format:** Parquet
- **Data quality:** Fail-closed contract + PyArrow/Pandera quality checks (Great Expectations checkpoints planned in Wave 1)
- **Transformations:** dbt-duckdb
- **Analytics:** DuckDB, statistical confidence and evaluated anomaly methods

### The release bridge — A deliberate trust boundary

The planned `make publish-gold` interface is fail-closed. It must publish only after applicable contract, data-quality, transformation and evaluation gates pass.

Approved release artifacts include Gold datasets, `source_manifest.csv`, `release_metadata.json` and data-quality scorecards. Raw and intermediate data, credentials, PHI and unapproved synthetic fixtures are not published.

### Zone B — The online intelligence workspace

A separately deployable, read-only serving plane is designed to power the web experience.

- **Storage access:** Hugging Face Datasets (`hf://`, zero credit card) or local Gold Parquet
- **Query engine:** DuckDB 2.0 LTS, read-only
- **API:** FastAPI, OpenAPI and slowapi
- **Frontend:** React 19, Vite, TypeScript, Tailwind and shadcn/ui
- **Visual analytics:** Apache ECharts 6.1
- **Client data layer:** TanStack Query and Table

### Evidence Assistant — Wave 2

A Pydantic AI v2 orchestration layer is planned around a finite set of allowlisted, read-only tools. Numerical answers must come from approved Gold queries; definitions and methodology must come from versioned knowledge sources. Responses should expose their citations and limitations.

---

## Wave 1 data acquisition — current execution

The solo implementation track is working on branch `demo`. The first acquisition target is a synchronized NCBI Pathogen Detection snapshot: assembly-backed isolate metadata plus AST observation rows, queried from the same ten taxonomic groups and labelled with the same snapshot date. The historical Phase 0 50K isolate snapshot remains immutable baseline evidence; it is not silently replaced.

See [NCBI synchronized extraction guide](docs/extraction_notes/ncbi_synchronized_extraction.md), [extractor](scripts/extract_ncbi_bigquery.py) and [optional extraction dependencies](requirements-extraction.txt). Raw files and metadata sidecars remain local under `data/raw/ncbi/`; only checksums, manifests, SQL/profiling notes and code belong in Git.

Acquisition order follows the Wave 1 playbook: NCBI AST, NCBI Isolates, BV-BRC AMR, WHO GLASS-AMR/AMC, ECDC EARS-Net, ICMR/NCDC reports, then access-controlled Vivli ATLAS when approved. MicroBIGG-E is a subsequent genomic enrichment step. Every source must pass provenance, integrity, schema, semantic and quality profiling before Bronze ingestion.

## Product roadmap

| Release wave | Product focus | Scope |
|---|---|---|
| **Wave 1 · Core platform** | Trustworthy evidence workspace | WHO GLASS-AMR/AMC, NCBI Isolates + MicroBIGG-E, CARD/ARO, Lakehouse, Gold marts, governed API and web hub |
| **Wave 2 · Intelligence** | Explainability and evaluation | Grounded assistant, MLflow tracking and optional CC0/de-identified ARMD hospital benchmark |
| **Wave 3 · Conditional scale** | Expanded ingestion and orchestration | Kafka 4.4 KRaft replay, Airflow 3.4 and NCDC/MAHASAR document ingestion, subject to feasibility |

The core product does not depend on optional waves. Forecasting, wastewater surveillance, patient-level EMR/PHI, diagnosis, prescribing, dosing and outbreak prediction are explicitly outside the current scope.

---

## Trust, methodology & scientific guardrails

The platform must never make a polished dashboard more confident than its underlying evidence.

1. **Separate analytical grains.** Clinical prevalence, AMC, genomic gene-hit frequency and hospital antibiograms are not interchangeable measures.
2. **Preserve the genomic denominator.** Gene-hit frequency uses all eligible assembled isolates, including eligible isolates with zero AMR findings.
3. **Distinguish null from zero.** Null means unavailable; zero means measured zero.
4. **Quarantine uncertain mappings.** Unknown or ambiguous mappings are surfaced for review, never silently guessed.
5. **Expose the calculation.** Published measures retain source/release, numerator, denominator, coverage and confidence context.
6. **Use defensible uncertainty.** Wilson 95% confidence intervals and documented confidence tiers are part of the analytical design.
7. **Avoid causal claims.** Gene sharing and same-contig co-occurrence are descriptive observations—not proof of transmission.
8. **Keep anomaly review in its lane.** Historical anomaly flags prioritize investigation; they are not forecasts or outbreak predictions.
9. **Label synthetic data.** Synthetic fixtures are for engineering tests only and never represent surveillance evidence.

---

## Built by six named team members

Global AMR is developed by a six-person team with named role ownership, explicit hand-offs and paired review. The assignments below are the current project operating allocation; each member is expected to acknowledge their responsibilities and agree on deliverables with the team.

| Team member | Project role | Workstream | Primary responsibility | Review partner |
|---|---|---|---|---|
| **Ishan Srivastav** | **Team Lead / Platform & Analytics** | P1 · Platform and integration | Architecture, lakehouse integration, repository governance, analytical integration and release coordination | Harshavardhan Tarachand Dhole |
| **Ankita Rajendra Hiwale** | **ML Engineer** | P5 · Statistics and ML | Statistical confidence, anomaly methodology, model evaluation and explainability | Ishan Srivastav |
| **Harshavardhan Tarachand Dhole** | **Full-stack Developer** | P6 · Product experience | React workspace, governed API integration, dashboards, provenance and user workflows | Kshitij Dhiraj Jaiswal |
| **Kshitij Dhiraj Jaiswal** | **QA & Reliability Engineer** | P4 · Data quality and reliability | Contract/regression testing, pipeline reliability, CI evidence and acceptance testing | Rutik Bhupal Dhere |
| **Rutik Bhupal Dhere** | **Data Engineer – Batch** | P2 · Clinical surveillance sources | WHO GLASS-AMR / AMC and ECDC EARS-Net ingestion, batch transformations, mappings and data quality | Siddhi Sandip Patil |
| **Siddhi Sandip Patil** | **Data Engineer – Streaming** | P3 · Genomic and reference sources | NCBI isolate integration, genomic mappings and conditional streaming/replay foundations | Rutik Bhupal Dhere |

### Workstream boundaries

| Workstream | Scope |
|---|---|
| **P1 · Platform and integration** | Runtime/configuration, Compose, SeaweedFS + Iceberg baseline, CI, release bridge, governed API foundation and cross-workstream integration. |
| **P2 · Clinical surveillance** | WHO GLASS-AMR/AMC and ECDC EARS-Net source profiling, acquisition, mappings, contracts and provenance. |
| **P3 · Genomic and reference data** | NCBI Isolates, MicroBIGG-E, CARD/ARO feasibility, genomic denominators and mapping contracts. |
| **P4 · Data quality and reliability** | Contract/regression tests, validation evidence, failure handling, clean-clone verification and acceptance testing. |
| **P5 · Statistics and ML** | Wilson intervals, confidence tiers, robust baselines, CUSUM/anomaly evaluation and explainability. |
| **P6 · Product experience** | React/ECharts/TanStack workspace, governed API integration, provenance/export and user workflows. |

**Review pairs:** P2 ↔ P3 for source semantics and mappings; P4 ↔ P5 for data-quality and analytical contracts; P1 ↔ P6 for API, release and user-experience integration.

See the [team workstream register](docs/team_workstreams.md) for detailed ownership, expected outputs, M1 topic definitions, delivery boundaries and acceptance evidence.

---

## Project status · Where we are today

<div align="center">

| Milestone | Verification level | State |
|---|---|---|
| Proposal, scope & scientific guardrails | Documented | Complete |
| Python 3.11.18 + JDK 17 + Node 22 CI & branch rulesets | CI-verified | Complete |
| SeaweedFS loopback + 3-role least-privilege IAM + fail-closed publisher | CI & locally verified | Complete |
| Live Gate G2: PySpark 3.5 -> SeaweedFS Iceberg v2 commit & restart persistence | Locally verified | Complete |
| WHO GLASS, ECDC EARS-Net & NCBI adapters + 50k NCBI Silver audit | Unit-tested & local slice | Phase 0 Complete |
| Full real-source manifests, 7 dbt Gold SQL models, GE checkpoints & P5 reversal benchmark | Wave 1 backlog | **In Progress** |
| Live Hugging Face Gold upload, governed frontend integration & public deployment | Pre-production | **Upcoming** |

</div>

**Current stage: Phase 0 Complete — Wave 1 Implementation Active (not production-deployed).** See [Phase 0 Acceptance Evidence](docs/PHASE0_ACCEPTANCE_EVIDENCE.md) and the [Serving & API Contract](docs/serving_contract.md) for the exact boundary between verified Phase 0 infrastructure and remaining Wave 1 / pre-production deliverables.

## Repository-wide context for contributors and AI agents

The README is the project entry point, not the complete specification. Before proposing or implementing changes, contributors and AI coding agents must inspect the relevant repository context rather than relying on this page alone.

Minimum context-reading sequence:

1. Read this README for product intent, architecture overview, status and scientific guardrails.
2. Read [Project Execution Blueprint](docs/PROJECT_EXECUTION_BLUEPRINT.md), [Phase 0 Architecture Freeze](docs/PHASE0_ARCHITECTURE_FREEZE.md) and [Phase 0 Acceptance Evidence](docs/PHASE0_ACCEPTANCE_EVIDENCE.md) before changing architecture or claiming implementation status.
3. Read [Team Workstreams and M1 Topic Lock](docs/team_workstreams.md), [P1–P6 Task Board](docs/P1_P6_TASK_BOARD.md) and [Team Quickstart](docs/TEAM_QUICKSTART.md) before assigning work or changing team-owned modules.
4. Inspect the relevant contracts, schemas, source adapters, tests, CI workflows and implementation files before modifying data behavior.
5. Follow [Branch Workflow](docs/branch_workflow.md), contribution guidance, CODEOWNERS and active repository rulesets for all changes.

**AI-agent operating rules**
- Treat the repository's code, contracts, tests and accepted architecture documents as the source of truth; do not infer implementation from roadmap language.
- Distinguish implemented, locally verified, CI-verified, planned and production-deployed capabilities.
- Preserve source provenance, data grain, numerator/denominator semantics, null-versus-zero distinctions and scientific limitations.
- Do not silently change frozen architecture, schemas, public interfaces or branch governance. Propose material changes with rationale and review.
- Never claim a test, benchmark, ingestion, publication, deployment or human review passed unless repository evidence verifies it.
- Keep clinical phenotype, genomic gene detection and antimicrobial consumption analytically distinct. Do not introduce diagnosis, prescribing, causal transmission or unsupported outbreak-prediction claims.
- Prefer free/open-source, locally deployable components; identify unavoidable costs before introducing paid dependencies or services.
- Make focused changes, add/update tests and documentation, and report exact files changed, commands run, results and remaining limitations.

## Build with us

### First, understand the system

- [Phase 0 Architecture Freeze](docs/PHASE0_ARCHITECTURE_FREEZE.md)
- [Phase 0 Acceptance Evidence](docs/PHASE0_ACCEPTANCE_EVIDENCE.md) · [Serving & API Contract](docs/serving_contract.md)
- [Project Execution Blueprint](docs/PROJECT_EXECUTION_BLUEPRINT.md)
- [Requirements Traceability](docs/REQUIREMENTS_TRACEABILITY.md)
- [Architecture overview](docs/architecture.md) · [Architecture diagram source](docs/architecture_diagram.md)
- [Contract index](docs/contract_index.md) · [Data dictionary](docs/data_dictionary.md)
- [Source feasibility register](docs/SOURCE_FEASIBILITY_REGISTER.md)
- [P1–P6 task board](docs/P1_P6_TASK_BOARD.md) · [Team workstreams](docs/team_workstreams.md)
- [Team Quickstart (P1–P6 onboarding)](docs/TEAM_QUICKSTART.md) · [Day-0 readiness](docs/day0_readiness.md) · [Branch workflow](docs/branch_workflow.md)

### Contribution flow

```text
feature/<contributor>
       │
       ▼
 Pull Request → develop
       │          │
       │     Review + required CI
       │          │
       └──────────▼
             main
       Approved release baseline
```

- `main` — approved release baseline.
- `develop` — shared integration branch.
- `feature/*` — isolated contributor work.

Direct commits to `main` and `develop` are not part of the workflow. Pull requests, required status checks and resolved conversations are enforced through repository rulesets. **Audit qualification (2026-12-29):** active rulesets currently require zero human approvals; the documented one-human-approval policy is not enforced until an administrator updates and verifies both rulesets. Read the [contribution workflow](docs/branch_workflow.md) before starting.

---

<div align="center">

## The ambition is global. The evidence must stay grounded.

**Global AMR — AMR Intelligence & Evidence Platform**

*Making antimicrobial resistance evidence easier to explore, compare and trust.*

**One platform · Distinct evidence · Transparent methodology**

<sub>Built collaboratively. Designed responsibly. Engineered for reproducibility.</sub>

</div>
