# Team Quickstart — Global AMR Data Hub (Phase 0 -> Wave 1)

Welcome to the **Global AMR Data Hub** engineering baseline. Phase 0 is complete on `develop` and `main`; contributors create scoped feature branches from current `develop`, run the Python `3.11.18` + SeaweedFS Docker stack, and integrate through PRs. CI is required; human approval must be verified in active rulesets before it can be described as enforced.

---

## 1. Sync Your Branch From `develop`\n\nNamed ownership is maintained in `team_workstreams.md`. P1 Ishan; P2 Rutik; P3 Siddhi (Wave 1 genomic ingestion; streaming is conditional); P4 Kshitij; P5 Ankita; P6 Harshavardhan. Follow the workstream register and paired-review matrix rather than assuming role titles imply implementation completion.

GitHub branch policy enforces:
- Feature PRs **must** match `^feature/[a-z0-9][a-z0-9-]*$` and target **`develop`** (never `main`).
- Only `develop` may be merged into `main` after release gates pass.

```bash
git fetch origin --prune
git switch develop
git pull --ff-only origin develop

# Cut a new feature branch (or sync your existing contributor branch)
git switch -c feature/<your-task>
```

---

## 2. Boot, Bootstrap IAM Policy & Verify the Local Core Stack (5 Minutes)

```bash
cp -n .env.example .env 2>/dev/null || true
docker compose --profile core up -d --build
docker compose --profile core ps

# One-shot admin bootstrap: attach least-privilege S3 Tables policy to amr-iceberg
docker compose --profile core exec \
  -e SEAWEED_ADMIN_ACCESS_KEY=amr_local_admin_key \
  -e SEAWEED_ADMIN_SECRET_KEY=amr_local_admin_secret_change_me \
  api python scripts/init_seaweedfs_table_policy.py

# Verify Python 3.11.18, ruff lint/format, tests, and least-privilege SeaweedFS IAM + Iceberg REST
docker compose --profile core exec api bash -c \
  "python --version && ruff check . && ruff format --check . && PYTHONPATH=src pytest -q && python scripts/smoke_b1_seaweedfs.py"

curl -fsS http://127.0.0.1:8000/health
```

**Optional live Spark 3.5 -> SeaweedFS Iceberg persistence verification (Gate G2):**
```bash
docker compose --profile core exec api python scripts/verify_spark_iceberg_seaweedfs.py --phase write
docker compose --profile core restart seaweedfs && sleep 4
docker compose --profile core exec api python scripts/verify_spark_iceberg_seaweedfs.py --phase verify-persist
docker compose --profile core exec api python scripts/verify_spark_iceberg_seaweedfs.py --phase cleanup
```

**Local Loopback URLs (`127.0.0.1` only):**
- FastAPI OpenAPI / Health: `http://127.0.0.1:8000/docs` · `http://127.0.0.1:8000/health`
- SeaweedFS S3 / Iceberg REST: `http://127.0.0.1:8333` · `http://127.0.0.1:8181`
- SeaweedFS Filer / Master UI: `http://127.0.0.1:8888` · `http://127.0.0.1:9333`
- Frontend dev server (`cd frontend && npm ci && npm run dev`): `http://localhost:5173`

---

## 3. Registering Real Raw Datasets (`data/raw/` is Gitignored)

Never commit raw downloads to Git. Place downloaded snapshots in `data/raw/{glass,earsnet,ncbi}/` and stamp their SHA-256 + exact licence into `docs/source_manifest.csv`:

```bash
cp docs/source_manifest.csv data/source_manifest.csv
docker compose --profile core exec api python scripts/register_raw_source.py \
  --raw-file data/raw/<folder>/<file> \
  --source-id <unique_source_id> \
  --source-url "<official_url>" \
  --release-version "<upstream_release>" \
  --licence "<exact_licence_text>" \
  --manifest data/source_manifest.csv
mv data/source_manifest.csv docs/source_manifest.csv
```

---

## 4. Wave 1 Parallel Ownership (P1–P6)

| Role | Wave 1 Deliverables | Reviewer |
|---|---|---|
| **P1 · Platform** | Spark -> SeaweedFS Iceberg medallion wiring, live Hugging Face (`hf://`) Gold release, DuckDB `hf://` API read-through, public deploy | P6 |
| **P2 · Clinical Sources** | Real WHO GLASS (AMR + AMC) & ECDC EARS-Net snapshots, `source_manifest.csv` stamping, ISO-2 -> ISO-3 mapping & reconciliation | P3 |
| **P3 · Genomic Sources** | BigQuery Sandbox MicroBIGG-E (`type='AMR'`, `target_acc`), CARD/ARO & WHONET reference lookups, full 50k cohort denominator checks | P2 |
| **P4 · Medallion & dbt** | Iceberg-backed Bronze/Silver/Quarantine, Great Expectations checkpoints, all 7 `dbt-duckdb` Gold `.sql` models + `dbt test` | P5 |
| **P5 · Reliability Research** | `ml/anomaly.py` (Median/MAD + Isolation Forest), transparent reliability rule engine, held-out EARS-Net/GLASS reversal benchmark vs. 6 baselines | P4 |
| **P6 · Web Hub & QA** | React 19 + Apache ECharts 6.1 pages consuming `docs/serving_contract.md` (maps, coverage matrix, dual-axis %/n, reliability inspector, gene-sharing heatmaps, provenance exports) | P1 |

---

## 5. Non-Negotiable Scientific & Engineering Guardrails

1. **Separate grains:** Never blend WHO GLASS clinical prevalence, ECDC EARS-Net percentages, and NCBI genomic gene-hit frequencies.
2. **Genomic denominators:** Always include all eligible assembled isolates (`asm_acc IS NOT NULL`), including zero-hit isolates.
3. **Null vs. zero / missing specimen:** Preserve `NULL` for missing counts and missing specimen labels; never coerce missing values to `0` or fabricate categories.
4. **No out-of-scope features:** No future forecasting, no wastewater pipelines, no patient PHI, and no clinical prescribing.
5. **Before opening a PR:** Run `ruff check .`, `ruff format --check .`, and `PYTHONPATH=src pytest -q` inside Docker, target **`develop`**, and complete the PR review checklist.
