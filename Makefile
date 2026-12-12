.PHONY: setup env-check lint unit-test contract-test test mock pipeline-smoke pipeline app docker-build docker-test docker-mock up

PYTHON ?= python

setup: env-check
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -r requirements.txt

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

# Real stages intentionally return non-zero until the owning workstreams deliver them.
pipeline:
	$(PYTHON) scripts/run_pipeline.py --config config/local.yaml --mode real --stage all

app:
	PYTHONPATH=src streamlit run app/streamlit_app.py

docker-build:
	docker compose build

docker-test: docker-build
	docker compose run --rm --entrypoint bash app -lc "ruff check . && ruff format --check . && pytest tests/unit -q && pytest tests/contract -q"

docker-mock: docker-build
	docker compose run --rm --entrypoint python app scripts/run_pipeline.py --config config/local.yaml --mode mock --stage all

up:
	docker compose up --build
