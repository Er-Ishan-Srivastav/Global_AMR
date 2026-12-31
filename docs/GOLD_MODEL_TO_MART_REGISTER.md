# Gold Model-to-Mart Coverage Register

Formal reconciliation of **all 23 Gold Parquet marts** on `demo`, showing producing pipeline, matching `dbt` model (if any — no redundant models added), authoritative source, grain, and reconciliation method.

| Gold Parquet Mart (`data/gold/`) | Producing Pipeline | Matching `dbt` Model (`dbt/models/gold/`) | Authoritative Transform | Grain | Reconciliation Method |
|---|---|---|---|---|---|
| `gold_organism_summary.parquet` | `ncbi_medallion.py` | — (Python-only) | Python/DuckDB | `taxgroup_name` (separate isolate vs AST cols) | `SUM(isolate_count) == 2,324,918` |
| `genomic_gene_summary.parquet` | `ncbi_medallion.py` | — (Python-only) | Python/DuckDB | `taxgroup_name × gene_symbol` (incl. zero-hit denom) | `detections <= eligible_isolates`, Wilson CI `[0,1]` |
| `gold_genomic_ncbi.parquet` | `ncbi_medallion.py` | `gold_genomic_ncbi.sql` | Shared DuckDB SQL | `taxgroup_name × year × gene_symbol` (≥10 hits) | Row & count match vs Silver `amr_gene_hits` |
| `gold_gene_sharing.parquet` | `ncbi_medallion.py` | `gold_gene_sharing.sql` | Shared DuckDB SQL | `gene_symbol` across ≥2 taxgroups | Non-causal note, `species_count >= 2` |
| `gold_ncbi_ast_summary.parquet` | `ncbi_medallion.py` | — (Python-only) | Python/DuckDB | `taxgroup_name × antibiotic × year × country_iso3` | `SUM(total_obs_n) == 515,577` |
| `gold_ncbi_ast_annual.parquet` | `ncbi_medallion.py` | `gold_ncbi_ast_annual.sql` | Shared DuckDB SQL | `taxgroup_name × antibiotic × year` | `resistant_n <= tested_definitive_n` |
| `gold_geo_summary.parquet` | `ncbi_medallion.py` | — (Python-only) | Python/DuckDB | `source_name × country_iso3` | Separate `NCBI_ISOLATES` vs `NCBI_AST` rows |
| `gold_coverage_matrix.parquet` | `ncbi_medallion.py` | `gold_coverage_matrix.sql` | Shared DuckDB SQL | `source_name × taxgroup_name` | Missingness & eligibility bounds `[0,100]` |
| `data_coverage.parquet` | `ncbi_medallion.py` | — (Python-only) | Python/DuckDB | `source_name` | Matches `gold_tables.schema.json#data_coverage` |
| `gold_trend_reliability.parquet` | `ncbi_medallion.py` + `ml/anomaly.py` | — (Python-only; statistical loop) | Python `median_mad_v1` | `taxgroup_name × antibiotic × year` | Min 4 yrs, min 30 tested, non-forecasting caveat |
| `gold_benchmark_earsnet.parquet` | `multisource_medallion.py` | `gold_benchmark_earsnet.sql` | Shared DuckDB SQL | `country_iso3 × year × pathogen × antimicrobial` | `0` duplicate keys, `0` arithmetic diff > 1 pp, 8 pathogens |
| `gold_who_gho_amr.parquet` | `multisource_medallion.py` | — (Python-only) | Python/DuckDB | `indicator_code × country_iso3 × year` | Disjoint from `GLASSAMC%`, raw row count match |
| `gold_who_gho_amc.parquet` | `multisource_medallion.py` | — (Python-only) | Python/DuckDB | `indicator_code × country_iso3 × year × category` | Separate consumption domain |
| `gold_glass_amr_sample.parquet` | `glass_parser.py` | `gold_glass_amr_sample.sql` | Shared DuckDB SQL | `country × year × specimen × pathogen × antibiotic` | 41 portal CSVs (`16,154` unique rows: 12/12 2024 matrix + full 5-yr 2020–2024 Bloodstream/SDG + 5 TS), `dbt test` arithmetic |
| `gold_glass_amu_atc4.parquet` | `glass_parser.py` | — (Python-only; XLSX XML) | Python `glass_parser.py` | `country × year × ATC4 × route` | Sum of parsed sheets == `60,591` manifest rows |
| `gold_glass_amu_aware.parquet` | `glass_parser.py` | `gold_glass_amu_aware.sql` | Shared DuckDB SQL | `country × year × AWaRe` | Sum of parsed sheets == `60,591` manifest rows |
| `gold_glass_amu_context.parquet` | `glass_parser.py` | — (Python-only; XLSX XML) | Python `glass_parser.py` | `country × year` contextual population/coverage | Sum of parsed sheets == `60,591` manifest rows |
| `gold_bvbrc_amr_summary.parquet` | `multisource_medallion.py` | `gold_bvbrc_amr_summary.sql` | Shared DuckDB SQL | `antibiotic × standard × method × unit` | `raw == accepted + quarantined`, `SUM == 1,207,585`, `dbt test` denom |
| `gold_card_aro_summary.parquet` | `multisource_medallion.py` | `gold_card_aro_summary.sql` | Shared DuckDB SQL | `amr_gene_family × resistance_mechanism` | Unique non-null composite PK `(ARO Accession, Model ID)` (`6,463` rows; `6,458` distinct AROs, `5` multi-model), restricted McMaster terms |
| `gold_india_icmr_summary.parquet` | `icmr_parser.py` | `gold_india_icmr_summary.sql` | Shared DuckDB SQL | `table_id × organism × specimen_group × antimicrobial × year` | `1,287/1,287` unique, `metric_direction='percent_susceptible'`, max diff `0.095 pp`, `dbt test` |
| `gold_india_icmr_historical.parquet` | `icmr_parser.py` | — (Python-only; PDF cross-report) | Python `icmr_parser.py` | `report_id × table_id × organism × specimen_group × antimicrobial × year` | `2,786/2,786` unique (`45/45` specs: `2024: 1,224`, `2023: 609`, `2022: 870`, `2021: 83`), 2 verbatim typos flagged (`9017/113156`) |
| `gold_microbigge_element_summary.parquet` | `extract_microbigge_bigquery.py` | `gold_microbigge_element_summary.sql` | Shared DuckDB SQL | `taxgroup_name × element_symbol × drug_class × amr_method` | `10,769` rows (`scope='core'`, ≥20 hits), coverage/identity `[0, 100]` |
| `gold_contig_cooccurrence.parquet` | `extract_microbigge_bigquery.py` | `gold_contig_cooccurrence.sql` | Shared DuckDB SQL | `taxgroup_name × gene_a × gene_b` (descriptive non-causal) | `8,456` rows (`gene_a < gene_b`, ≥50 shared contigs), `dbt test` canonical |

**Summary:** `23` Gold Parquet marts total · **`12`** covered by executed `dbt/models/gold/*.sql` models (with `schema.yml` + 4 singular SQL invariant tests) · `11` intentionally Python-authoritative (statistical loops, XLSX XML, PDF cross-report extraction, or thin single-source rollups).
