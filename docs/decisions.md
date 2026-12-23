# Architecture Decision Log

This log records decisions that alter the frozen architecture. The Phase 0 charter is the current baseline; unresolved items are explicitly marked pending and must be closed before the affected implementation gate.

| ID | Decision | Frozen position | Owner / reviewer | Status |
|---|---|---|---|---|
| ADR-001 | Deployment architecture | Local Lakehouse + independently deployable cloud read-only serving | P1 / P6 | Frozen |
| ADR-002 | Storage and table format | MinIO + Iceberg REST Catalog; Parquet files | P1/P4 / P6/P5 | Frozen |
| ADR-003 | Processing | Batch-first PySpark 3.5.7; Kafka/Structured Streaming Wave 3 | P4 / P3 | Frozen |
| ADR-004 | Gold modelling | dbt-duckdb; separate-grain marts | P4 / P5 | Frozen |
| ADR-005 | Online query layer | DuckDB 2.0 LTS read-only over approved Gold releases | P1 / P6 | Frozen |
| ADR-006 | API | FastAPI/OpenAPI/slowapi, versioned, parameterized, allowlisted read-only endpoints | P1 / P6 | Frozen |
| ADR-007 | Frontend | React 19/Vite/TypeScript/Tailwind/shadcn/ECharts/TanStack | P6 / P1 | Frozen |
| ADR-008 | Publication | Fail-closed make publish-gold to Cloudflare R2 | P1 / P4 | Frozen |
| ADR-009 | Clinical/genomic/hospital semantics | Separate denominators and Gold grains; never blended | P2/P3/P4 / P5 | Frozen |
| ADR-010 | Statistical layer | Wilson 95% intervals, documented confidence tiers, historical anomaly review only | P5 / P4 | Frozen |
| ADR-011 | Assistant | Pydantic AI v2, finite read-only tool set, grounded numeric answers, Wave 2 | P6 / P1 | Frozen |
| ADR-012 | Optional orchestration/streaming | Kafka 4.4 and Airflow 3.4 gated to Wave 3 | P1/P3/P4 | Frozen |
| ADR-013 | Hospital benchmark | ARMD optional Wave 2, licence/de-identification/capacity gated | P2 / P3 | Frozen |
| ADR-014 | National PDF bulletins | NCDC/MAHASAR conditional Wave 3 | P2 / P3 | Frozen |
| ADR-015 | Forecasting and wastewater | Explicitly excluded | All | Frozen |
| ADR-016 | Branch governance | Exactly two long-lived remote branches: main and develop | P1 / all | Frozen |

## Pending decisions before implementation

| Item | Decision required | Owner | Due gate |
|---|---|---|---|
| Source access and licence | Confirm exact GLASS, NCBI/BigQuery and CARD/ARO releases, terms and acquisition path | P2/P3 | S1 |
| Exact GLASS clinical grain | Confirm AMR reporting dimensions and AMC units from selected releases | P2 | S0/S1 |
| Genomic denominator | Freeze eligibility filters, assembly criteria, deduplication unit and zero-hit inclusion | P3/P4 | S0 |
| Confidence tiers | Document exact CLSI M39-aligned interpretation, n thresholds and interval-width policy; avoid claiming a threshold not specified by source | P5 | S0 |
| Great Expectations suite | Agree checks, thresholds, checkpoint failure policy and scorecard fields | P4 | S0 |
| Hosting | Select FastAPI host and deployment constraints | P1 | CP2 |
| R2 release layout | Bucket/prefix, versioning, manifest format and rollback/retention | P1/P4 | CP1 |
| Team ownership | Confirm names, modules, reviewers and availability | Project lead | S0 |

## Change protocol

Any change to a frozen decision must include the decision ID, rationale, alternatives, downstream contract impact, resource/schedule impact, owner, paired reviewer and approval date. Update this log and the relevant blueprint/traceability rows before changing implementation.