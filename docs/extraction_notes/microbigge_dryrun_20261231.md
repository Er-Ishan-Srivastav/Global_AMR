# Extraction Note: MicroBIGG-E (`ncbi-pathogen-detect.pdbrowser.microbigge`)

- **Status:** **Live schema verified & dry-run validated (NOT yet downloaded — awaiting quota/cost approval).**
- **Live schema discrepancy found vs PDF playbook:** The playbook SQL references `method`, `pct_coverage_of_reference`, and `pct_identity_to_reference`, which **do not exist** on the live table. The verified live column names are:
  - `amr_method` (STRING)
  - `pct_ref_coverage` (FLOAT)
  - `pct_ref_identity` (FLOAT)
- **Zero-cost dry-run estimates verified via `bq query --dry_run`:**
  - `SELECT COUNT(*) FROM ncbi-pathogen-detect.pdbrowser.microbigge WHERE type = 'AMR'` → **`583,888,188` bytes (~557 MB)**
  - Full priority-column extract (`WHERE taxgroup_name = 'Klebsiella pneumoniae' AND type = 'AMR'`) → **`11,919,309,275` bytes (~11.1 GB)**
  - Full priority-column extract (`WHERE taxgroup_name = 'E.coli and Shigella' AND type = 'AMR'`) → **`11,919,309,275` bytes (~11.1 GB)**
- **Next step:** Run per-organism extraction explicitly with `--maximum-bytes-billed` once approved within your BigQuery Sandbox / monthly 1 TB free tier.
