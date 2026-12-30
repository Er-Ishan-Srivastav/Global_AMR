# Global AMR — Demo Branch Progress & Data Acquisition Status

**Snapshot timestamp:** 2026-12-31 01:37:37 IST (UTC+05:30)  
**Repository:** `Er-Ishan-Srivastav/Global_AMR`  
**Branch:** `demo`  
**Implementation mode:** Independent, self-contained implementation by Ishan Srivastav  
**Scope note:** This status describes the solo `demo` track. It does not imply that work on `develop` or `main` has been changed or that team-owned source collection is complete.

---

## 1. Executive status

The demo has moved beyond architecture-only work. It has a working Phase 0 engineering foundation, tested backend/frontend build paths, a complete all-organism NCBI acquisition workflow, and locally downloaded NCBI isolate and AST snapshots.

**The NCBI acquisition is downloaded. A bounded BV-BRC Genome AMR extractor and tests have now been added to `demo`; the API sample and full local snapshot have not yet been executed. The complete multi-source demo dataset collection is not yet complete.** The remaining source families must be acquired, profiled, registered and integrated before the demo can be called a self-contained, multi-source AMR evidence implementation.

## 2. Work completed in the demo track

### Platform and repository foundation
- Phase 0 architecture and engineering baseline established in the repository.
- Local lakehouse foundation uses SeaweedFS object storage, Iceberg REST/catalog integration, Parquet and Spark.
- Backend/API, data contracts, source-adapter foundations, validation utilities and frontend application are present.
- Security foundations include loopback-bound services, least-privilege storage policy and fail-closed publication safeguards.
- Docker Compose profiles were inspected for `core`, `mlops`, `orchestrate` and `stream`; this inspection is not evidence that every profile was started and runtime-accepted during this demo session.

### Local development and quality checks
- Python 3.11 virtual environment activated and verified.
- Node.js 22.16.0 / npm 10.9.2 selected successfully after correcting Git Bash PATH precedence so the standalone Node 24 installation no longer shadows the NVM-managed runtime.
- Frontend `npm ci` completed; `npm audit --omit=dev` reported zero vulnerabilities.
- Frontend TypeScript check and Vite production build completed successfully.
- Vite emitted a large-chunk advisory for the approximately 1.37 MB minified JavaScript bundle; the build itself succeeded.
- Backend Ruff checks passed.
- Backend test suite: **77 passed**.
- `pip check`: no broken requirements.
- One Starlette/AnyIO deprecation warning was observed in the Python 3.11 environment; it did not fail the tests.

### BV-BRC acquisition implementation
- Added `scripts/download_bvbrc_genome_amr.py` for the public `genome_amr` API collection.
- Extractor uses documented RQL `select`, unique-key sorting (`+id`) and bounded offset pagination.
- Requires an explicit `--execute` and `--max-records` cap; supports a non-persistent `--sample-only` connectivity check.
- Writes immutable JSONL snapshots and metadata sidecars with row counts and SHA-256; refuses overwrite and fails on silent truncation.
- Added unit tests for query construction, response parsing and input bounds. Tests have been committed but not run in this hosted GitHub editing session.
- Documented the acquisition workflow in `docs/BV_BRC_ACQUISITION.md`.

### NCBI complete-organism acquisition implementation
- Removed the original ten-organism acquisition restriction.
- Confirmed the live BigQuery table schema and corrected SQL to match available fields.
- Added dry-run scan estimates and an explicit maximum-bytes-billed safeguard.
- Added incremental/paginated result retrieval, Parquet writing, immutable output protection, checksums, metadata sidecars and completed-job recovery.
- Added a relational audit that classifies AST-to-isolate assembly linkage without dropping observations or modifying the raw AST snapshot.
- Fixed Windows Parquet nullability and SQLite temporary-file cleanup issues through the demo-targeted PR sequence.

## 3. NCBI data actually downloaded

**Source:** `ncbi-pathogen-detect.pdbrowser.isolates`  
**Snapshot label:** `2026-12-30`  
**Taxonomic scope:** all groups returned by the source queries; no ten-group allowlist.

| Dataset | Downloaded rows | Coverage | Local artifact |
|---|---:|---:|---|
| Assembly-backed isolates | 2,324,918 | 128 taxonomic groups | `data/raw/ncbi/ncbi_isolates_20261230.parquet` |
| AST observations | 515,577 | 60 taxonomic groups | `data/raw/ncbi/ncbi_ast_20261230.parquet` |

The isolate query applies `asm_acc IS NOT NULL`, not an organism filter. Eligible isolates with zero or null AMR genotype findings are retained. AST is observation-grain: multiple antibiotic/phenotype observations may belong to one isolate, and AST observations without an assembly accession are retained.

### Isolate extraction evidence
- BigQuery job: `1e25f497-4935-4f9d-9a40-ffaee9a4fed6`
- BigQuery reported rows: 2,324,918
- Downloaded Parquet rows: 2,324,918
- File size: 290,793,884 bytes
- SHA-256: `30b22b391d343c245ecac4f7540d277241b0e4a76d3aa6465dd59a350b3ba891`
- Retrieval: paginated BigQuery REST results; 884 pages.

### AST extraction evidence
- BigQuery job: `b54aba44-a6c5-42b0-b461-dec1d290d4b3`
- Downloaded rows reported by the extraction: 515,577
- The AST extract includes all available non-empty `AST_phenotypes` observations across source taxonomic groups and does not impose the isolate assembly filter.

### Relational audit interpretation
- The audit preserves all AST observations in a separate classified derivative.
- Assembly-link status distinguishes matched assembly accessions, AST rows without assembly accessions, and assembly accessions absent from the isolate snapshot.
- Latest audit review found that distinct AST assembly accessions represented in the isolate snapshot reconcile; AST records without assembly accessions remain unlinked by design and must not be discarded or force-matched using target/BioSample identifiers.
- This is a linkage result, not proof that every AST observation has an assembly-level match.

Raw Parquet files and generated metadata/audit artifacts remain local and must not be committed to Git. The repository source manifest on `demo` still contains only the historical Phase 0 50K NCBI fixture at the time of this status snapshot; the two new complete snapshots still need formal provenance registration.

## 4. Remaining data acquisition for the self-contained demo

The solo demo must acquire and document its own source data. It must not assume that the team members' separate assignments will supply its local datasets.

| Source family | Demo status at timestamp | Required next action |
|---|---|---|
| NCBI Pathogen Detection — Isolates | **Downloaded** | Finish profiling, zero-hit denominator audit, provenance and manifest registration. |
| NCBI Pathogen Detection — AST | **Downloaded** | Finish phenotype/antibiotic profiling, relational audit review, provenance and manifest registration. |
| BV-BRC Genome AMR | Extractor committed; not yet downloaded | Run sample check, review actual response fields, then execute a capacity-bounded snapshot and profile it. |
| WHO GLASS-AMR | Not yet evidenced as downloaded | Obtain the public release files, document release/year/country/organism/drug coverage and licence/terms. |
| WHO GLASS-AMC | Not yet evidenced as downloaded | Acquire separately from AMR; preserve consumption units, population denominators and reporting periods. |
| ECDC EARS-Net | Not yet evidenced as downloaded | Obtain the public annual surveillance release and its metadata; preserve isolate/tested/resistant denominators and reporting scope. |
| ICMR / NCDC India evidence | Not yet evidenced as downloaded | Inventory public reports and machine-readable tables; record document-level provenance and extraction limitations. |
| CARD / ARO reference data | Not yet evidenced as downloaded | Acquire a versioned reference release and verify licence/redistribution terms before use. |
| MicroBIGG-E | Not yet evidenced as downloaded | Plan as a genomic enrichment source after the NCBI baseline; assess download size, schema, access and licence. |
| Vivli ATLAS | **Conditional / access-controlled** | Not a guaranteed public download. Requires approved access and applicable data-use terms; do not block the public-data demo on it. |

**Important:** the list above is the self-contained demo acquisition backlog, not a claim that all these sources are equally available, free to redistribute, or required to be merged into one analytical table. Clinical AMR, AMC, genomic evidence and reference catalogues must retain separate grains and denominators.

## 5. Data-quality and integration work still required

1. Complete the NCBI isolate profile, including zero-hit isolate counts, accession uniqueness, nulls, duplicates and taxonomic-group distribution.
2. Complete and retain the NCBI AST relational audit report and classified derivative; document linkage categories and observation preservation.
3. Register both complete NCBI snapshots in the source manifest with verified source URL, release/snapshot, retrieval date, exact licence wording, row count and SHA-256.
4. Acquire each remaining public source independently; record its release/version, terms, retrieval method, query/download metadata and checksum.
5. Profile each source before integration. Do not force incompatible reporting periods, organism definitions, antimicrobial naming, populations or denominators into a shared measure.
6. Implement Bronze ingestion only after source acceptance checks pass.
7. Build canonical Silver datasets and explicit mapping/quarantine outputs.
8. Build and validate Gold analytical marts, including denominators, confidence intervals and evidence sufficiency.
9. Connect approved Gold outputs to the governed API and frontend.
10. Verify a clean local setup and a reproducible end-to-end demonstration using the acquired data.

## 6. Branch and governance boundary

- This report is specifically for the `demo` branch.
- NCBI relational audit Windows fixes were merged through PR #32, whose stated target was `demo`.
- PR #31 was the earlier incorrectly targeted attempt and was superseded; PR #32 is the corrected demo-targeted merge.
- Do not promote this solo implementation to `develop` or `main` as part of this work.
- Do not commit raw Parquet snapshots, credentials, local paths, or generated private data artifacts.

## 7. Immediate next milestone

**Complete the self-contained public-data acquisition inventory.** NCBI is the first completed source family. Next, acquire and validate the remaining publicly accessible source families one at a time, beginning with BV-BRC, WHO GLASS-AMR/AMC and ECDC EARS-Net. Treat ICMR/NCDC as document-based evidence where structured releases are unavailable. CARD/ARO and MicroBIGG-E are versioned reference/enrichment datasets. Vivli ATLAS remains conditional on access approval.

The next meaningful completion criterion is not merely that files exist: every acquired source must have a verified release, licence/terms, checksum, schema, coverage profile, provenance record and documented analytical grain.

---

*Status prepared from the demo-branch repository evidence and local execution results available at the timestamp above. “Not yet evidenced as downloaded” means no completed local acquisition was established in this status review; it does not assert that a source is unavailable.*
