# Shared data-contract index

Contract freeze: Day 3. Producers publish small deterministic fixtures by Day 2.

| ID | Table | Producer → consumer | MVP status | Required semantic checks |
|---|---|---|---|---|
| C1 | `silver/dim_country` | P2 → P3/P4/P6 | Core | ISO3 key, one row per country, source mapping logged |
| C2 | `silver/glass_amr` | P2 → P4 | Core | Country/year/organism/antibiotic/specimen grain; tested/resistant counts preserved |
| C3 | `silver/glass_amu` | P2 → P4 | Optional | AMU unit and denominator definition documented |
| C4 | `silver/air_connectivity` | — | Removed | Not part of MVP |
| C5 | `silver/ncbi_isolate` | P3 → P4 | Core | Isolate ID key; date precision, ISO3, isolation type |
| C6 | `silver/ncbi_amr_hit` | P3 → P4 | Core | Isolate ID foreign key; gene/element finding semantics |
| C7 | wastewater tables | P3 → P4 | Optional | Processed tables only; sample geography/date and abundance units |
| C8 | `silver/dim_gene_class_map` | P3 → P4/P5 | Core if gene mapping used | Mapping source + confidence; no unsupported phenotype equivalence |
| C9 | `gold/feat_country_year` | P4 → P5/P6 | Core | Country/year/organism/antibiotic class; clinical and genomic measures separate; no wastewater required |
| C10 | `gold/anomaly_score`, `gold/forecast` | P5 → P6 | Anomaly core; forecast conditional | Model version, eligibility, baseline metrics and explanation |
| C11 | `gold/association_result` | P4 → P6 | Optional | Effect, CI, adjusted p-value, overlap period and non-causal label |
| C12 | `gold/dq_coverage` | P4 → P6 | Core | Source, geography, year, completeness, record count and last update |
