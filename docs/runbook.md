# Runbook — Day-0 Decoupled Lakehouse + Cloud Hub

## 1. Configure local environment

Copy .env.example to .env and keep all real credentials out of Git. Windows Git Bash requires Python 3.11.x and uses source .venv/Scripts/activate. WSL2 uses source .venv/bin/activate. Do not share a virtual environment across Windows and WSL2.

## 2. Validate code and contracts

~~~bash
python scripts/check_environment.py
ruff check .
ruff format --check .
pytest tests/unit -q
pytest tests/contract -q
python scripts/run_pipeline.py --config config/local.yaml --mode mock --stage all
python scripts/publish_gold.py --config config/local.yaml --dry-run
~~~

The mock generator produces synthetic feature fixtures only. Do not interpret them as AMR surveillance evidence.

## 3. Start local core profile

~~~bash
docker compose --profile core up -d --build
~~~

Expected services:
- API docs: http://localhost:8000/docs
- API health: http://localhost:8000/health
- MinIO console: http://localhost:9001

Start the web application in another terminal:

~~~bash
cd frontend
npm install
npm run dev
~~~

Open http://localhost:5173.

## 4. Optional profiles

- Streaming: docker compose --profile core --profile stream up -d
- Orchestration: docker compose --profile core --profile orchestrate up -d

These are optional and should remain off until the core lakehouse is stable.

## 5. Data and publication controls

Raw source artifacts stay under configured data paths and are never committed. Before acquisition, record source URL, release/version, retrieval date, licence and SHA-256 in docs/source_manifest.csv. Keep clinical, hospital and genomic metrics separate. The R2 publisher refuses a real upload when DATA_MODE=mock unless an explicit controlled-test override is supplied.

## 6. Assistant status

POST /v1/ask currently runs deterministic mock mode. It does not invoke a live LLM or RAG index. It provides source-separation explanations and refuses patient-specific diagnosis or antibiotic prescribing. Connect Qdrant/document retrieval and model providers only after the numeric Gold-query tools and citation checks are verified.
