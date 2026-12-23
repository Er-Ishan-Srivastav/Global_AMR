# Repository implementation audit — 2026-12-23

## Audit baseline

- Target: *Unified AMR Data Hub: Evidence-Aware Integration of Clinical, Genomic, and Hospital Surveillance Data*, revised December 2026.
- Audited source branch: `develop`.
- Remediation branch: `audit/amr-stagnation-remediation`.
- A package, directory, endpoint, schema, diagram or placeholder is not proof of an implemented component.

## Component status and stagnation findings

| Component | Evidence in repository | Required remediation |
|---|---|---|
| WHO GLASS ingestion | `src/amr_platform/ingestion/glass.py` is a stub raising `NotImplementedError`. | Implement against verified GLASS export format; preserve release, grain and tested/resistant counts. |
| NCBI ingestion | `src/amr_platform/ingestion/ncbi.py` contains stubs. | Extract Isolates and MicroBIGG-E AMR findings; denominator must come from all eligible assembled isolates (`asm_acc IS NOT NULL`), including zero-hit isolates. |
| CARD/ARO lookup | Reference data loader is not evidenced. | Add versioned ontology mapping with source release and mapping confidence. |
| Bronze/Silver/Gold | Transform modules are placeholders. | Implement Spark 3.5 writes to MinIO/Iceberg, canonical dimensions, quarantine routing and separate-grain marts. |
| Data quality | `quality/checks.py` is a placeholder. README mentions Pandera while proposal calls for Great Expectations. | Standardize on the proposal's Great Expectations gates, or record a formal decision to substitute. |
| Gold/dbt | dbt configuration/descriptions exist but there are no SQL Gold models. | Implement tested dbt-duckdb SQL models and lineage. |
| Statistical confidence | No implemented Wilson interval or CLSI M39 confidence tier engine is evidenced. | Add numerator/denominator validation, Wilson 95% CIs and the proposal's n<30 / 30–59 / >=60 tiers. |
| Anomaly analytics | `analytics/metrics.py` and `ml/anomaly.py` are stubs. | Implement Median/MAD + CUSUM first; then eligible Isolation Forest and regularized XGBoost residual + TreeSHAP, with synthetic-shift tests. |
| Cloud publication | Publisher prepares inventory and uploads R2 objects, but does not yet provide a fully verified release workflow/read-through. | Require approved Gold release marker, validated dbt/tests and immutable release prefix; include DQ scorecards and provenance. |
| Cloud/API query | API queries a local generated feature CSV and fixed mock JSONL. No R2 Gold read-through is evidenced. | Introduce a storage reader abstraction and never label fixtures as live data. |
| Assistant | Assistant is deterministic mock mode; no live Gold query tools, RAG index or LLM execution. | Wave 2 only: allowlisted read-only query tools, documentation retrieval, exact evidence citations and 15–20 question evaluation. |
| Frontend | One generic chart and explorer. Same generated fixture was used to manufacture both GLASS- and NCBI-shaped records. | Expose status clearly; implement coverage, gene-sharing, contig co-occurrence, anomaly review, catalog and provenance views against real Gold endpoints. |
| Documentation/contracts | Contract index advertises forecast and wastewater; both are excluded by the revised project scope. | Remove from active contracts/UI/docs and align claims with actual implementation. |
| Optional infrastructure | Kafka/Airflow are scaffolds / optional profiles, not core deliverables. | Keep conditional and do not let these block Wave 1. |

## Critical semantic defects

1. `/v1/indicators?source=ncbi` derived a genomic-shaped response from a generic synthetic country-year feature CSV. It was not a gene-hit aggregation with an assembled-isolate denominator.
2. `/v1/coverage` and `/v1/anomalies` read fixed mock JSONL regardless of configured data mode.
3. `query_gold` accepted arbitrary SQL and opened a writable in-memory DuckDB connection. It must never be exposed directly to untrusted assistant input.
4. The publisher lacked a formal approved-release gate and could include stale artifacts under a mutable Gold path.
5. The assistant request model did not type the `organism_id` and `antibiotic_class` dashboard context posted by the frontend.
6. Source manifest is only a header; no verified live source provenance entries are present.
7. dbt descriptions are not executable Gold models or data tests.

## Scope alignment

The revised proposal explicitly excludes future resistance forecasting across code, UI, diagrams and assistant prompts. Wastewater is not a committed project source or execution wave. The active contract suite must not validate either feature. Wave 1 protects WHO GLASS, NCBI Isolates + MicroBIGG-E, CARD/ARO, Spark/Iceberg, quality/quarantine, dbt Gold, confidence intervals, historical anomaly review, R2 publishing, API and frontend. Wave 2 is the grounded assistant and optional ARMD benchmark. Wave 3 is conditional Kafka, Airflow and NCDC/MAHASAR PDF parsing.

## Remediation order

1. Fix truthfulness and contract drift: no fabricated NCBI, explicit synthetic/live status, typed request contracts, scope exclusions.
2. P2/P3: verified source adapters, provenance manifests and CARD/ARO mappings.
3. P4: Spark Bronze/Silver/Quarantine, Great Expectations, Iceberg and dbt Gold models/tests.
4. P5: Wilson/CLSI confidence layer, robust statistical baselines, then ML anomaly review.
5. P1/P6: release-gated R2 publish/read-through, API contracts and the real frontend views.
6. Wave 2 assistant only after Wave 1 passes real-data CP2; Wave 3 only if earlier waves remain green.

## Verification boundary

This is a source-level GitHub audit. It does not claim a clean-clone build, Docker validation, live data download, MinIO/Iceberg run, Cloudflare R2 publish, cloud deployment or model evaluation. Those require project-runtime execution and, where relevant, credentials/licence-verified data.
