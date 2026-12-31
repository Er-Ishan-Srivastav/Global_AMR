-- dbt-duckdb Gold model: Source x taxonomic group coverage & missingness matrix

SELECT
    'NCBI_ISOLATES' AS source_name,
    taxgroup_name,
    COUNT(*) AS row_count,
    SUM(CASE WHEN assembly_eligible THEN 1 ELSE 0 END) AS eligible_records,
    ROUND(SUM(CASE WHEN country_iso3 IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_geo_pct,
    ROUND(SUM(CASE WHEN collection_year IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_year_pct,
    ROUND(SUM(CASE WHEN collection_date_raw IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_date_pct
FROM read_parquet('{{ var("silver_dir", "../data/silver/ncbi_20261230") }}/isolates.parquet')
GROUP BY 2

UNION ALL

SELECT
    'NCBI_AST' AS source_name,
    taxgroup_name,
    COUNT(*) AS row_count,
    SUM(CASE WHEN assembly_link_status = 'matched_by_asm_acc' THEN 1 ELSE 0 END) AS eligible_records,
    ROUND(SUM(CASE WHEN country_iso3 IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_geo_pct,
    ROUND(SUM(CASE WHEN collection_year IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_year_pct,
    ROUND(SUM(CASE WHEN collection_date_raw IS NULL THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 3) AS missing_date_pct
FROM read_parquet('{{ var("silver_dir", "../data/silver/ncbi_20261230") }}/ast_observations.parquet')
GROUP BY 2
