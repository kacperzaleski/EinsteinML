#!/usr/bin/env bash
# Backend (FastAPI) + frontend (Vite). Ctrl-C stops both.
# Ports: BACKEND_PORT (default: first free from 8000), FRONTEND_PORT (default 5173).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
set -a; [[ -f .env ]] && source .env; set +a

free_port() { local p=$1; while (echo >/dev/tcp/127.0.0.1/$p) 2>/dev/null; do p=$((p + 1)); done; echo $p; }
BACKEND_PORT=${BACKEND_PORT:-$(free_port 8000)}
FRONTEND_PORT=${FRONTEND_PORT:-5173}
export API_URL="http://localhost:$BACKEND_PORT"

trap 'kill 0' EXIT
(cd backend && uv run uvicorn app.main:app --reload --port "$BACKEND_PORT") &
(cd frontend && pnpm dev --port "$FRONTEND_PORT") &
echo "EinsteinML: open http://localhost:$FRONTEND_PORT  (API $API_URL, docs $API_URL/docs)"
wait
