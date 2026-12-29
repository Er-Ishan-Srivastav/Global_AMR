# Stage Iteration Log

**Current phase:** Phase 0 Complete — Entering Wave 1 Implementation  
**Platform baseline status:** Verified (`develop` @ `ceb837b`, `main` @ `71b5d9f`)  
**Production status:** Not yet production-deployed (Wave 1 real-data, dbt, benchmark & public serving pending)  
**Integration branch:** `develop`  
**Release branch:** `main`

## Phase 0 completion ledger

- [x] Compared repository, starter archive and revised zero-cost/no-credit-card proposal.
- [x] Migrated Lakehouse storage from archived MinIO / card-gated R2 to digest-pinned **SeaweedFS** (`weed mini`: S3 + Iceberg REST) and **Hugging Face Datasets** (`hf://`) (PR #10).
- [x] Implemented and unit-tested real-shape ingestion adapters for WHO GLASS, ECDC EARS-Net (strict integer + ISO-2/name -> ISO-3 mapping & quarantine), NCBI Isolates / MicroBIGG-E, and multi-format SHA-256 provenance registration (PR #11, PR #13).
- [x] Audited and registered the 50,000-isolate real NCBI cohort (`ncbi_isolates_browser_50k`) in `docs/source_manifest.csv` (`0` genotype count mismatches).
- [x] Hardened security: loopback `127.0.0.1` bindings, 3-role least-privilege SeaweedFS IAM + S3 Tables bucket policy, removal of arbitrary DuckDB SQL (`query_gold`), startup fail-fast validation, and unified relative-path publisher allowlist with symlink rejection (PR #12, PR #13).
- [x] Verified live Gate G2 Spark 3.5 -> SeaweedFS Iceberg v2 write, commit, restart persistence (`snapshot_id=7060913791441468657`), and cleanup (recorded in `docs/PHASE0_ACCEPTANCE_EVIDENCE.md`).
- [x] Verified CI (`ruff check .`, `ruff format --check .`, unit + contract tests, isolated mock pipeline + fail-closed HF dry-run, Compose profile validation, `npm ci`, `tsc --noEmit`, Vite build) and protected `main`/`develop` branch policy.
- [x] Promoted verified Phase 0 baseline from `develop` to `main` (PR #14).

## Wave 1 active backlog (required before production)

- [ ] Freeze real WHO GLASS (AMR + AMC), ECDC EARS-Net, matched MicroBIGG-E, CARD/ARO, and WHONET snapshots in `docs/source_manifest.csv` (P2/P3).
- [ ] Run end-to-end real-source Bronze -> Silver -> Quarantine persisted to SeaweedFS Iceberg tables (P4).
- [ ] Integrate Great Expectations checkpoints and build all 7 `dbt-duckdb` Gold `.sql` models + `dbt test` (P4).
- [ ] Implement reliability rule engine, Median/MAD, Isolation Forest, and the 6-baseline held-out reversal benchmark in `src/amr_platform/ml/anomaly.py` (P5).
- [ ] Publish first approved real Gold release to Hugging Face Datasets and verify live DuckDB `hf://` API read-through + public frontend deployment (P1/P6).

## Explicit non-claims

Phase 0 completion certifies the reproducible engineering, security, contract, and live Spark-Iceberg infrastructure baseline. It does **not** claim completed real-source epidemiological reconciliation, finished 7-mart dbt SQL, benchmarked anomaly scoring, or live production hosting.

## Change ledger

| Date | Phase | Summary |
|---|---|---|
| 2026-12-23/24 | Day 0 | Repository re-audit and architecture/readiness documentation consolidation. |
| 2026-12-28 | Phase 0 | Stabilized baseline (`93ae2d3`), 50k NCBI Parquet Silver pilot verified. |
| 2026-12-29 | Phase 0 | Merged PR #10 (SeaweedFS/HF), PR #11 (GLASS/EARS-Net/NCBI adapters), PR #12 (hardening + quickstart), PR #13 (loopback/IAM/no-arbitrary-SQL/G2 Spark-Iceberg), PR #14 (`develop` -> `main`). |
