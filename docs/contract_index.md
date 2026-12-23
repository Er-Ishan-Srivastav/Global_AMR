# Shared data-contract index

The contract suite validates nine schema files through eleven JSONL fixture groups plus three source-shaped CSV checks (14 groups total).

| ID | Table / contract | Producer → consumer | Status | Required semantic checks |
|---|---|---|---|---|
| C1 | silver/dim_country | P2 → P3/P4/P6 | Core | ISO-3 key, unique row, source mapping retained |
| C2 | silver/glass_amr | P2 → P4 | Core | Country/year/organism/antibiotic/specimen grain; resistant and tested counts |
| C3 | silver/glass_amc | P2 → P4 | Optional | Consumption unit and denominator documented |
| C4 | silver/ncbi_isolates | P3 → P4 | Core | Isolate ID, assembly accession, date precision and country mapping |
| C5 | silver/ncbi_amr_findings | P3 → P4 | Core | MicroBIGG-E element type, finding type, gene/mutation and source release |
| C6 | silver/dim_gene_class_map | P3 → P4/P5 | Core if mapped | CARD/ARO mapping provenance and confidence |
| C7 | gold/clinical_trend | P4 → P5/P6 | Core | Clinical tested-isolate denominator |
| C8 | gold/genomic_gene_summary | P4 → P5/P6 | Core | Eligible assembled-genome denominator |
| C9 | gold/data_coverage | P4 → P6 | Core | Source, geography, organism, year and completeness |
| C10 | gold/anomaly_signals | P5 → P6 | Core | Model/method version, eligibility, score and review reason |
| C11 | gold/forecast | P5 → P6 | Conditional | Minimum history, rolling back-test and forecast intervals |
| C12 | gold/gene_sharing | P3/P4 → P5/P6 | Analytics extension | Observed cross-species gene presence; no direct transmission claim |
| C13 | gold/contig_cooccurrence | P3/P4 → P5/P6 | Analytics extension | Same-contig co-occurrence; no plasmid-transfer claim |
| C14 | optional/wastewater_association | P3/P4 → P6 | Optional | Non-causal, independently validated association output |

Null means unavailable; zero means measured zero. Clinical prevalence, hospital antibiograms and genomic gene-hit frequency are never merged into one percentage. Unknown mappings go to quarantine rather than being guessed.
