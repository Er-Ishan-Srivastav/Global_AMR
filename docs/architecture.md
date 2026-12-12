# Revised architecture

WHO GLASS-AMR + NCBI Pathogen Detection → source-specific Python adapters → immutable source snapshots + manifest → Bronze Parquet → Silver canonical tables + quarantine → Gold country/year/organism/antibiotic-class features → statistical baseline + Isolation Forest → DuckDB over Gold Parquet → Streamlit/Plotly.

## Principles
- Batch-first. Python CLI + Makefile is the required orchestrator. Airflow is optional after CP2.
- PySpark runs in local mode for transformations; no cluster provisioning is required.
- Parquet is the guaranteed storage path; Delta Lake is optional only if local compatibility is stable.
- DuckDB is the MVP serving layer; PostgreSQL is not required.
- Clinical prevalence and genomic gene-detection frequency remain separate analytical measures and denominators.
- Gold C9 has no wastewater dependency. Optional wastewater inputs stay in C7 and optional association outputs in C11.
- Forecasting is conditional on >=6 usable annual observations, adequate coverage and successful rolling-origin comparison against naive/trend baselines.
- Anomaly outputs are surveillance review signals, not outbreak predictions.
