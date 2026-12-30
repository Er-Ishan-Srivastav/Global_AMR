# Source Feasibility and Access Register

P2/P3 own source feasibility before build. Record exact release, terms, access method, extraction limits, update cadence and fields before implementing adapters. Do not download large source archives or commit raw source data during Day 0.

| Source | Purpose / grain | Owner | Wave | Day-0 questions to close | Required evidence |
|---|---|---|---|---|---|
| WHO GLASS-AMR | Country-level clinical susceptibility aggregates | P2 | 1 | Which release and file format? What reporting dimensions are available? Which denominator fields and specimen/drug dimensions? Terms and update cadence? | Source URL, release, licence/terms, sample profile, field map, SHA-256 plan |
| WHO GLASS-AMC | Antimicrobial consumption indicators | P2 | 1 | Which units and population denominators? Are AMC periods and geography compatible with AMR dimensions? | Unit/denominator dictionary and source profile |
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
## P3 genomic and reference source records (draft, pending P2 review)

Owner: Siddhi Sandip Patil. Reviewer: Rutik Bhupal Dhere. Public pages checked 2026-12-30.
No query was run and no data was downloaded while preparing these records. This is not a sign-off.

### NCBI Pathogen Detection Isolates

| Item | Record |
|---|---|
| Organisation | NCBI (U.S. National Library of Medicine) |
| Source | https://www.ncbi.nlm.nih.gov/pathogens/docs/isolates_gcp/ |
| Access | BigQuery table `ncbi-pathogen-detect.pdbrowser.isolates`; `isolate_exceptions` lists isolates that failed quality control |
| Update cadence | Daily; may differ slightly from the web browser |
| Keys | `target_acc` (join to MicroBIGG-E); `asm_acc` (assembly eligibility) |
| Registered snapshot | `ncbi_isolates_browser_50k` in `docs/source_manifest.csv`: 50,000 isolates, 5,000 per group in 10 groups |
| Repository audit | `data/integration-audit/ncbi-phase0-audit/audit_report.json`: 45,980 isolates with findings, 4,020 with zero hits |
| Denominator | Eligible assembled isolates (`asm_acc` present), including zero-hit isolates |
| Limitation | The cohort is sampled equally per group, so pooled figures do not represent true prevalence |

### NCBI MicroBIGG-E

| Item | Record |
|---|---|
| Source | https://www.ncbi.nlm.nih.gov/pathogens/docs/microbigge_gcp/ |
| Access | BigQuery table `ncbi-pathogen-detect.pdbrowser.microbigge` |
| Update cadence | Daily |
| Grain | One finding per row; an isolate can have several |
| Join key | `target_acc` |
| Limits and cost | Web download capped at 100,000 rows. BigQuery queries are billed on demand, with 1 TB per month free |
| Version risk | A new extract will be newer than the 2026-12-24 isolate snapshot. Record the extraction date and report cohort isolates whose findings differ from the snapshot |

Draft extraction query (**not yet run**; check column names against the live schema and check the bytes estimate first).
`cohort` is a table of `target_acc` values from the registered 50k snapshot.

```sql
SELECT m.*
FROM `ncbi-pathogen-detect.pdbrowser.microbigge` AS m
JOIN `YOUR_PROJECT.YOUR_DATASET.cohort` AS c USING (target_acc)
WHERE m.type = 'AMR';
```

### CARD / ARO

| Item | Record |
|---|---|
| Organisation | McMaster University |
| Source | https://card.mcmaster.ca/download ; terms at https://card.mcmaster.ca/about |
| Latest releases listed | CARD data 4.0.2 (2026-08-11); ARO ontology 4.0.2 (2026-08-12) |
| Licence: ARO ontology | CC BY 4.0 |
| Licence: CARD data | Non-commercial research/academic use with attribution, unmodified; commercial use needs written permission |
| Grain | Reference vocabulary; never a surveillance count or denominator |
| Proposed choice | Use the ARO ontology for mapping. Do not redistribute other CARD data in a public release without reviewing the terms |

### Open questions before approval

- [ ] NCBI says it places no restrictions of its own, but submitters may claim rights
      (https://www.ncbi.nlm.nih.gov/home/about/policies). The manifest label "US Federal Public Domain" may overstate this.
- [ ] Is the exact query or selection method for the 50k cohort recorded and reproducible?
- [ ] Which MicroBIGG-E finding types and subtypes (gene, point mutation) count towards gene-hit frequency?
- [ ] `docs/TEAM_QUICKSTART.md` also mentions WHONET lookups for P3. Is that in Wave 1 scope?
- [ ] Representative schema and row sample profiled for MicroBIGG-E and ARO.
- [ ] SHA-256 and row count recorded for each new extract.
