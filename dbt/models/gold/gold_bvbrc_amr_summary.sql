-- dbt-duckdb Gold model: BV-BRC FTPS genome-linked AMR summary (real Bronze aggregation)
-- Preserves null_phenotype_n for MIC-only observations without coercion.

SELECT
    lower(trim(antibiotic)) AS antibiotic,
    COALESCE(NULLIF(upper(trim(testing_standard)), ''), 'UNKNOWN') AS testing_standard,
    COALESCE(NULLIF(trim(laboratory_typing_method), ''), 'UNKNOWN') AS laboratory_typing_method,
    COALESCE(NULLIF(trim(measurement_unit), ''), 'UNKNOWN') AS measurement_unit,
    COUNT(*) AS total_obs_n,
    COUNT(DISTINCT genome_id) AS distinct_genomes_n,
    COUNT(*) FILTER (WHERE resistant_phenotype IS NULL OR trim(resistant_phenotype) = '') AS null_phenotype_n,
    COUNT(*) FILTER (WHERE lower(trim(resistant_phenotype)) IN ('resistant', 'susceptible', 'intermediate')) AS tested_definitive_n,
    COUNT(*) FILTER (WHERE lower(trim(resistant_phenotype)) = 'resistant') AS resistant_n
FROM read_parquet('{{ var("bvbrc_bronze", "../data/bronze/bvbrc_20240913/bvbrc_genome_amr.parquet") }}')
WHERE antibiotic IS NOT NULL AND trim(antibiotic) <> ''
GROUP BY 1, 2, 3, 4
