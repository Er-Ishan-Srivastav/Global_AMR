# Deterministic contract fixture pack

All records and CSV rows in this directory are synthetic test fixtures. They are not WHO,
NCBI, clinical, genomic, epidemiological, or wastewater observations.

- `bronze/` contains source-shaped CSV rows from the starter kit.
- `silver/` contains canonical contract-shaped JSONL examples for WHO GLASS, NCBI isolates,
  and NCBI AMR findings.
- `gold/` contains clinical trend, genomic summary, coverage, anomaly, and forecast examples.
- `optional/` contains the optional wastewater-association schema example only; it does not
  activate or authorize wastewater implementation before the post-CP2 scope gate.

Regenerate the synthetic feature CSV with `make mock`. Every JSONL record and the three
source-shaped CSV sample files are checked by `make contract-test` and by the mock pipeline.
