-- dbt-duckdb Gold model: Structured ICMR AMRSN 2025 India multi-year trends (% Susceptible, S%)
-- Metric direction MUST remain percent_susceptible (never silently inverted to % Resistant).

SELECT
    country_iso3,
    report_id,
    page_number,
    table_id,
    organism,
    specimen_group,
    antimicrobial,
    year,
    susceptible_n,
    tested_n,
    reported_susceptible_pct,
    computed_susceptible_pct,
    arithmetic_diff_pp,
    low_denominator_suppressed,
    metric_direction,
    data_source,
    source_release,
    data_status
FROM read_parquet('{{ var("icmr_silver", "../data/silver/icmr_amrsn/icmr_2025_trends.parquet") }}')
