#!/usr/bin/env bash
# Start the API from the repository root:  bash backend/run_local.sh
# Everything defaults to the in-memory store and the demo fixtures, so no
# database and no model server are needed.
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="${PYTHONPATH:-}:$(pwd)"
exec python3 -m uvicorn app.main:app --app-dir backend --host "${HOST:-127.0.0.1}" --port "${PORT:-8000}" "$@"
