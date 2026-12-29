# Architecture Decision Log

This log records decisions that govern the frozen Phase 0 baseline. Any change to a frozen decision must follow the change protocol below.

| ID | Decision | Frozen position | Owner / reviewer | Status |
|---|---|---|---|---|
| ADR-001 | Deployment architecture | Local Lakehouse + independently deployable cloud read-only serving | P1 / P6 | Frozen |
| ADR-002 | Storage and table format | SeaweedFS (`weed mini`: S3 API `:8333` + Apache Iceberg REST `:8181`); Parquet portable format (replaces archived MinIO CE) | P1/P4 / P6/P5 | Frozen |
| ADR-003 | Processing | Batch-first PySpark 3.5.7; Kafka/Structured Streaming Wave 3 | P4 / P3 | Frozen |
| ADR-004 | Gold modelling | dbt-duckdb 1.11.1; separate-grain marts | P4 / P5 | Frozen |
| ADR-005 | Online query layer | DuckDB 2.0.1 LTS read-only over allowlisted Gold releases (`local` / `seaweedfs` / `hf://`) | P1 / P6 | Frozen |
| ADR-006 | API | FastAPI/OpenAPI/slowapi, versioned, parameterized, allowlisted read-only endpoints | P1 / P6 | Frozen |
| ADR-007 | Frontend | React 19/Vite/TypeScript/Tailwind/shadcn/ECharts 6.1/TanStack | P6 / P1 | Frozen |
| ADR-008 | Publication | Fail-closed `publish_gold.py` to Hugging Face Datasets (`hf://`, zero credit card, explicit allowlist + synthetic metadata block) | P1 / P4 | Frozen |
| ADR-009 | Clinical/genomic/hospital semantics | Separate denominators and Gold grains; never blended (WHO GLASS, ECDC EARS-Net, NCBI MicroBIGG-E) | P2/P3/P4 / P5 | Frozen |
| ADR-010 | Statistical layer | Wilson 95% intervals, internal CLSI M39-inspired confidence heuristics, historical reliability/reversal benchmark only | P5 / P4 | Frozen |
| ADR-011 | Assistant | Pydantic AI v2, finite read-only tool set, grounded numeric answers, Wave 2 | P6 / P1 | Frozen |
| ADR-012 | Optional orchestration/streaming | Kafka 4.4 and Airflow 3.4 gated to Wave 3; MLflow gated to Wave 2 | P1/P3/P4 | Frozen |
| ADR-013 | Hospital benchmark | ARMD optional Wave 2, licence/de-identification/capacity gated | P2 / P3 | Frozen |
| ADR-014 | National PDF bulletins | NCDC/MAHASAR conditional Wave 3 | P2 / P3 | Frozen |
| ADR-015 | Forecasting and wastewater | Explicitly excluded | All | Frozen |
| ADR-016 | Branch governance | Long-lived `main` and `develop`; contributor work via `feature/*` -> `develop` -> `main` | P1 / all | Frozen |

## Pending Wave 1 decisions

| Item | Decision required | Owner | Due gate |
|---|---|---|---|
| Source access and licence | Freeze exact WHO GLASS, ECDC EARS-Net, NCBI/BigQuery, CARD/ARO and WHONET releases in `docs/source_manifest.csv` | P2/P3 | W2 |
| Exact clinical grain & ISO-3 mapping | Confirm ISO-2 -> ISO-3 mapping version and quarantine unknown country/pathogen codes | P2/P4 | W2/W3 |
| Genomic denominator & co-occurrence | Confirm `asm_acc IS NOT NULL` zero-hit inclusion across all genomic marts and near-universal gene exclusion rule | P3/P4 | W3/W4 |
| Reversal benchmark specification | Freeze primary/secondary reversal labels, eligibility rules, and 6-baseline evaluation protocol prior to held-out inspection | P5 | W5 |
| Great Expectations & dbt Gold | Finalize GE checkpoints and all 7 `dbt-duckdb` SQL models + tests | P4 | W4 |
| Hosting & HF Dataset layout | Select public FastAPI host (Render/Fly/HF Space) and verify `hf://` release layout (`<repo>/v1/<table_name>.parquet`) | P1 | CP2 |

## Change protocol

Any change to a frozen decision must include the decision ID, rationale, alternatives, downstream contract impact, resource/schedule impact, owner, paired reviewer and approval date. Update this log and the relevant blueprint/traceability rows before changing implementation.
