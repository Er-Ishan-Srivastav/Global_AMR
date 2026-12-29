# Deterministic contract fixture pack

All records and CSV rows in this directory are synthetic test fixtures. They are not WHO,
ECDC, NCBI, clinical, genomic, or epidemiological observations.

- `bronze/` contains source-shaped CSV rows from the starter kit.
- `silver/` contains canonical contract-shaped JSONL examples for WHO GLASS, NCBI isolates,
  and NCBI AMR findings.
- `gold/` contains clinical trend, genomic summary, coverage, anomaly, gene-sharing, and
  contig co-occurrence examples.

Regenerate the synthetic feature CSV with `make mock`. Every JSONL record and the three
source-shaped CSV sample files are checked by `make contract-test` and by the mock pipeline.
