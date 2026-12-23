# Cloud serving deployment notes

## Separation of concerns

The local workstation lakehouse is the source-processing environment. The web deployment should consume only validated, versioned Gold artifacts and public metadata. Do not expose the MinIO console, REST Catalog, raw data folders or local model server to the public internet.

## Cloudflare R2 publication

1. Create a private R2 bucket and an access key with only the permissions required for the project bucket.
2. Configure R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY and R2_BUCKET in the trusted API/publishing runtime.
3. Keep GOLD_STORAGE_BACKEND=local until the private test-bucket publish has passed.
4. Run the publisher dry-run and review release_metadata.json and checksums.
5. Set DATA_MODE=real only after the source adapters and Gold validation are complete.
6. Publish with make publish-gold. Never publish synthetic fixtures to a public bucket; the script blocks this unless an explicit test override is supplied.

R2 keys must never be placed in VITE_* variables or shipped to the browser.

## API hosting

Deploy the FastAPI service on a container-capable host that can reach the R2 endpoint. Configure:
- CORS_ORIGINS to the exact frontend origin(s).
- GOLD_STORAGE_BACKEND and R2 environment values.
- LLM_PROVIDER=mock until a live model is configured and its refusal/evidence tests pass.
- HTTPS, request rate limits, health checks and least-privilege credentials.

The API currently exposes a local synthetic Gold-feature DuckDB query path. R2-backed read-through of production Gold Parquet is a separate integration task and must be tested before claiming the online API is using R2.

## Frontend hosting

Build the React application from the frontend/ directory and configure VITE_API_BASE_URL to the deployed API HTTPS origin. Deploy to Vercel or Cloudflare Pages. The Vercel SPA rewrite is defined in frontend/vercel.json.

## Cost and availability

Do not promise a permanent zero-cost deployment. Provider free tiers, request limits, egress rules and pricing can change. Re-check current platform terms before making the public service available.
