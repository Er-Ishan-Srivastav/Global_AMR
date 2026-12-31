-- dbt-duckdb Gold model: CARD/ARO reference ontology family summary
-- Reference vocabulary ONLY — NEVER a surveillance denominator.

SELECT
    "AMR Gene Family" AS amr_gene_family,
    "Resistance Mechanism" AS resistance_mechanism,
    COUNT(*) AS aro_entries,
    'CARD_ARO_REFERENCE' AS data_source,
    'card-latest-2026-12-31' AS source_release
FROM read_parquet('{{ var("card_silver", "../data/silver/card_aro/aro_index.parquet") }}')
GROUP BY 1, 2
ORDER BY aro_entries DESC
