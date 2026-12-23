# Day-0 readiness and team integration gate

## Daily execution

- 10:00 stand-up: blockers, source availability, contract changes and review requests.
- 18:00 integration window: review PRs, run CI and execute the deterministic mock path.
- Work on feature branches and integrate into develop. Keep main for reviewed release checkpoints.
- Review pairs: P2 ↔ P3, P4 ↔ P5, P1 ↔ P6.

## Milestones

| Milestone | Target | Meaning |
|---|---:|---|
| S0 | Day 2 | Source-shaped deterministic fixtures and contracts |
| S1 | Day 4 | Source profiling and adapter hand-offs |
| CP1 | Day 5 | One real-data pilot slice through Gold |
| CP2 | Day 10 | Core batch lakehouse and analytical web hub |
| CP3 | Day 13 | Clean-clone test and gated extensions |
| v1.0 | Day 15 | Stabilized release and viva rehearsal |

## Definition of Done

PR merged to develop, backend and frontend CI green, contract validation passed, synthetic/real data mode clearly labelled, producer handoff documented and downstream reviewer acknowledgement received.

## Day-0 architecture gate

- [ ] Python 3.11.x + Temurin JDK 17 verified.
- [ ] Spark driver memory set to 3g and all data paths resolve from config/local.yaml.
- [ ] MinIO + Iceberg REST + FastAPI core profile starts.
- [ ] React frontend typecheck and production build pass.
- [ ] R2 publisher dry-run succeeds without requiring credentials.
- [ ] Assistant mock guardrails pass; live RAG/LLM is not claimed before integration.
- [ ] Fourteen contract groups validate, including gene-sharing and contig co-occurrence.
- [ ] Clinical, hospital and genomic grains remain separate.

## Post-CP2 scope gate

Kafka streaming, Airflow orchestration, forecasting, wastewater and optional hospital/national benchmarks remain opt-in. Do not allow them to block the core batch lakehouse and serving milestone.
