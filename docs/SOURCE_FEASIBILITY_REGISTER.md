# Source Feasibility and Access Register

P2/P3 own source feasibility before build. Record exact release, terms, access method, extraction limits, update cadence and fields before implementing adapters. Do not download large source archives or commit raw source data during Day 0.

| Source | Purpose / grain | Owner | Wave | Day-0 questions to close | Required evidence |
|---|---|---|---|---|---|
| WHO GLASS-AMR | Country-level clinical susceptibility aggregates | P2 | 1 | Which release and file format? What reporting dimensions are available? Which denominator fields and specimen/drug dimensions? Terms and update cadence? | Source URL, release, licence/terms, sample profile, field map, SHA-256 plan |
| WHO GLASS-AMC | Antimicrobial consumption indicators | P2 | 1 | Which units and population denominators? Are AMC periods and geography compatible with AMR dimensions? | Unit/denominator dictionary and source profile |
| BV-BRC Genome AMR | Public genome-level phenotype/genotype evidence | Demo solo | 1 | Implemented a bounded RQL API extractor; sample connectivity/schema check and full snapshot still need to be run locally. Preserve evidence/method fields; verify source-specific reuse terms before redistribution. | API endpoint, selected fields, query pagination, JSONL + SHA-256 sidecar, row count and licence review |
| NCBI Pathogen Detection Isolates | Isolate/assembly metadata | P3 | 1 | Which BigQuery tables/fields? Query limits/cost? Assembly eligibility? Country and collection-date completeness? Deduplication unit? | Exact query, access path, schema sample, eligibility statement |
| NCBI MicroBIGG-E | AMR gene/mutation findings associated with isolate/assembly/contig | P3 | 1 | Which finding types count? How are multiple findings per isolate handled? What is the join key? How to retain zero-hit eligible isolates? | Exact query, key map, join/denominator test design |
| CARD/ARO | Versioned resistance ontology/reference mappings | P3 | 1 | Selected release, licence, downloadable format, gene/drug mapping coverage and versioning? | Release and licence record, mapping sample, provenance fields |
| ARMD | Optional de-identified hospital culture benchmark | P2 | 2 optional | Confirm CC0/access conditions, de-identification, archive subset size, schema and site/ward/time grain | Licence verification, data dictionary, capacity estimate, approval |
| NCDC NARS-Net / MAHASAR | National/regional surveillance PDF bulletins | P2 | 3 conditional | Public access, licence/reuse, PDF consistency, tables/scanned pages, extraction validation and page-level citations? | Sample bulletin inventory, licence status, extraction feasibility note |

## Source acceptance checklist

- [ ] Public source URL and responsible organization recorded.
- [ ] Exact release/version and retrieval date recorded.
- [ ] Licence/terms and redistribution restrictions checked.
- [ ] Data access/query mechanism and rate/size limits confirmed.
- [ ] Representative schema and row sample profiled.
- [ ] Grain, primary identifiers, missingness and update cadence documented.
- [ ] Expected denominator universe and zero-observation handling documented.
- [ ] SHA-256, row count and source-manifest procedure agreed.
- [ ] No raw data is committed to Git or published to R2.

A source is not approved for ingestion until the owner and reviewer sign off its feasibility record.