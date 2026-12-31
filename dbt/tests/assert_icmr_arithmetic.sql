-- Singular dbt test: ICMR reported S% must match susceptible/tested*100 within +/-1.0 pp
SELECT *
FROM {{ ref('gold_india_icmr_summary') }}
WHERE arithmetic_diff_pp IS NOT NULL
  AND arithmetic_diff_pp > 1.0
