#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
[[ -f .env ]] || cp .env.example .env
(cd backend && uv sync)
(cd frontend && pnpm install)
chmod +x scripts/*.sh
[[ -f .agent-role ]] || echo "Next: echo A > .agent-role   (or B), see AGENTS.md"
