-- dbt-duckdb Gold model: Descriptive same-contig AMR gene co-occurrence (non-causal)
-- Canonical ordering gene_a < gene_b; shared_contigs >= 50. Does NOT prove transmission.

SELECT
    taxgroup_name,
    gene_a,
    gene_b,
    shared_contigs,
    'NCBI_MicroBIGG-E' AS data_source,
    'microbigge-2026-12-31' AS source_release
FROM read_parquet('{{ var("microbigge_cooccur_raw", "../data/raw/microbigge/microbigge_contig_cooccurrence_20261231.parquet") }}')
