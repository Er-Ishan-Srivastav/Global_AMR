# Phase 0 Acceptance Evidence Record

**Verification date:** 2026-12-29  
**Current integration baseline (develop):** `aa3e909d2c4a9bfd344c99a1142bea24fbed6d8a` (promoted by PR #23)  
**Current release baseline (main):** `9095699db7ed2ae31df0e0aed5367ba26292603e` (PR #23 merge)  
**Classification:** **Phase 0 Platform Baseline Complete and Frozen — GO for Wave 1 (Not Production-Deployed)**

> Commit references distinguish the verified development baseline from its subsequent promotion to main. The latest successful CI evidence is attached to the develop PR head: CI run `52480575421` and branch-policy run `52480575378`. These are PR checks, not separate post-merge push runs on main.

---

## 1. Capability Classification Matrix

| Capability | Status | Evidence |
|---|---|---|
| Python 3.11.18 + Temurin JDK 17 + Node 22 CI | **CI-verified on develop** | GitHub Actions CI (Ruff lint/format, unit and contract tests, isolated mock pipeline, Compose profile validation, npm ci, TypeScript and Vite build) |
| Loopback binding + 3-role least-privilege SeaweedFS IAM | **Locally runtime-verified** | docker-compose.yml loopback host bindings; scripts/smoke_b1_seaweedfs.py checks API reader write/delete/create denials and Spark writer policy-escalation denial |
| Arbitrary SQL removal & non-local startup fail-fast | **Implemented; CI-validated** | query_gold removed from DuckDB serving surface; runtime security validation rejects insecure production configuration |
| Live Gate G2: PySpark 3.5 -> SeaweedFS Iceberg v2 commit & restart persistence | **Locally runtime-verified** | scripts/verify_spark_iceberg_seaweedfs.py write, restart, verify-persist and cleanup sequence |
| Unified release-publisher allowlist & synthetic metadata block | **CI-validated** | scripts/publish_gold.py applies relative-path allowlisting, symlink/traversal protections and synthetic publication safeguards |
| Real-shape adapters (WHO GLASS, ECDC EARS-Net, NCBI/MicroBIGG-E, ISO-3 geo) | **Unit-tested** | 50k NCBI Parquet cohort audited (50,000 unique target/assembly accession records; zero reported genotype count mismatches) and registered in docs/source_manifest.csv |
| Full WHO GLASS + EARS-Net + CARD/ARO provenance & reconciliation | **Wave 1 pending** | Only ncbi_isolates_browser_50k is registered in the source manifest |
| Complete 7 dbt-duckdb Gold SQL models + Great Expectations checkpoints | **Wave 1 pending** | dbt project/schema configuration exists; canonical SQL marts and Great Expectations checkpoints remain Wave 1 |
| Reliability rule engine & 6-baseline held-out reversal benchmark | **Wave 1 pending** | Wilson 95% CI/confidence-tier foundation exists; anomaly engine and benchmark remain Wave 1 |
| Live Hugging Face Dataset publication & public API/frontend deployment | **Wave 1 pending** | Publisher dry-run and safeguards are verified; live release and public deployment remain Wave 1 |

## 2. Recorded Local Gate G2 Persistence Evidence

The recorded verification used digest-pinned SeaweedFS (chrislusf/seaweedfs@sha256:99e4fa17c0e5e449e75faa67957a6216b4c342f9c5ab868474c25d5f028c3aef).

The documented sequence:

```bash
docker compose --profile core up -d --build
docker compose --profile core exec \
  -e SEAWEED_ADMIN_ACCESS_KEY=amr_local_admin_key \
  -e SEAWEED_ADMIN_SECRET_KEY=amr_local_admin_secret_change_me \
  api python scripts/init_seaweedfs_table_policy.py
docker compose --profile core exec api python scripts/smoke_b1_seaweedfs.py
docker compose --profile core exec api python scripts/verify_spark_iceberg_seaweedfs.py --phase write
docker compose --profile core restart seaweedfs
docker compose --profile core exec api python scripts/verify_spark_iceberg_seaweedfs.py --phase verify-persist
docker compose --profile core exec api python scripts/verify_spark_iceberg_seaweedfs.py --phase cleanup
```

Observed snapshot survival across the global_amr-seaweedfs-1 container restart:

```json
{
  "table": "lakehouse.amr_g2_verify.clinical_smoke",
  "row_count": 3,
  "schema_columns": [
    "country_iso3",
    "year",
    "pathogen",
    "antibiotic_class",
    "resistant_count",
    "tested_count"
  ],
  "snapshot_count": 1,
  "latest_snapshot_id": 7060913791441468657,
  "latest_operation": "append"
}
```

## 3. CI Evidence and Scope

Successful GitHub Actions runs associated with the verified develop integration commit 3e1ab22f57d0fed36c810d27a6c838b871d493f6:

- [CI run #41](https://github.com/Er-Ishan-Srivastav/Global_AMR/actions/runs/52465297074) — success.
- [Branch policy run #19](https://github.com/Er-Ishan-Srivastav/Global_AMR/actions/runs/52465297160) — success.

No separate workflow run was returned for final main promotion commit 5f7ffcedc077310a374719b003d12f461d52abbd during this audit. The successful checks above are therefore attributed to the development integration commit only.

## 4. Governance Closeout

- PR #14 and PR #16 are merged.
- No submitted review records were returned for PR #14 or PR #16 during the audit. This is recorded as an evidence gap; no reviewer approval is inferred or backfilled.
- The repository pull-request template retains required per-PR validation and reviewer checklists. Those checklists must be completed on future pull requests; they are not evidence that the historical PRs received reviews.
- The long-lived branch model remains develop for integration and main for release. The final promotion is recorded as PR #16; branch refs are not claimed to point to the same commit.
- Six contributor branches remained at audit time. Their deletion is housekeeping and is not a technical Phase 0 blocker. Delete only after confirming no unpushed or unique work.

## 5. Explicit Non-Claims

Phase 0 completion certifies a reproducible, locally executable, security-hardened and CI-validated engineering baseline, including the documented local Spark/Iceberg persistence gate.

It does **not** certify:
- Full real-source epidemiological reconciliation.
- Completed Bronze -> Silver -> Quarantine processing for all intended sources.
- Seven completed Gold dbt marts or Great Expectations checkpoints.
- A benchmarked reliability/anomaly engine.
- Live public Hugging Face publication or production hosting.
- Production security, load, penetration, backup/restore or disaster-recovery acceptance.

These are subsequent Wave 1 or production-release gates, not reasons to reopen the Phase 0 architecture baseline.
\n\n## 5. Repository consistency audit — 2026-12-29\n\n- `main` and `develop` each contain 170 tracked files with identical path sets at the audit baseline.\n- Latest release promotion: PR #23, merge commit `9095699db7ed2ae31df0e0aed081f70ed06a45671` (see repository PR record for canonical SHA).\n- Latest PR checks: CI `52480575421` and Branch policy `52480575378`, both successful on develop PR head `aa3e909d2c4a9bfd344c99a1142bea24fbed6d8a`.\n- Human approval enforcement remains an administrator action: the active main/develop rulesets currently require zero approving reviews. Do not claim one human approval is enforced until corrected and re-audited.\n- Remote contributor/documentation branches require cleanup after confirming their work is integrated; this evidence record does not assert they have been deleted.\n