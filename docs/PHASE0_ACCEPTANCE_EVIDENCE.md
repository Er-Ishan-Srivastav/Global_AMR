# Phase 0 Acceptance Evidence Record

**Verification date:** 2026-12-29  
**Verified integration commit (`develop`):** `ceb837bf61efb4fe38863c4196354baacf81615a` (PR #13)  
**Verified baseline promotion (`main`):** `71b5d9fc4efeb3b4a1cdf4f57188684f91d8722a` (PR #14)  
**Classification:** **Phase 0 Platform Baseline Complete — Wave 1 Implementation Active (Not Production-Deployed)**

---

## 1. Capability Classification Matrix

| Capability | Status | Evidence |
|---|---|---|
| Python 3.11.18 + Temurin JDK 17 + Node 22 CI | **CI-verified** | GitHub Actions CI (`ruff check .`, unit/contract tests, isolated mock pipeline, `npm ci`, `tsc --noEmit`, `vite build`) |
| Loopback binding + 3-role least-privilege SeaweedFS IAM | **Locally runtime-verified** | `docker-compose.yml` (`127.0.0.1` binds); `scripts/smoke_b1_seaweedfs.py` verifies `amr_api_reader` blocked from S3 `PutObject`/`DeleteObject` and Iceberg `CreateNamespace` (HTTP `403`), and `amr_spark_writer` blocked from `PutTableBucketPolicy` (HTTP `403`) |
| Arbitrary SQL removal & non-local startup fail-fast | **CI-verified** | `query_gold` removed from `duckdb.py`; `validate_runtime_security()` blocks insecure CORS, dev S3 credentials, and mock mode in `AMR_ENV=production` |
| Live Gate G2: PySpark 3.5 -> SeaweedFS Iceberg v2 commit & restart persistence | **Locally runtime-verified** | `scripts/verify_spark_iceberg_seaweedfs.py` (`--phase write`, `docker compose restart seaweedfs`, `--phase verify-persist`, `--phase cleanup`) |
| Unified release-publisher allowlist & synthetic metadata block | **CI-verified** | `scripts/publish_gold.py` enforces identical relative-path allowlist for local & Hugging Face, blocks symlinks/traversal, strips absolute machine paths |
| Real-shape adapters (WHO GLASS, ECDC EARS-Net, NCBI/MicroBIGG-E, ISO-3 geo) | **Unit-tested** | 50k NCBI Parquet audited (`50,000` unique `target_acc`/`asm_acc`, `0` genotype mismatches) and stamped in `docs/source_manifest.csv` |
| Full WHO GLASS + EARS-Net + CARD/ARO provenance & reconciliation | **Wave 1 pending** | Only `ncbi_isolates_browser_50k` is registered in `docs/source_manifest.csv` to date |
| Complete 7 `dbt-duckdb` Gold `.sql` models + Great Expectations checkpoints | **Wave 1 pending** | `dbt/` currently contains project/schema config only; PyArrow/Pandera checks active |
| Reliability rule engine & 6-baseline held-out reversal benchmark (`ml/anomaly.py`) | **Wave 1 pending** | Wilson 95% CI verified; `ml/anomaly.py` remains a Wave 1 deliverable |
| Live Hugging Face Dataset publication & public API/frontend deployment | **Wave 1 pending** | Dry-run and allowlist verified; live public upload & Vercel/Render deploy pending real Gold marts |

---

## 2. Recorded Local Gate G2 Persistence Evidence (2026-12-29T05:56Z)

Exact commands executed against digest-pinned SeaweedFS (`chrislusf/seaweedfs@sha256:99e4fa17c0e5e449e75faa67957a6216b4c342f9c5ab868474c25d5f028c3aef`):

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

Observed snapshot survival across `global_amr-seaweedfs-1` container restart:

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

---

## 3. Explicit Non-Claims

Passing Phase 0 gates proves a secure, reproducible, Iceberg-capable developer and CI baseline. It does **not** certify full real-source epidemiological reconciliation, completed dbt Gold marts, benchmarked reliability scoring, or production public deployment. Those remain gated Wave 1 deliverables prior to production release.
