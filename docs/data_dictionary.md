# Data dictionary

Complete source-header-to-canonical mappings for the exact NCBI and WHO GLASS extracts selected by the team. The source export may not contain every optional field. Preserve source-native values and mapping provenance.

## Core analytical grains
- `glass_amr`: country × year × organism × antimicrobial × specimen (where reported). Preserve tested/resistant counts and source definition.
- `ncbi_isolate`: one row per isolate, including isolate ID, organism, collection date and precision, country and isolation type where reported.
- `ncbi_amr_hit`: one row per isolate × gene / element finding.
- `feat_country_year`: country × year × organism × antibiotic class. Keep clinical resistance prevalence and genomic gene-detection frequency separate.

## Scientific semantics
- `gene_symbol` / genomic finding is not a clinical resistance percentage.
- Phenotype / AST result must retain the source test definition and interpretation.
- Percentage values must retain numerator/denominator where available.
- Null means unreported / unavailable; zero means measured zero.
- A country/year join is not sufficient by itself: check organism, antimicrobial class, period, specimen and source comparability.
- Report date/geography missingness, quarantine counts and coverage.
- C9 must not contain a required wastewater abundance field. Optional environmental analysis belongs in C7/C11.
