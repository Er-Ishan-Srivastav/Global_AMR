-- Singular dbt test: GLASS-AMR reported % must match resistant/tested*100 within +/-1.0 pp
SELECT *
FROM {{ ref('gold_glass_amr_sample') }}
WHERE tested_count > 0
  AND resistant_count IS NOT NULL
  AND reported_resistance_pct IS NOT NULL
  AND ABS(reported_resistance_pct - (CAST(resistant_count AS DOUBLE) * 100.0 / CAST(tested_count AS DOUBLE))) > 1.0
