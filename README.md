# EinsteinML

Einstein is a course-grounded study assistant. It helps you prepare for assignments, exercise presentations, and exams by building a study path from your current knowledge and the topics your course actually requires. The knowledge graph stays curated; the relevant learning path changes as you demonstrate what you know and what you need next.

```
scripts/setup.sh          # uv sync + pnpm install + .env
echo A > .agent-role      # or B: see AGENTS.md
scripts/dev.sh            # http://localhost:5173  (API on :8000/api, docs at :8000/docs)
```

LLM credentials: set `EINSTEIN_PROVIDER` and the matching `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or `XAI_API_KEY` in `.env`. Without credentials, the app uses offline fallbacks where available.

- **Working with coding agents:** [AGENTS.md](AGENTS.md) (also loaded via CLAUDE.md)
- **Product direction and working plan:** [docs/PLAN.md](docs/PLAN.md)
- **Moodle connection setup:** [docs/MOODLE_SETUP.md](docs/MOODLE_SETUP.md)
- **Live status:** [status/A.md](status/A.md), [status/B.md](status/B.md)
