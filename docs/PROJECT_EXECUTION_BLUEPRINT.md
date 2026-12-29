# Global AMR Data Hub — Project Execution Blueprint

**Purpose:** translate the frozen architecture into an implementation path the six-person team can execute without ambiguity.  
**Status:** Historical planning baseline. Phase 0 is frozen; Wave 1 implementation is active. This document describes target capabilities and must not override the current implementation status in the acceptance evidence.

## 1. Product definition

Deliver a reproducible, source-governed AMR Lakehouse that supports evidence-aware exploration of three distinct evidence classes:
- country-level clinical surveillance (WHO GLASS-AMR/AMC);
- assembled bacterial isolate and AMR gene findings (NCBI Isolates + MicroBIGG-E);
- optional hospital culture benchmark (ARMD, Wave 2).

CARD/ARO supplies reference vocabulary and mapping context. NCDC/MAHASAR is a conditional PDF adapter (Wave 3).

The product has two deployment zones: local workstation Lakehouse for ingestion/compute and cloud serving for approved Gold data. The public hub is descriptive and analytical; it is not a clinical decision support or outbreak prediction system.

## 2. User-facing capabilities (target, not current status)

| Capability | Target behaviour | Data dependency | Wave |
|---|---|---|---|
| Source catalogue | Source description, release, licence, cadence, coverage and implementation status | Source manifest + catalogue metadata | 1 |
| Coverage explorer | Country × year × source × organism coverage, with missingness explicit | Gold coverage mart | 1 |
| Clinical explorer | WHO GLASS trends with tested/resistant counts, interval, drug/specimen context | Clinical Gold mart | 1 |
| Genomic explorer | Gene-hit frequencies with eligible assembled-isolate denominator | Genomic Gold mart | 1 |
| Cross-species gene sharing | Gene presence across species/time, with non-causal caveat | Gene-sharing Gold mart | 1 |
| Same-contig co-occurrence | Co-location of AMR findings on contigs, no transfer inference | Contig Gold mart | 1 |
| Confidence and quality | Wilson interval, reliability tier, DQ score and coverage caveat | Gold metadata + DQ reports | 1 |
| Historical anomaly review | Review-priority signals, method/version and reason | Anomaly Gold mart | 1 |
| Provenance/export | Source release, checksum, query context and CSV/JSON/PNG export | Release metadata + API | 1 |
| Explain-and-cite assistant | Grounded definitions and exact Gold numeric answers, with refusal rules | Gold query tools + knowledge base | 2 |
| Hospital benchmark | Separate hospital/site/ward/time views | ARMD adapter, licence/access approval | 2 optional |
| Streaming replay | Replay simulated isolate events for pipeline demonstration | Kafka + Spark Structured Streaming | 3 conditional |
| India bulletin explorer | Extracted NCDC/MAHASAR data with page-level provenance | PDF source and licence approval | 3 conditional |

## 3. Data-to-product dependency chain

`Source inventory → acquisition → immutable raw snapshot → Bronze → canonical Silver → DQ/quarantine → Gold marts → statistical outputs → release validation → Hugging Face Datasets publication → DuckDB/API → frontend → assistant`

No downstream component may invent or infer an upstream dataset. Completed and pending capabilities are classified in `PHASE0_ACCEPTANCE_EVIDENCE.md`. A blocked upstream gate means the dependent view must display unavailable/not implemented, not synthetic evidence.

## 4. Workstream hand-offs

| Producer | Output / hand-off | Consumer | Acceptance evidence |
|---|---|---|---|
| P2 | GLASS AMR and AMC source inventory, raw manifest, Bronze/Silver records | P4 | Source release/licence/hash, contract pass, grain and units documented |
| P3 | NCBI isolates, MicroBIGG-E findings, CARD/ARO mapping tables | P4 | Query definition, extraction timestamp, eligible denominator, source IDs and mapping confidence |
| P4 | Bronze/Silver/Iceberg tables, quarantine, DQ scorecards, tested Gold marts | P5, P1, P6 | Schema, row reconciliation, dbt tests, DQ thresholds, release-ready artifact inventory |
| P5 | Wilson interval/confidence fields and anomaly review outputs | P4, P6 | Formula tests, eligibility policy, synthetic-shift tests, model card and non-forecasting caveat |
| P1 | Reproducible environment, SeaweedFS/Iceberg config, release publisher, API contract | P4, P6 | Clean startup, fail-closed publish gate, read-only API contract and security review |
| P6 | Frontend page/API contract, assistant evaluation plan, QA evidence | All | UI consumes API only; exact numeric parity; accessibility and clean-clone checklist |

## 5. Delivery gates and sequencing

Dates are relative to the agreed kickoff. Do not infer calendar dates until the team confirms Day 1.

| Gate | Target window | Required outcome | Exit criteria |
|---|---|---|---|
| S0 — Ready to build | Before Day 1 | Freeze and team alignment | Charter, contracts, owners, environment and repo policy approved |
| S1 — Source feasibility | Days 1–2 | Source access and representative slices | Licences, query/access paths, data profiles and extraction limits documented |
| CP1 — First vertical slice | Days 3–5 | One source through Silver to one Gold output | Provenance, denominator, DQ/quarantine, reproducible query |
| CP2 — Wave 1 data core | Days 6–10 | Both core sources and required Gold marts | GLASS + NCBI contracts; DQ/dbt pass; statistical outputs; release manifest |
| CP3 — Serving integration | Days 11–13 | Public read-only hub over approved release | Hugging Face `hf://` publish/read-through, API/React integration, security and clean-clone checks |
| Wave 2 gate | After CP3 | Assistant and optional ARMD | 15–20 question benchmark, grounded citations, refusal tests; ARMD licence/access approval |
| Wave 3 gate | Only if time/capacity remain | Kafka/Airflow/NCDC | Core release stable; independent resource and acceptance plan |
| v1.0 | Final delivery window | Release candidate, viva and handover | All mandatory DoD evidence and tagged release |

## 6. Definition of Done

A workstream is complete only when:
- its owner and paired reviewer approve the hand-off;
- the contract and grain are documented;
- provenance and DQ are preserved;
- automated tests cover valid, invalid, missing, duplicate and zero-denominator cases where applicable;
- outputs are reproducible from a clean clone using documented commands;
- no secret/raw source/PHI or large generated artifact is committed;
- downstream consumer confirms the interface;
- limitations and evidence are documented.

A green mock pipeline proves only that the mock path works. It does not prove real-source integration.

## 7. Risk register

| Risk | Impact | Day-0 mitigation / trigger |
|---|---|---|
| Source access/licence or query limits | Critical | P2/P3 profile sources and record fallback slices before committing to extraction volumes |
| Genomic denominator excludes zero-hit isolates | Critical | P3/P4 freeze eligible-isolate universe and left-join findings before aggregation |
| Clinical and genomic rates blended | Critical | Separate marts, explicit numerator/denominator, UI labelling and contract tests |
| Small sample volatility | High | Wilson interval and pre-agreed reliability tier; display n and coverage |
| Workstation memory pressure | High | 10 GB WSL cap, 3 GB Spark driver, modular Compose profiles, bounded data slices |
| Hugging Face release leaks raw/PHI or synthetic data | Critical | allowlisted release directory, manifest gate, fail-closed publisher, private test bucket first |
| API exposes arbitrary SQL or credentials | Critical | read-only parameterized views, no client secrets, restrictive CORS and rate limits |
| Assistant hallucinates numbers or prescribes | High | numeric answers from Gold query tools only; fixed eval and pre-tool refusal |
| Team contract drift | High | one contract index, owner/reviewer sign-off and controlled ADR changes |
| Optional work displaces core | High | fixed cut order; no Wave 2/3 work before core gates |

## 8. Day-0 deliverables

Before implementation begins, the repository must contain:
1. Frozen architecture charter.
2. Execution blueprint and relative milestones.
3. Requirements-to-components traceability.
4. Source catalogue and data-access feasibility owners.
5. Canonical contract index and data dictionary.
6. Architecture and data-flow diagrams.
7. Six-member workstream ownership and review pairs.
8. Environment and clean-clone runbook.
9. Branch, PR, CI and release policy.
10. Readiness checklist with explicit sign-off.

This blueprint is the planning baseline. It is not a claim that any planned pipeline or service is already built.
