# Day-0 / Pre-Build Readiness Gate

This checklist is for architecture and team readiness, not runtime implementation acceptance. The build starts only after the freeze gate is signed off.

## Architecture and scope
- [ ] P1–P6 reviewed and approved docs/PHASE0_ARCHITECTURE_FREEZE.md.
- [ ] Project lead approved docs/PROJECT_EXECUTION_BLUEPRINT.md and docs/REQUIREMENTS_TRACEABILITY.md.
- [ ] Wave 1, Wave 2 optional and Wave 3 conditional scope is understood.
- [ ] Forecasting, wastewater, patient-level PHI, diagnosis/prescribing and outbreak claims are excluded.
- [ ] Clinical, genomic and hospital grains/denominators are understood by all members.
- [ ] Contract owners approved fields, grain, nullability, units and hand-offs.

## Team and planning
- [ ] All six members confirmed their P1–P6 assignment.
- [ ] Review pairs and escalation path confirmed.
- [ ] Each member can explain upstream inputs, outputs, consumers and acceptance criteria.
- [ ] Source access/licence profiling assigned to P2/P3.
- [ ] Relative milestone dates confirmed from the actual kickoff date.

## Repository and governance
- [ ] Only main and develop remain as remote branches.
- [ ] main protected; develop access and integration policy agreed.
- [ ] CI checks and required status contexts verified.
- [ ] No credentials, raw datasets, PHI or large generated artifacts committed.
- [ ] Source manifest and contract-change protocol understood.

## Environment readiness (verify before S0; do not confuse with feature implementation)
- [ ] Python 3.11.x, Temurin JDK 17, Node 22 and Docker Desktop/WSL2 availability checked on all machines.
- [ ] Workstation resource limits agreed: WSL2 10 GB, Spark driver 3 GB, DuckDB 2 GB.
- [ ] Core and optional Compose profile responsibilities understood.
- [ ] Data source access and local storage capacity assessed.

## Freeze approval
- [ ] Architecture charter approved by project lead.
- [ ] P1–P6 owner acknowledgements recorded.
- [ ] Open decisions assigned with due gates.
- [ ] Build start date agreed (3–4 days after Day 0, subject to readiness).

**Exit condition:** all architecture, scope, contract, ownership and repository governance items are approved. A passing readiness checklist does not mean the software is implemented or deployed.