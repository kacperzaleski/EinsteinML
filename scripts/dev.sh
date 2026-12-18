#!/usr/bin/env bash
# Backend on :8000, frontend on :5173 (proxies /api). Ctrl-C stops both.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
set -a; [[ -f .env ]] && source .env; set +a
trap 'kill 0' EXIT
(cd backend && uv run uvicorn app.main:app --reload --port 8000) &
(cd frontend && pnpm dev) &
wait
