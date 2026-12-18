#!/usr/bin/env bash
# Fast checks run by sync.sh and CI. Keep the total under 60 s.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

echo "== backend tests"
(cd backend && uv run --quiet pytest -q)

echo "== frontend typecheck + build"
if [[ ! -d frontend/node_modules ]]; then (cd frontend && pnpm install --frozen-lockfile --silent); fi
(cd frontend && pnpm --silent run build)

echo "== checks passed"
