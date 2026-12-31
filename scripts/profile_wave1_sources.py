"""Profile downloaded BV-BRC FTPS files and WHO GHO AMR/AMC CSVs using DuckDB."""

import duckdb

con = duckdb.connect(":memory:", config={"memory_limit": "2GB"})

print("=== BV-BRC PATRIC_genomes_AMR.txt ===")
amr = "data/raw/bvbrc/PATRIC_genomes_AMR.txt"
print(
    con.execute(
        f"""
SELECT
  COUNT(*) AS rows,
  COUNT(DISTINCT genome_id) AS distinct_genome_id,
  COUNT(DISTINCT antibiotic) AS distinct_antibiotics,
  COUNT(*) FILTER (WHERE measurement_value IS NOT NULL AND trim(measurement_value) <> '') AS with_mic_value,
  COUNT(*) FILTER (WHERE resistant_phenotype IS NULL OR trim(resistant_phenotype) = '') AS null_phenotype
FROM read_csv('{amr}', delim='\t', header=true, all_varchar=true, ignore_errors=true)
"""
    )
    .fetchdf()
    .to_string(index=False)
)

print("\nTesting standards:")
print(
    con.execute(
        f"""
SELECT testing_standard, COUNT(*) AS n
FROM read_csv('{amr}', delim='\t', header=true, all_varchar=true, ignore_errors=true)
GROUP BY 1 ORDER BY n DESC LIMIT 10
"""
    )
    .fetchdf()
    .to_string(index=False)
)

print("\nLab typing methods:")
print(
    con.execute(
        f"""
SELECT laboratory_typing_method, COUNT(*) AS n
FROM read_csv('{amr}', delim='\t', header=true, all_varchar=true, ignore_errors=true)
GROUP BY 1 ORDER BY n DESC LIMIT 10
"""
    )
    .fetchdf()
    .to_string(index=False)
)

print("\nMeasurement units:")
print(
    con.execute(
        f"""
SELECT measurement_unit, COUNT(*) AS n
FROM read_csv('{amr}', delim='\t', header=true, all_varchar=true, ignore_errors=true)
GROUP BY 1 ORDER BY n DESC LIMIT 10
"""
    )
    .fetchdf()
    .to_string(index=False)
)

print("\n=== BV-BRC genome_summary.tsv KEY OVERLAP ===")
gs = "data/raw/bvbrc/genome_summary.tsv"
print(
    con.execute(
        f"""
WITH a AS (SELECT DISTINCT genome_id FROM read_csv('{amr}', delim='\t', header=true, all_varchar=true, ignore_errors=true)),
     g AS (SELECT DISTINCT genome_id FROM read_csv('{gs}', delim='\t', header=true, all_varchar=true, ignore_errors=true))
SELECT
  (SELECT COUNT(*) FROM a) AS amr_unique_genomes,
  (SELECT COUNT(*) FROM g) AS summary_unique_genomes,
  (SELECT COUNT(*) FROM a JOIN g USING (genome_id)) AS matched_genomes
"""
    )
    .fetchdf()
    .to_string(index=False)
)

print("\n=== WHO GHO AMR ===")
w_amr = "data/raw/glass/who_gho_amr_20261231.csv"
print(
    con.execute(
        f"""
SELECT indicator_code, COUNT(*) AS rows, COUNT(DISTINCT spatial_dim) AS countries, MIN(time_dim) AS min_yr, MAX(time_dim) AS max_yr
FROM read_csv_auto('{w_amr}', header=true)
GROUP BY 1 ORDER BY rows DESC
"""
    )
    .fetchdf()
    .to_string(index=False)
)

print("\n=== WHO GHO AMC ===")
w_amc = "data/raw/glass/who_gho_amc_20261231.csv"
print(
    con.execute(
        f"""
SELECT indicator_code, COUNT(*) AS rows, COUNT(DISTINCT spatial_dim) AS countries, MIN(time_dim) AS min_yr, MAX(time_dim) AS max_yr
FROM read_csv_auto('{w_amc}', header=true)
GROUP BY 1 ORDER BY rows DESC
"""
    )
    .fetchdf()
    .to_string(index=False)
)
