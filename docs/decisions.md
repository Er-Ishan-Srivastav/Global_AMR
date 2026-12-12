# Architecture decision log

| Date / gate | Decision | Rationale | Owner |
|---|---|---|---|
| Day 1 | Batch-first Python CLI + Makefile | Source cadence and 3-week deadline; no mandatory Kafka/Airflow | P1 |
| Day 1 | DuckDB reads Gold Parquet | Removes a database service from the critical path | P1/P6 |
| Day 1 | Parquet is the guaranteed storage format; Delta optional | Portability and fewer local compatibility risks | P4 |
| Day 2 | Deterministic mocks exist for every downstream contract | All members can work in parallel before real data is ready | P1/P4 |
| Day 3 | Freeze canonical source contracts | Prevent schema drift | All |
| Day 3 | Clinical phenotype and genomic gene findings remain separate | Different measures/denominators; avoids false equivalence | P2/P3/P4 |
| Day 3 | C9 Gold has no wastewater field | Wastewater remains optional and cannot block core | P4 |
| Day 5 | Prove one real pilot slice end-to-end | Surface integration defects early | All |
| Day 10 | Freeze Gold/model/UI contracts for Phase 1 | Protect final delivery window | P1/P4/P5/P6 |
| Day 15 | v1.0 release; Week 4 buffer only | Prevent scope creep | P1 |
