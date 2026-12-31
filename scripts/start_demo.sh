#!/usr/bin/env bash
# Turnkey local launcher for Global AMR Data Hub (Linux / WSL2 / macOS).
set -euo pipefail

DATA_MODE="${DATA_MODE:-real}"
API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-5173}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UVICORN="${REPO_ROOT}/.venv/bin/uvicorn"

if [[ ! -x "${UVICORN}" ]]; then
  echo "ERROR: Missing ${UVICORN}. Create .venv and install requirements.txt first." >&2
  exit 1
fi
if [[ "${DATA_MODE}" == "real" && ! -f "${REPO_ROOT}/data/gold/multisource_dq_scorecard.json" ]]; then
  echo "ERROR: DATA_MODE=real requires data/gold/multisource_dq_scorecard.json (run scripts/run_multisource_dq.py or set DATA_MODE=mock)." >&2
  exit 1
fi

cleanup() {
  echo "Stopping Global AMR Data Hub services..."
  [[ -n "${API_PID:-}" ]] && kill "${API_PID}" 2>/dev/null || true
  [[ -n "${WEB_PID:-}" ]] && kill "${WEB_PID}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Starting Global AMR Data Hub (DATA_MODE=${DATA_MODE})"
echo "  API / OpenAPI: http://127.0.0.1:${API_PORT}/docs"
echo "  Dashboard UI:  http://localhost:${WEB_PORT}"

DATA_MODE="${DATA_MODE}" PYTHONPATH="${REPO_ROOT}/src" \
  "${UVICORN}" amr_platform.serving.api:app --host 127.0.0.1 --port "${API_PORT}" &
API_PID=$!

(cd "${REPO_ROOT}/frontend" && npm run dev -- --port "${WEB_PORT}") &
WEB_PID=$!

wait "${API_PID}" "${WEB_PID}"
