# Extraction Note: MicroBIGG-E (`ncbi-pathogen-detect.pdbrowser.microbigge`)

- **Status:** **Extracted & Integrated (2026-12-31)** via `scripts/extract_microbigge_bigquery.py`.
- **Billing Project:** `sixth-embassy-425013-t4` (within BigQuery 1 TB/month free tier).
- **Total Billed Scan:** **`18,253,611,008` bytes (`17.00 GB`)** across 3 bounded queries with explicit `maximum_bytes_billed` caps.
- **Verified Live Schema Corrections (vs PDF playbook):**
  - `start_on_contig`, `end_on_contig` *(NOT `start` / `stop`)*
  - `amr_method`, `pct_ref_coverage`, `pct_ref_identity` *(NOT `method` / `pct_coverage_of_reference` / `pct_identity_to_reference`)*

## Extracted Snapshots (`data/raw/microbigge/`, Gitignored)

| Source ID | Job ID | Rows | Bytes Billed | SHA-256 | Gold Mart |
|---|---|---:|---:|---|---|
| `microbigge_taxgroup_universe_20261231` | `2e365e01-529d-4c92-8832-007887a3c7e6` | `115` | `4,604,297,216` | `0d7b7475e5ba5279bf6166230c92c5a360a81a535b775080d4c4b89682effb38` | *(universe ref)* |
| `microbigge_element_summary_20261231` | `8f057c4d-a2da-4279-95cd-e090771e2898` | `10,769` | `8,135,901,184` | `ad1c9b691fb7fb3a7f0c7ba6160d3d6e6bf89f0baf7ea4376e20577c4c965d33` | `gold_microbigge_element_summary.parquet` |
| `microbigge_contig_cooccurrence_20261231` | `567818db-b119-4312-8581-a60e9e8c65cf` | `8,456` | `5,513,412,608` | `15f5aecf57c17034fe59b837b7b4ba66477097078aba9151c56f3e07ed8dde93` | `gold_contig_cooccurrence.parquet` |

## Scientific Guardrail

Same-contig co-occurrence pairs (`scope='core'`, `shared_contigs >= 50`, canonical ordering `gene_a < gene_b`) are **descriptive genomic observations only**. They do **not** prove plasmid transfer, clonal spread, or epidemiological transmission.
