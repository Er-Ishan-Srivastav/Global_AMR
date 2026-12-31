# BV-BRC Genome AMR acquisition

**Status:** extractor implemented; no complete BV-BRC snapshot is claimed downloaded by this commit.

## Source and grain

- Official collection: `genome_amr`
- API documentation: https://www.bv-brc.org/api/doc/genome_amr
- API endpoint: https://www.bv-brc.org/api/genome_amr/
- Grain: one BV-BRC genome-AMR record. Do not assume one record per genome; multiple antibiotics, evidence types, and computational methods may create multiple records.
- Primary key: `id`.
- The API supports RQL `select`, `sort`, and `limit(COUNT,START)`; extraction explicitly filters `public=true`, sorts by `+id`, and uses bounded offset pages.
- Selected fields are schema-verified against the documented `genome_amr` attributes: phenotype/evidence/source, laboratory method and measurement, computational method/version, breakpoint standard, genome and antibiotic identifiers, and timestamps.
- BV-BRC also distributes release-level metadata and laboratory AMR phenotype data through its FTPS release notes. See https://www.bv-brc.org/docs/quick_references/ftp.html.

## Run from Git Bash

First perform a small connectivity/schema sample:

```bash
python scripts/download_bvbrc_genome_amr.py --sample-only --page-size 10
```

After reviewing the sample, estimate local disk capacity and choose an explicit cap:

```bash
python scripts/download_bvbrc_genome_amr.py \
  --execute \
  --max-records 25000000 \
  --page-size 5000 \
  --snapshot-date 2026-12-31
```

The 25-million cap is an API ceiling documented for download-style queries, not a promise that the collection contains that many records or that the machine has enough disk. Start with a small cap if the complete size is unknown. The extractor fails rather than silently truncating if records remain at the selected cap.

## Output and integrity

- Raw snapshot: `data/raw/bvbrc/bvbrc_genome_amr_YYYYMMDD.jsonl`
- Metadata sidecar: same stem with `.metadata.json`
- SHA-256 is computed before finalization.
- Existing snapshots are immutable; the script refuses overwrite.
- Interrupted partial files are retained only if the process is terminated externally; inspect/delete them manually before retrying.
- Raw data and sidecars are excluded from Git. Register only after reviewing the source terms and row/schema profile.

## Provenance and licensing

BV-BRC records may aggregate source data from NCBI BioSample, antibiograms, research studies, and computational prediction pipelines. Preserve each record's evidence, source, method and method version. Do not merge predicted phenotypes with measured AST without an explicit evidence dimension. Do not assume that the entire BV-BRC export is under one blanket redistribution licence; review upstream source attribution and BV-BRC terms before redistribution.
