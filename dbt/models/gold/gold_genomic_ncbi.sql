-- dbt-duckdb Gold model: NCBI genomic gene-hit frequency
-- Grain: taxgroup_name x collection_year x gene_symbol
-- Denominator: ALL eligible assembled isolates (asm_acc IS NOT NULL), including zero-hit isolates.

WITH denom AS (
    SELECT
        taxgroup_name,
        collection_year AS year,
        COUNT(DISTINCT asm_acc) AS eligible_isolates
    FROM read_parquet('{{ var("silver_dir", "../data/silver/ncbi_20261230") }}/isolates.parquet')
    WHERE assembly_eligible = TRUE AND collection_year IS NOT NULL
    GROUP BY 1, 2
),
hits AS (
    SELECT
        taxgroup_name,
        collection_year AS year,
        gene_symbol,
        COUNT(DISTINCT asm_acc) AS gene_hit_isolates
    FROM read_parquet('{{ var("silver_dir", "../data/silver/ncbi_20261230") }}/amr_gene_hits.parquet')
    WHERE collection_year IS NOT NULL
    GROUP BY 1, 2, 3
    HAVING COUNT(DISTINCT asm_acc) >= 10
)
SELECT
    h.taxgroup_name,
    h.year,
    h.gene_symbol,
    h.gene_hit_isolates,
    d.eligible_isolates,
    ROUND(CAST(h.gene_hit_isolates AS DOUBLE) / NULLIF(CAST(d.eligible_isolates AS DOUBLE), 0), 6) AS detection_rate
FROM hits h
JOIN denom d
  ON h.taxgroup_name = d.taxgroup_name
 AND h.year = d.year
ORDER BY h.year DESC, h.gene_hit_isolates DESC
