-- Singular dbt test: BV-BRC resistant count must never exceed definitive tested count
SELECT *
FROM {{ ref('gold_bvbrc_amr_summary') }}
WHERE resistant_n > tested_definitive_n
