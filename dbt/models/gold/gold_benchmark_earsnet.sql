-- dbt-duckdb Gold model: ECDC EARS-Net invasive surveillance benchmark (blood/CSF)
-- Grain: country_iso3 x year x pathogen x antimicrobial (EU/EEA + UK, 2000-2025)
-- Distinct from NCBI AST observation grain and WHO GLASS national indicators.

SELECT
    country_iso3,
    country_name,
    region_code_raw,
    year,
    pathogen,
    antimicrobial,
    specimen_group,
    resistant_count,
    intermediate_count,
    susceptible_count,
    tested_count,
    reported_resistance_pct,
    resistance_pct,
    completeness_age_pct,
    completeness_gender_pct,
    ci_low,
    ci_high,
    confidence_tier,
    data_source,
    source_release
FROM read_parquet('{{ var("earsnet_silver", "../data/silver/earsnet_20261231/earsnet_clinical.parquet") }}')
ORDER BY year DESC, pathogen, antimicrobial, country_name
