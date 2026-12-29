# Team Roles, Workstreams and M1 Topic Lock

This document records the six-person Global AMR team, its operational role allocation, workstream boundaries, review pairs and the three problem topics used for the M1 team-and-topic submission.

**Status:** role allocation is the current proposed operating assignment. Each member must acknowledge their ownership and confirm availability; a role assignment is not evidence that its deliverables are already complete.

## 1. Named team and role allocation

| Team member | Project role | Primary accountability | Expected outputs |
|---|---|---|---|
| **Ishan Srivastav** | **Team Lead / Platform & Analytics** | Technical direction, architecture, integration coordination, repository governance, analytical model integration and release readiness | Architecture decisions, source/contract coordination, integrated Gold analytics, release evidence and team sign-off coordination |
| **Ankita Rajendra Hiwale** | **ML Engineer** | Statistical methods, confidence measures, anomaly methodology, model evaluation and explainability | Metric definitions, anomaly baselines, evaluation protocol, benchmark results and limitations |
| **Harshavardhan Tarachand Dhole** | **Full-stack Developer** | User-facing workspace, governed API integration, dashboards and product workflows | React application views, API-connected explorer workflows, provenance/coverage presentation and UI tests |
| **Kshitij Dhiraj Jaiswal** | **QA & Reliability Engineer** | Automated testing, contract verification, pipeline reliability, regression testing and acceptance evidence | Test suites, CI evidence, failure-mode checks, clean-clone verification and acceptance reports |
| **Rutik Bhupal Dhere** | **Data Engineer – Batch** | Clinical surveillance source ingestion, batch processing, data contracts, Bronze/Silver transformations and data quality | WHO GLASS-AMR / EARS-Net source adapters, source mappings, validated batch datasets and quality reports |
| **Siddhi Sandip Patil** | **Data Engineer – Streaming** | Genomic source ingestion, isolate/event data integration, ingestion interfaces and streaming/replay foundations when approved | NCBI isolate integration, genomic source mappings, reproducible ingestion outputs and documented replay design |

## 2. Workstream ownership and review pairs

| Workstream | Accountable owner | Scope | Reviewer / integration partner |
|---|---|---|---|
| P1 · Platform and integration | Ishan Srivastav | Runtime/configuration, Compose, SeaweedFS + Iceberg baseline, CI, release bridge, governed API foundation and cross-workstream integration | Harshavardhan Tarachand Dhole |
| P2 · Clinical surveillance sources | Rutik Bhupal Dhere | WHO GLASS-AMR/AMC and ECDC EARS-Net profiling, acquisition, mappings, source contracts and provenance | Siddhi Sandip Patil |
| P3 · Genomic and reference sources | Siddhi Sandip Patil | NCBI Isolates, MicroBIGG-E, CARD/ARO feasibility, genomic denominator and mapping contracts | Rutik Bhupal Dhere |
| P4 · Data quality and reliability | Kshitij Dhiraj Jaiswal | Contract/regression tests, validation evidence, pipeline failure handling, clean-clone and acceptance testing; coordinate with batch owner on quality gates | Rutik Bhupal Dhere |
| P5 · Statistics and ML | Ankita Rajendra Hiwale | Wilson intervals, confidence tiers, robust baselines, CUSUM/anomaly evaluation and explainability | Ishan Srivastav |
| P6 · Product experience | Harshavardhan Tarachand Dhole | React/ECharts/TanStack workspace, governed API integration, provenance/export and user-flow implementation | Kshitij Dhiraj Jaiswal |

**Cross-workstream review pairs**
- Clinical ↔ genomic: source dimensions, taxonomy, organism/drug mappings, country metadata and analytical grain.
- Batch/data quality ↔ analytics: numerator/denominator semantics, null handling, Gold features, confidence and anomaly eligibility.
- Platform ↔ product: API contracts, release publication, UI integration, deployment and end-to-end demonstration.

## 3. M1 — Three problem topics

The following are the three problem topics used in the M1 problem-understanding submission. They are distinct analytical problem areas within one integrated platform; they must not be presented as three formally allotted topics unless confirmed by the course/faculty.

### Topic 1 — Clinical antimicrobial-resistance surveillance

- **Real users:** Epidemiologists, microbiologists, public-health researchers and national surveillance teams.
- **Pain point:** Clinical AMR surveillance evidence is distributed across sources such as WHO GLASS-AMR and ECDC EARS-Net. Country coverage, reporting periods, organisms, antimicrobials and denominators vary, making comparisons difficult and potentially misleading.
- **What the system computes:** Standardized resistance proportions from available tested/resistant counts, historical trend changes, reporting coverage and uncertainty intervals where the required numerator and denominator exist.
- **Model/analytical output:** Descriptive trend analysis and anomaly flags for unusual historical changes, with sample-size and coverage context. It does not predict outbreaks or recommend treatment.

### Topic 2 — Genomic antimicrobial-resistance evidence

- **Real users:** Genomic epidemiologists, microbiologists, bioinformatics researchers and AMR surveillance teams.
- **Pain point:** Isolate-level genomic evidence and AMR gene annotations are evolving, technically complex and difficult to summarize consistently. A detected resistance gene is not equivalent to a measured resistant clinical phenotype.
- **What the system computes:** Eligible isolate counts, gene-hit frequencies using the eligible-isolate denominator, organism-level summaries, reference mappings and descriptive co-occurrence indicators, retaining accession and database-version provenance where available.
- **Model/analytical output:** Descriptive genomic summaries and quality-controlled patterns. Co-occurrence is not proof of transmission, causation or clinical resistance.

### Topic 3 — AMR trend and anomaly intelligence

- **Real users:** Epidemiologists, surveillance analysts, public-health research teams and institutions monitoring historical AMR indicators.
- **Pain point:** Unusual changes in surveillance indicators can be obscured by incomplete coverage, small samples, missing metadata, changes in reporting and inconsistent historical comparability.
- **What the system computes:** Comparable historical series, baseline deviations, trend deltas, sample-size/coverage checks and statistical uncertainty where data support them.
- **Model output:** Anomaly scores or flags to prioritize human investigation. Any forecast is conditional on a separate data-eligibility and back-testing gate; an anomaly is not an outbreak prediction or clinical alert.

## 4. Delivery boundaries and acceptance

- **Wave 1 priority:** real-source clinical and genomic ingestion foundations, Bronze/Silver processing, separate-grain Gold marts, data-quality controls, statistical summaries, governed read-only serving and the core web workspace.
- **Conditional/later scope:** Kafka event replay/streaming extensions, Airflow orchestration, MLflow registry and the grounded assistant are later-wave or conditional capabilities; do not describe them as completed Wave 1 functionality.
- **Evidence required for Done:** merged code or approved documentation, reproducible command/run evidence, relevant tests passing, source/release provenance recorded and known limitations documented.
- **Scientific guardrails:** keep clinical phenotype, genomic gene detection and antimicrobial consumption as distinct analytical domains; preserve denominators; distinguish null from zero; report coverage; do not make diagnostic, prescribing, causal-transmission or outbreak-prediction claims.
- **Member acknowledgement:** each person confirms the role, owned modules, upstream dependency, output contract, downstream consumer, reviewer, acceptance evidence and expected hand-off. Adjust assignments only after team agreement.

## 5. Delivery and review cadence

1. Work is developed on individual `feature/*` branches and proposed to `develop` through pull requests.
2. Each pull request identifies the owner, reviewer, changed contracts, tests run and evidence.
3. Integration is promoted from `develop` to `main` through the repository's release process.
4. The team reviews progress, blockers and hand-offs regularly; no task is marked Done solely because a skeleton or research note exists.

**Project positioning:** Global AMR is a research-oriented Big Data Engineering and surveillance analytics prototype. Its contribution is reliable integration, standardization, traceability, quality assessment and cautious interpretation of heterogeneous public AMR evidence—not clinical decision support or outbreak prediction.
