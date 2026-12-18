# EinsteinML

Einstein is a course-grounded study assistant. It helps you prepare for assignments, exercise presentations, and exams by building a study path from your current knowledge and the topics your course actually requires. The knowledge graph stays curated; the relevant learning path changes as you demonstrate what you know and what you need next.

```
scripts/setup.sh          # uv sync + pnpm install + .env
echo A > .agent-role      # or B: see AGENTS.md
scripts/dev.sh            # http://localhost:5173  (API on :8000/api, docs at :8000/docs)
```

## Screenshots

**The path: one map from where you stand to your next deadlines.** Worlds run left to right per course. As a master's student, your bachelor foundations are already cleared on the left, and your hero starts at the first real course topic. Boss towers on the right are your actual Moodle assignments with their due dates.

![Path map](docs/screenshots/path-map.png)

**Zoom out for the overview.** One card per world shows how much of it you have cleared. Click a world to zoom back in (or use Ctrl + mouse wheel).

![World overview](docs/screenshots/path-overview.png)

**Drill-down check on an assignment sub-task.** Einstein asks one hard question first. If you can answer it, we don't go deeper. If you can't, it drills into the prerequisites until it finds where to start explaining.

![Drill-down on a sub-task](docs/screenshots/path-drill.png)

LLM credentials: set `EINSTEIN_PROVIDER` and the matching `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or `XAI_API_KEY` in `.env`. Without credentials, the app uses offline fallbacks where available.

- **Working with coding agents:** [AGENTS.md](AGENTS.md) (also loaded via CLAUDE.md)
- **Product direction and working plan:** [docs/PLAN.md](docs/PLAN.md)
- **Moodle connection setup:** [docs/MOODLE_SETUP.md](docs/MOODLE_SETUP.md)
- **Live status:** [status/A.md](status/A.md), [status/B.md](status/B.md)
