"""Streamlit dashboard shell; reads shared paths and pilot filters from local.yaml."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from amr_platform.config import load_config, resolve_data_path

st.set_page_config(page_title="Global AMR Surveillance", layout="wide")
st.title("Global AMR Surveillance & Early-Warning Analytics")
st.caption("Experimental surveillance analytics prototype · not a clinical decision-support tool")
st.warning(
    "Anomaly flags identify unusual surveillance observations for review; "
    "they are not outbreak predictions."
)

try:
    config = load_config()
    gold_dir = resolve_data_path(config, "gold")
    mock_fixture = resolve_data_path(config, "mock_gold_fixture")
except (FileNotFoundError, ValueError, KeyError) as exc:
    st.error(f"Unable to load project configuration: {exc}")
else:
    if gold_dir.exists() and any(gold_dir.rglob("*.parquet")):
        st.success("Gold Parquet tables detected. Connect views to the frozen Gold contracts.")
    elif mock_fixture.is_file():
        mock_df = pd.read_csv(mock_fixture)
        st.success("Deterministic SYNTHETIC mock fixture loaded. It is not real surveillance data.")
        st.metric("Synthetic feature rows", f"{len(mock_df):,}")
        st.dataframe(mock_df.head(20), use_container_width=True)
    else:
        st.info(
            "No Gold Parquet tables or mock fixture are available. Run the configured mock "
            "pipeline after cloning the repository."
        )
    st.subheader("Pilot filters")
    filters = config.get("pilot_filters", {})
    st.write("Countries (ISO-3):", ", ".join(filters.get("country_iso3", [])))
    st.write("Organisms:", ", ".join(filters.get("organisms", [])))
    st.write("Antibiotic classes:", ", ".join(filters.get("antibiotic_classes", [])))

with st.expander("Data interpretation and limitations", expanded=True):
    st.write(
        "Clinical resistance prevalence and genomic resistance-gene detection are separate "
        "measures with separate denominators."
    )
    st.write("A null value means unavailable or unreported; zero means measured zero.")
    st.write(
        "Regions with sparse surveillance coverage must be displayed as low confidence "
        "or insufficient data."
    )
