-- dbt-duckdb Gold model: WHO GLASS-AMU AWaRe consumption summary (separate from AMR!)
-- Grain: country_iso3 x year x aware category

SELECT
    countryiso3 AS country_iso3,
    countryterritoryarea AS country_name,
    whoregioncode AS who_region_code,
    year,
    antimicrobialclass AS antimicrobial_class,
    aware AS aware_code,
    awarelabel AS aware_label,
    ddd,
    data_source,
    source_release
FROM read_parquet('{{ var("glass_amu_aware_silver", "../data/silver/glass_amu/glass_amu_aware.parquet") }}')
ORDER BY year DESC, country_iso3, aware_code
