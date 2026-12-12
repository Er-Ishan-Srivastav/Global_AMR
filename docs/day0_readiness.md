# Day-0 readiness and team integration gate

## Daily execution

- 10:00 AM stand-up (15 minutes): blockers, data availability and contract flags.
- 18:00 integration window: merge approved PRs and run the deterministic mock pipeline.
- Branch format examples: `feat/p2-glass-adapter`, `fix/p4-iso3-quarantine`,
  `chore/p1-ci-gates`.
- Review pairs: P2 ↔ P3, P4 ↔ P5, P1 ↔ P6.

## Milestones

| Milestone | Target | Meaning |
|---|---:|---|
| S0 | Day 2 | Deterministic mock fixtures available |
| S1 | Day 4 | Integration readiness / adapter hand-offs |
| CP1 | Day 5 | Pilot end-to-end checkpoint |
| CP2 | Day 10 | Core MVP scope checkpoint |
| CP3 | Day 13 | Clean-clone reproducibility and feature freeze |
| v1.0 | Day 15 | MVP release |

## Definition of Done

PR merged to `develop`, all CI gates green, JSON contract validation passed, handoff note posted,
and downstream consumer acknowledgement received.

## Post-CP2 guardrail

Forecasting, wastewater, Kafka and Airflow are post-CP2. Do not merge implementation PRs for
these features before Day 10 / CP2. Their JSON schemas and synthetic contract fixtures may remain
available for compatibility tests; this does not authorize early implementation.

## Day-0 sign-off checklist

- [ ] All six members have cloned the remote and run the containerized tests/mock pipeline.
- [ ] A dummy PR to `develop` starts CI and a deliberately failing test blocks merge.
- [ ] All six members have reviewed the seven JSON schema files and agreed to Day-3 contract freeze.
- [ ] `generate_mock_data.py` → `run_pipeline.py` → Streamlit dashboard works with mock data.
- [ ] GitHub milestones S0, S1, CP1, CP2, CP3 and v1.0 have been created.
