# AGENTS.md: rules for every coding agent in this repo

Two humans, each driving one coding agent, push to the same `main` in parallel.
Your goal is **small, green, pushed changes every 15–30 minutes**, so that neither
side drifts far from the other. Read this file fully before your first change.

## 0. Who am I?

Your role is in the untracked file `.agent-role`: it holds `A` or `B`.
If the file is missing, ask your human which role you are and write it with `echo A > .agent-role`.

| Role | Area | You own (write freely) |
|---|---|---|
| **A: Knowledge** | what to learn: scraping/ingest, concept graph, gaps, graph view | `backend/app/knowledge/`, `backend/tests/knowledge/`, `frontend/src/knowledge/`, `status/A.md` |
| **B: Learning** | how to learn it: tutor, interview + LLM judge, SRS quizzes, game UI | `backend/app/learning/`, `backend/tests/learning/`, `frontend/src/learning/`, `frontend/public/sprites/`, `status/B.md` |
| **Joint (the contract)** | shared by both | `backend/app/shared/`, `frontend/src/shared/`, `frontend/src/App.tsx`, `backend/app/main.py`, `fixtures/`, `scripts/`, `AGENTS.md`, `docs/` |

- **Never edit the other role's folders.** If you need something from them, write it under
  "Needs from other" in your status file and work against `fixtures/` in the meantime.
- **Joint files:** you may make *additive* changes (a new optional field, a new route
  registration, a new fixture entry). Commit those **on their own**, with the prefix `contract:`.
  Renames, removals, and type changes need your human's OK first, because they break the other side.
- Python schemas (`backend/app/shared/schemas.py`) are the source of truth. Mirror every change
  in `frontend/src/shared/types.ts` **in the same commit**.

## 1. The loop (do this for every change)

```
scripts/status.sh            # 1. what did my teammate push? (runs automatically, see §3)
# ... make ONE small change: one endpoint, one component, one fix ...
scripts/sync.sh "area: what" # 2. commit -> pull --rebase -> checks -> push
```

`scripts/sync.sh` does all of this:
1. Refuses if you staged files outside your owned and joint paths (override: `ALLOW_FOREIGN=1`, only if your human says so).
2. Commits as `[A] area: what` or `[B] area: what`.
3. Runs `git pull --rebase origin main`.
4. Runs `scripts/check.sh` (backend tests + frontend typecheck/build, kept under 60 s).
5. Pushes to `main`.

Rules:
- **Push at least every 30 minutes** of work, and always before you start anything that takes long.
  WIP is fine if checks pass. Hide unfinished UI behind its tab, not behind a branch.
- **Trunk only.** No feature branches, PRs, force-push, `rebase -i`, or amending pushed commits.
- One concern per commit. Don't reformat files you didn't otherwise touch (it causes merge conflicts).
- **If checks fail after the rebase:** fix the failure (if it's in your area) and run sync again. If the failure is in the
  other role's area, don't fix it. Note it under "Blocked" in your status file, tell your human, and carry on
  with your own work. Don't push over a red check.
- **On a rebase conflict:** in your own files, resolve it. In the other role's files, keep the upstream version
  (`git checkout --ours <file>`; during a rebase, "ours" means upstream). In joint files, resolve by keeping
  **both** sides' additions. If that isn't possible, `git rebase --abort` and ask your human.

## 2. Status files (how the two agents talk)

Each push should keep `status/<role>.md` current. Keep it short; it is read on every check:

```
## Doing      what you are on right now (one line)
## Done       latest first, with short commit refs
## Next       the next 2–3 tasks
## Blocked    what is broken or waiting
## Needs from other   concrete requests: endpoint, field, fixture
```

When the teammate's status lists "Needs from other" for you, that is a high-priority task.
Do it before continuing, or reply in your own status if you can't.

## 3. Regular progress checks

`scripts/status.sh` prints: commits from both roles since your last look, ahead/behind state,
contract (joint file) changes, the other role's status file, and the latest CI runs.

The Claude Code hooks in `.claude/settings.json` run it automatically at session start, and
at most every 20 minutes when a prompt is sent. Other agents (Codex, Cursor, …) should run
`scripts/status.sh` themselves: at session start, before each new task, and after each push.

**React to what it shows:**
- If contract files changed, re-read them before writing code that uses them.
- If the teammate needs something from you, do it next.
- If CI is red on `main`, and it's your commit, fixing it is the top priority.

## 4. Building

```
scripts/setup.sh   # once: uv sync + pnpm install, creates .env from .env.example
scripts/dev.sh     # backend :8000 (FastAPI, /api/*), frontend :5173 (Vite, proxies /api)
scripts/check.sh   # what sync and CI run
```

- Backend: Python 3.12+, FastAPI, Pydantic v2, managed with `uv` (`cd backend && uv add <pkg>`).
- Frontend: Vite + React + TypeScript, `pnpm`. Pixel-art styling, with `image-rendering: pixelated`.
- LLM: always go through `backend/app/shared/llm.py` (`complete()` / `structured()`). Don't create
  your own clients. Model: `claude-opus-5-5`, which you can override with `EINSTEIN_MODEL`.
- Storage: JSON files under `data/` (gitignored), via `backend/app/shared/store.py`. No DB until it hurts.
- Tests must not call the LLM. Test logic using fixtures; mark live-LLM tests `@pytest.mark.llm` (skipped by default).
- Every endpoint must work **without** an API key, returning fixture or mock data where it would call the LLM,
  so the demo and the other agent are never blocked.

## 5. Priorities (hackathon)

1. A demoable path at all times: `main` always runs.
2. The core loop: interview finds `missing_concepts` → graph marks gaps → map shows quests → quizzes keep them fresh.
3. Polish only after the loop works end to end. See `docs/PLAN.md` for the phases.

## 6. Never

- Commit secrets (`.env`, keys), `node_modules/`, `.venv/`, `data/`, or large binaries (> 2 MB).
- Rewrite history on `main`, or push with failing checks.
- Add heavy dependencies (torch, LangChain, a DB server) without your human's OK.
- Leave the status file stale after a push.
