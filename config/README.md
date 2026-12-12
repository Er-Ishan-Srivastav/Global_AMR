# Shared configuration and dimensions

`local.yaml` is the canonical source for project data paths, Spark settings (including the
`4g` driver cap), pilot filters, and optional-scope switches. `.env.example` contains only
supported environment overrides for local/container launches; copy it to `.env` and do not
commit `.env`.

Dimension files are versioned pilot lookup tables:

- `dim_country_iso3.csv`: ISO-3 keys for the countries represented in the starter fixtures.
  This is deliberately a pilot subset, not a complete ISO-3166 reference table. Unmapped
  source country values must be quarantined for review, not guessed.
- `dim_organism_taxonomy.csv`: stable project IDs mapped to the NCBI Taxonomy identifiers for
  the two pilot organisms.
- `dim_antibiotic_class.csv`: curated generic-antibiotic-to-class mappings for the two pilot
  classes. New synonyms require producer/consumer review before addition.

All three tables use `pilot-v1`; update the version and record the change in the PR when a
mapping changes. The project must not silently infer genotype/phenotype equivalence.
