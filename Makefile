.PHONY: setup env-check lint unit-test contract-test test mock pipeline-smoke pipeline phase0-preflight \
        api frontend-install frontend-dev frontend-build publish-gold \
        docker-build docker-test docker-mock docker-up-core docker-up-stream docker-up-orchestrate docker-down

PYTHON ?= python
GOLD_DIR ?= data/gold

setup: env-check
	@if command -v uv >/dev/null 2>&1; then \
		uv pip install -r requirements.txt; \
	else \
		$(PYTHON) -m pip install --upgrade pip setuptools wheel && $(PYTHON) -m pip install -r requirements.txt; \
	fi

env-check:
	$(PYTHON) scripts/check_environment.py

lint:
	ruff check .
	ruff format --check .

unit-test:
	pytest tests/unit -q

contract-test:
	pytest tests/contract -q

test: unit-test contract-test

mock: pipeline-smoke

pipeline-smoke:
	$(PYTHON) scripts/run_pipeline.py --config config/local.yaml --mode mock --stage all

pipeline:
	@test -n "$(GLASS_CSV)" -a -n "$(NCBI_ISOLATES_CSV)" -a -n "$(NCBI_FINDINGS_CSV)" -a -n "$(SOURCE_RELEASE)" || \
	  (echo "Set GLASS_CSV, NCBI_ISOLATES_CSV, NCBI_FINDINGS_CSV and SOURCE_RELEASE"; exit 2)
	$(PYTHON) scripts/run_pipeline.py --config config/local.yaml --mode real --stage all \
	  --glass-csv "$(GLASS_CSV)" --ncbi-isolates-csv "$(NCBI_ISOLATES_CSV)" \
	  --ncbi-findings-csv "$(NCBI_FINDINGS_CSV)" --source-release "$(SOURCE_RELEASE)"

phase0-preflight:
	$(PYTHON) scripts/phase0_preflight.py

api:
	PYTHONPATH=src uvicorn amr_platform.serving.api:app --reload --host 0.0.0.0 --port 8000

frontend-install:
	cd frontend && npm install

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build

publish-gold:
	$(PYTHON) scripts/publish_gold.py --gold-dir "$(GOLD_DIR)" --output-dir data/releases

docker-build:
	docker compose --profile core build

docker-test: docker-build
	docker compose --profile core run --rm --no-deps --entrypoint bash api -lc \
		"ruff check . && ruff format --check . && pytest tests/unit -q && pytest tests/contract -q"

docker-mock: docker-build
	docker compose --profile core run --rm --no-deps --entrypoint python api \
		scripts/run_pipeline.py --config config/local.yaml --mode mock --stage all

docker-up-core:
	docker compose --profile core up -d --build

docker-up-stream:
	docker compose --profile core --profile stream up -d

docker-up-orchestrate:
	docker compose --profile core --profile orchestrate up -d

docker-down:
	docker compose --profile core --profile stream --profile orchestrate down
