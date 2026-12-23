# Shared data-contract index

The active validation suite contains nine JSONL fixture checks and three source-shaped CSV checks (12 fixture groups). Forecasting and wastewater association are excluded because they are outside the revised project scope.

| Contract | Producer → consumer | Status | Required semantic checks |
|---|---|---|---|
| WHO GLASS clinical Silver | P2 → P4 | Core | Country/year/organism/antibiotic/specimen grain; resistant_n and tested_n retained |
| NCBI isolates Silver | P3 → P4 | Core | Isolate ID, assembly accession, date precision and country mapping |
| NCBI MicroBIGG-E findings Silver | P3 → P4 | Core | Finding type, gene/mutation, contig and source release |
| CARD/ARO lookup | P3 → P4/P5 | Core reference | Mapping provenance and confidence; never surveillance counts |
| Gold clinical GLASS | P4 → P5/P6 | Core | Tested-isolate denominator; Wilson interval and reliability tier |
| Gold genomic NCBI | P4 → P5/P6 | Core | Denominator from eligible assembled isolates (asm_acc IS NOT NULL), including zero-hit isolates |
| Gold coverage matrix | P4 → P6 | Core | Source, geography, organism, year and completeness |
| Gold anomaly signals | P5 → P6 | Core | Method/model version, eligibility, confidence, score and review reason |
| Gold gene sharing | P3/P4 → P5/P6 | Core analytics | Observed gene presence across species; does not establish transmission |
| Gold contig co-occurrence | P3/P4 → P5/P6 | Core analytics | Same-contig co-occurrence; does not confirm plasmid transfer |

## Global invariants

- Null means unavailable; zero means measured zero.
- Clinical prevalence, hospital antibiograms and genomic gene-hit frequency are never merged into one percentage.
- Every rate retains its numerator, denominator, source release and provenance.
- Unknown country, organism, gene or drug mappings are quarantined rather than guessed.
- Synthetic fixtures test application behavior only and cannot be treated as surveillance evidence.
- No forecasting, diagnosis or prescribing capability is in project scope.
