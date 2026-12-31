-- dbt-duckdb Gold model: WHO GLASS-AMR expanded portal count rows (partial; 11 CSVs)
-- Separate from GHO indicator-level AMR and GLASS-AMC consumption.

SELECT
    export_section,
    country_iso3,
    country_name,
    who_region,
    year,
    specimen_group,
    pathogen,
    antimicrobial,
    total_specimen_isolates,
    tested_count,
    resistant_count,
    reported_resistance_pct,
    source_file,
    data_source,
    source_release
FROM read_parquet('{{ var("glass_amr_silver", "../data/silver/glass_portal/glass_amr_portal_sample.parquet") }}')
