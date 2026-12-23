# Canonical Contract Index

This index is the entry point for field-level JSON Schemas, CSV dimensions and the Gold data dictionary. It is a planning contract catalogue, not a claim that every pipeline exists.

| ID | Contract / logical table | Producer → consumer | Wave | Required semantic invariants |
|---|---|---|---|---|
| C1 | Country / ISO-3 dimension | P2 → P3/P4/P6 | 1 | Stable ISO-3, original source code and mapping provenance |
| C2 | WHO GLASS AMR Silver | P2 → P4 | 1 | Country/year/organism/antibiotic/specimen grain; resistant_n and tested_n |
| C3 | WHO GLASS AMC Silver | P2 → P4/P6 | 1 | Consumption unit, population denominator, reporting period and source |
| C4 | NCBI Isolates Silver | P3 → P4 | 1 | Isolate ID, assembly accession, collection date precision, country and taxonomy |
| C5 | MicroBIGG-E AMR findings Silver | P3 → P4 | 1 | Isolate/assembly/contig, finding type, gene or mutation, source release |
| C6 | CARD/ARO reference mapping | P3 → P4/P5 | 1 | ARO identifier, release, mapping provenance and confidence; not surveillance counts |
| C7 | Gold clinical trend | P4 → P5/P6 | 1 | resistant_n/tested_n, source grain, interval and reliability metadata |
| C8 | Gold genomic gene summary | P4 → P5/P6 | 1 | Numerator isolates with gene; denominator eligible assembled isolates including zero-hit isolates |
| C9 | Gold source coverage | P4 → P6 | 1 | Source × geography × year × organism coverage and missingness |
| C10 | Gold anomaly review signals | P5 → P6 | 1 | Method/version, eligible history, score, uncertainty and review reason; non-forecasting |
| C11 | Gold gene sharing | P3/P4 → P5/P6 | 1 | Observed gene presence across species; no transmission inference |
| C12 | Gold contig co-occurrence | P3/P4 → P5/P6 | 1 | Same-contig observation; no plasmid-transfer inference |
| C13 | Gold hospital benchmark (ARMD) | P2/P4 → P6 | 2 optional | Site/ward/period grain, licence and de-identification; separate denominator |
| C14 | NCDC/MAHASAR extracted bulletin | P2/P4 → P6 | 3 conditional | Page/table provenance, human validation and source/licence status |

## Retired from active scope

- Forecast eligibility/output schemas and forecast fixtures.
- Wastewater association schema and fixtures.

Remove these from active contract test discovery and documentation. Retain only if a separately approved future proposal requires them; do not treat historical compatibility files as supported contracts.

## Global rules

- Null = unavailable/not reported; zero = observed zero.
- Preserve source-native values alongside canonical mappings.
- Never blend clinical, genomic and hospital denominators.
- Every rate includes numerator, denominator, population, source/release and coverage.
- Genomic denominator is the eligible assembled-isolate universe; isolates with zero AMR findings remain in the denominator.
- Unknown mappings and invalid records route to quarantine with reason and lineage.
- Every schema change requires producer and consumer review plus a contract version update.

## Contract freeze gate

Before S0, P2–P6 must confirm field names, types, nullability, keys, grain, units, source lineage, update cadence and compatibility rules for their owned contracts. The exact number of JSON Schema files is determined by the approved schema inventory, not by an arbitrary count in an earlier draft.