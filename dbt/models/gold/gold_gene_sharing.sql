-- dbt-duckdb Gold model: Cross-species AMR gene sharing (descriptive only)
-- Does NOT prove transmission or plasmid transfer.

WITH total AS (
    SELECT COUNT(DISTINCT asm_acc) AS total_eligible_isolates
    FROM read_parquet('{{ var("silver_dir", "../data/silver/ncbi_20261230") }}/isolates.parquet')
    WHERE assembly_eligible = TRUE
)
SELECT
    g.gene_symbol,
    COUNT(DISTINCT g.taxgroup_name) AS species_count,
    list_sort(list_distinct(list(g.taxgroup_name))) AS organisms_observed,
    COUNT(DISTINCT g.asm_acc) AS gene_hit_isolates,
    t.total_eligible_isolates,
    'Observed shared gene presence across taxonomic groups; does not prove transmission or plasmid transfer.' AS interpretation_note
FROM read_parquet('{{ var("silver_dir", "../data/silver/ncbi_20261230") }}/amr_gene_hits.parquet') g
CROSS JOIN total t
GROUP BY g.gene_symbol, t.total_eligible_isolates
HAVING COUNT(DISTINCT g.taxgroup_name) >= 2
ORDER BY species_count DESC, gene_hit_isolates DESC
