-- dbt-duckdb Gold model: MicroBIGG-E core AMR element summaries (contig/element grain)
-- Distinct from isolate-level gene prevalence denominators.

SELECT
    taxgroup_name,
    element_symbol,
    drug_class,
    drug_subclass,
    amr_method,
    hit_rows,
    assemblies_with_hit,
    contigs_with_hit,
    avg_ref_coverage,
    avg_ref_identity,
    'NCBI_MicroBIGG-E' AS data_source,
    'microbigge-2026-12-31' AS source_release
FROM read_parquet('{{ var("microbigge_elements_raw", "../data/raw/microbigge/microbigge_element_summary_20261231.parquet") }}')
