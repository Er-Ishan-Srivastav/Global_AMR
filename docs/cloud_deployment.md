# Cloud serving deployment notes

## Separation of concerns

The local workstation lakehouse is the source-processing environment. The public web deployment consumes only validated, versioned, allowlisted Gold artifacts and provenance metadata. Never expose SeaweedFS (`:8333`, `:8181`, `:8888`, `:9333`), raw data folders, or local Ollama servers to the public internet.

## Hugging Face Datasets (`hf://`) publication — Zero Credit Card

1. Create a public (or gated) Hugging Face Dataset repository (e.g., `<org>/global-amr-gold`) and a write-scoped `HF_TOKEN`.
2. Configure `HF_DATASET_REPO` and `HF_TOKEN` only in the trusted local publishing environment (never commit secrets and never place tokens in `VITE_*` browser variables).
3. Keep `GOLD_STORAGE_BACKEND=local` until a real-source release passes all contract, quality, and reconciliation checks.
4. Run a fail-closed dry run first:
   ```bash
   DATA_MODE=real PYTHONPATH=src python scripts/publish_gold.py \
     --gold-dir data/gold --target huggingface --hf-prefix v1 --dry-run
   ```
5. `scripts/publish_gold.py` enforces an explicit allowlist of approved Gold Parquet marts and `dq_scorecard.json`, verifies Parquet metadata is not marked `synthetic`, writes SHA-256 `source_manifest.csv` and `release_metadata.json`, and uploads via `huggingface_hub.HfApi`.

## API hosting

Deploy the lightweight Zone B serving image (`Dockerfile.api` — zero JDK/PySpark, pre-installed DuckDB `httpfs`) via the included Render Blueprint (`render.yaml`) or any zero-cost container host (Render, Railway, Hugging Face Spaces Docker). Configure:
- `CORS_ORIGINS` set to the exact frontend HTTPS origin(s).
- `GOLD_STORAGE_BACKEND=huggingface`, `HF_DATASET_REPO=<org>/global-amr-gold`, `HF_DATASET_PREFIX=v1`, and optional `HF_TOKEN` (if private).
- `DATA_MODE=real` only after approved real Gold tables are live on Hugging Face.
- `DUCKDB_MEMORY_LIMIT=256MB` for free 512 MB RAM containers.
- DuckDB serving queries run strictly through allowlisted Parquet URIs (`query_allowlisted_gold`) with `LocalFileSystem` and community extensions disabled when using remote backends.

## Frontend hosting

Build the React 19 / Vite application from `frontend/` and configure `VITE_API_BASE_URL` to the deployed API HTTPS origin. Deploy to Vercel Hobby (`frontend/vercel.json` handles SPA routing) or Cloudflare Pages (`frontend/public/_redirects` handles SPA routing).

## Cost and availability

Provider free tiers, request limits, and cold-start behavior can change. Verify current platform quotas and test live `/health` + `/v1/gold/clinical` latency before public launch.
