-- Singular dbt test: same-contig co-occurrence pairs must be canonically ordered and >=50
SELECT *
FROM {{ ref('gold_contig_cooccurrence') }}
WHERE gene_a >= gene_b
   OR shared_contigs < 50
