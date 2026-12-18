# EinsteinML plan

**Pitch:** your semester's courses become a game map. An AI tutor teaches the assignments, mock interviews
find what you can't actually explain, and a directed ML concept graph shows the gaps *between* your
courses. Daily quizzes keep it all fresh.

**Core loop (protect this):** interview judge → `missing_concepts` → graph marks gaps → map shows quests → quizzes (SRS).

## Roles

| | A: Knowledge (what to learn) | B: Learning (how to learn it) |
|---|---|---|
| Backend | ingest/scrape → `Course`; ontology; gap detection | tutor; interview + judge; SM-2 quizzes; mastery events |
| Frontend | Skill Tree (graph view) | Game map, quiz, interview, tutor screens; pixel art |
| Reads | `mastery` (from B) | `courses`, `graph/view` (from A) |

## Phases

| Phase | A | B |
|---|---|---|
| 1. Core | Ingest one real course (PDF/URL) → `Course` on the ontology; grow the ontology toward ~100–150 nodes | Polish tutor (teach-first); interview with real judge prompt + calibration on 3 sample answers |
| 2. Integrate | Gaps from interview `missing_concepts` (record as low-score mastery events or a new `gap` source); "fill gap" button → B's tutor/interview | Auto-generate cards per concept/assignment (`POST /api/cards`); quiz results → mastery |
| 3. Extensions | Real directed graph view (Cytoscape/react-force-graph), color by state, click → interview | Pixel-art map (Kenney.nl CC0 sprites), XP/streaks, voice input for interviews |
| 4. Demo (last ~15%) | **Both:** freeze features, script the demo path, record a fallback video | |

## Risks

- **Uni portal scraping behind SSO** → PDF/text upload is the fallback; demo with `fixtures/`.
- **Duplicate concepts from the LLM** → ingest maps only onto ontology ids (already enforced in `ingest.py`).
- **"Solves your homework" optics** → teach mode by default; solution mode is explicit.
- **Judge inconsistency** → fixed rubric + structured output; show the rubric in the UI.
