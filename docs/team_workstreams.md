# Six workstreams and review pairs

| Part | Owns | Primary reviewer | Handoff |
|---|---|---|---|
| P1 | Repository, branch policy, config, runner, CI, integration and release | P6 | Mock/real runner, CI gates, checkpoint tags |
| P2 | WHO GLASS-AMR clinical adapter | P3 | Clinical canonical table, manifest and denominator notes |
| P3 | NCBI isolate/gene-hit adapter | P2 | Isolate/findings tables, quarantine and manifest |
| P4 | PySpark Bronze/Silver/Gold, features and data quality | P5 | Gold features, DQ report, contract helpers |
| P5 | Baselines, Isolation Forest and model evaluation | P4 | Anomaly outputs, evaluation and model card |
| P6 | DuckDB access, Streamlit/Plotly, QA, docs and demo | P1 | UI, runbook, limitations and demo |

## Review pairs

- P2 ↔ P3: geography, organism/antibiotic dimensions and data grain.
- P4 ↔ P5: Gold feature definitions and model interface.
- P1 ↔ P6: run configuration, dashboard startup and release.

## Freeze dates

- Day 2: deterministic source-shaped and canonical fixtures available (S0).
- Day 3: contract freeze.
- Day 4: cross-workstream hand-off checkpoint (S1).
- Day 5: pilot end-to-end (CP1).
- Day 10: core MVP scope checkpoint (CP2).
- Day 13: feature freeze + clean clone (CP3).
- Day 15: v1.0 release.

Forecasting, wastewater, Kafka and Airflow remain post-CP2 scope.
