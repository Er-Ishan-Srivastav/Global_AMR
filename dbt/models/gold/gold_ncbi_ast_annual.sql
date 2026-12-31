-- dbt-duckdb Gold model: NCBI AST observation-grain annual summary
-- Distinct from WHO GLASS clinical prevalence and from genomic gene-hit frequency.

SELECT
    taxgroup_name,
    antibiotic,
    collection_year AS year,
    SUM(CASE WHEN is_resistant THEN 1 ELSE 0 END) AS resistant_n,
    SUM(CASE WHEN is_intermediate THEN 1 ELSE 0 END) AS intermediate_n,
    SUM(CASE WHEN is_susceptible THEN 1 ELSE 0 END) AS susceptible_n,
    SUM(CASE WHEN is_other THEN 1 ELSE 0 END) AS other_n,
    SUM(CASE WHEN is_resistant OR is_intermediate OR is_susceptible THEN 1 ELSE 0 END) AS tested_definitive_n,
    COUNT(*) AS total_obs_n,
    CASE
        WHEN SUM(CASE WHEN is_resistant OR is_intermediate OR is_susceptible THEN 1 ELSE 0 END) > 0
        THEN ROUND(
            SUM(CASE WHEN is_resistant THEN 1 ELSE 0 END) * 100.0 /
            SUM(CASE WHEN is_resistant OR is_intermediate OR is_susceptible THEN 1 ELSE 0 END),
            4
        )
        ELSE NULL
    END AS resistance_pct
FROM read_parquet('{{ var("silver_dir", "../data/silver/ncbi_20261230") }}/ast_observations.parquet')
WHERE collection_year IS NOT NULL
GROUP BY 1, 2, 3
ORDER BY taxgroup_name, antibiotic, year
