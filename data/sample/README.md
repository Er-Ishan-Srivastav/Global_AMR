# Sample data policy

All CSVs in this folder are synthetic fixtures, not WHO or NCBI observations. They exist only to
exercise adapters, Spark transformations, dashboard filters and interface contracts before real
source snapshots are available. Rows use `data_source=SYNTHETIC_FIXTURE` and
`source_release=synthetic-fixture-1`.

Run `make mock` to regenerate `generated/gold_feat_country_year.csv`. Its fixed seed produces
45 countries × 2 organisms × 2 antibiotic classes × 9 years with deliberate artificial shifts and
low-coverage examples for software tests. Never use this file for epidemiological conclusions,
scientific conclusions, or model-performance claims about real AMR events.
