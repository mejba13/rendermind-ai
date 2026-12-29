#!/bin/sh
# Runs the API, the worker and the web studio. Press Ctrl+C to stop all three.
set -eu
cd "$(dirname "$0")/.."
docker compose up -d --wait
trap 'kill 0' INT TERM EXIT
(cd backend && exec uv run --no-sync uvicorn rendermind.api:app --host 127.0.0.1 --port 58080) &
(cd backend && exec uv run --no-sync python -m rendermind.worker) &
(cd frontend && exec npm run dev) &
wait
