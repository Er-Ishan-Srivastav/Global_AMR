# Requirements Traceability Matrix

This matrix links the approved project proposal to architecture components, owners, dependencies and acceptance evidence. It is a planning control; status is **planned** unless explicitly marked as an existing bootstrap/reference asset.

| ID | Requirement / outcome | Architecture component | Owner | Dependency | Acceptance evidence | Wave |
|---|---|---|---|---|---|---|
| R01 | Immutable WHO GLASS-AMR/AMC acquisition | P2 source adapter + manifest | P2 | Source licence/access | Source snapshot hash, release, retrieval date, row count, contract pass | 1 |
| R02 | NCBI Isolates + MicroBIGG-E acquisition | P3 source adapter | P3 | NCBI/BigQuery access | Reproducible query, extraction metadata, isolate/finding reconciliation | 1 |
| R03 | CARD/ARO controlled reference mapping | P3 reference dimension | P3 | CARD/ARO release/licence | Versioned mapping table, mapping provenance/confidence | 1 |
| R04 | Canonical country/organism/drug/time dimensions | Silver mapping layer | P2/P3/P4 | Source profiles | Mapping coverage, unknowns quarantined, original values retained | 1 |
| R05 | Bronze/Silver/Quarantine medallion | Spark + MinIO/Iceberg | P4 | R01–R04, P1 infra | Re-runnable jobs, schema checks, quarantine ledger and reconciliation | 1 |
| R06 | Great Expectations quality gates | DQ suite | P4 | R05 contracts | Checkpoint results, thresholds, DQ scorecard and fail policy | 1 |
| R07 | Clinical Gold mart | dbt-duckdb | P4 | R05, R06 | GLASS grain, resistant/tested counts, null/zero rules, dbt tests | 1 |
| R08 | Genomic Gold mart | dbt-duckdb | P4 | R02, R03, R05 | Eligible assembled isolate denominator incl. zero-hit isolates; left-join proof | 1 |
| R09 | Gene-sharing mart | dbt-duckdb/Spark | P4 | R08 | Species/gene/time definition; non-causal caveat | 1 |
| R10 | Same-contig co-occurrence mart | dbt-duckdb/Spark | P4 | R02, R08 | Stable isolate/contig/gene keys; no transfer claim | 1 |
| R11 | Source coverage mart | dbt-duckdb | P4 | R01, R02, R05 | Country/source/year/organism completeness and missingness | 1 |
| R12 | Wilson 95% intervals and confidence tier | Statistical library | P5 | R07, R08 | Formula/unit tests, denominator and tier rationale | 1 |
| R13 | Historical anomaly review | Statistical/ML pipeline | P5 | Gold history, coverage and eligibility | Median/MAD + CUSUM baseline; extensions evaluated with synthetic-shift tests, model card and SHAP explanation | 1 |
| R14 | Validated Gold release publication | P1 release bridge | P1 | R06–R13 | Fail-closed release checks, manifest, DQ scorecard, R2 version and checksum | 1 |
| R15 | Read-only Gold query API | DuckDB + FastAPI | P1 | R14 | OpenAPI contract, allowlisted queries, auth/rate/CORS/security review | 1 |
| R16 | Public analytical web hub | React + ECharts | P6 | R15 | Page-to-API map, responsive views, filters, URL state, exports, accessibility | 1 |
| R17 | Grounded explain-and-cite assistant | Pydantic AI + read-only tools | P6 | R15, knowledge corpus, R16 context | 15–20 question benchmark, citation support, numeric exactness and refusal tests | 2 |
| R18 | MLflow experiment/model tracking | MLflow | P5 | R13 | Reproducible run metadata, artifacts and model cards | 2 |
| R19 | Optional ARMD hospital benchmark | P2 adapter + separate Gold mart | P2 | Licence/access and capacity gate | CC0/de-identification verified; hospital grain separate | 2 optional |
| R20 | Kafka event replay | Kafka + simulator + Spark streaming | P3/P4 | CP2 stable | Replay idempotency, offsets, schema and checkpoint tests | 3 conditional |
| R21 | Airflow orchestration | Airflow DAGs | P1/P4 | CP2 stable | DAG dependency/retry/backfill and local resource test | 3 conditional |
| R22 | NCDC/MAHASAR bulletin parsing | PDF adapter | P2 | Licence, source access and extraction feasibility | Page/table provenance, human validation and reconciliation | 3 conditional |
| R23 | Governance and reproducibility | manifests, contracts, CI, runbooks | P1 + all | All workstreams | Clean clone, reproducible release and signed hand-offs | All |

## Requirement exclusions

The following are intentionally not traceable to implementation stories: future resistance forecasting, wastewater association/raw reads, clinical diagnosis, prescribing/dosing, outbreak prediction, patient-level EMR/PHI integration, and mandatory PostgreSQL/Streamlit infrastructure.

## Status vocabulary

- **Planned:** approved target, not implemented.
- **Bootstrap:** scaffold, config, fixture or interface exists; not end-to-end capability.
- **In progress:** owner has started an approved implementation story.
- **Verified:** acceptance evidence exists and reviewer has approved.
- **Deferred / cut:** explicitly moved out of the current delivery wave.

Do not use “complete” for a bootstrap asset.
