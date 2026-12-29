"""Post-CP2 Airflow DAG placeholder for the AMR lakehouse.

The orchestrate profile is intentionally disabled during the core MVP. The production DAG
will chain source acquisition, Bronze, Silver/Quarantine, dbt Gold, model evaluation and R2
publication. This module remains import-safe without Airflow installed.
"""

from __future__ import annotations

PIPELINE_ASSETS = (
    "iceberg://amr-lakehouse/bronze/who_glass",
    "iceberg://amr-lakehouse/bronze/ncbi_isolates",
    "iceberg://amr-lakehouse/bronze/ncbi_microbigge",
    "iceberg://amr-lakehouse/silver/canonical_tables",
    "iceberg://amr-lakehouse/gold/clinical_and_genomic_marts",
    "r2://global-amr-gold/gold/v1/release_metadata.json",
)
