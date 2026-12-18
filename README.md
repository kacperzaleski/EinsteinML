# EinsteinML

Hackathon project: a gamified ML learning platform. Your semester's courses and assignments become a pixel-art map. An AI tutor teaches the assignments, interviews with an LLM judge find the gaps, a directed concept graph shows what's missing between courses, and daily SRS quizzes keep it fresh.

```
scripts/setup.sh          # uv sync + pnpm install + .env
echo A > .agent-role      # or B: see AGENTS.md
scripts/dev.sh            # http://localhost:5173  (API on :8000/api, docs at :8000/docs)
```

LLM credentials: run `ant auth login` once, or set `ANTHROPIC_API_KEY` in `.env`. Without them everything runs in mock mode.

- **Working with coding agents:** [AGENTS.md](AGENTS.md) (also loaded via CLAUDE.md)
- **Plan and role split:** [docs/PLAN.md](docs/PLAN.md)
- **Live status:** [status/A.md](status/A.md), [status/B.md](status/B.md)
