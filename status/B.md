# Status: B (Learning)

## Doing
finishing the local course setup wizard and preserving parallel Codex changes

## Done
- Map = the JKU curriculum: 31 worlds (15 Bachelor, 16 Master), 293 courses; Bachelor/Master/Both switch (default: study level), region stepper + dropdown, map viewable without a hero, course names always visible. Interviews ask about and grade against the course's published learning outcomes. Demo courses and the example quest hang off real courses
- Fix: knowledge.json edges treated M1/M2 as year 1/2 (26 backwards links); regenerated
- Map is the start screen again (Path has its own nav button). Regions and the landmarks inside them run left to right in prerequisite order (world.ts travelOrder) instead of around a centre; works for any domain ids, so the JKU modules will lay out by themselves
- JKU-only content (game side): quiz deck = Studienhandbuch learning outcomes (MC distractors = other real outcomes), classes = the official MSc tracks/foci (curriculum §1 quotes), specs = real modules + courses, items per course (flavor = first learning outcome, rarity = curriculum year). Dropped: fixtures/cards.json, hand-written item catalog, demo distractors, ontology-based class specs
- Polish: one Einstein (pop-ups sit above the Ask Einstein launcher, no second portrait, hidden during the tour), welcome once a day, header brand + nav bar aligned with the wide Path screen
- Quiz v2: multiple choice by default (GET /quiz/{id}/choices: LLM/Grok-generated + cached, demo distractors or borrowed answers offline); typed mode kept as a toggle
- Quiz: typed answers + "I don't know"; POST /quiz/{id}/grade suggests a rating (LLM, else keyword guess), student confirms Again/Hard/Good/Easy
- Onboarding: asks current AI experience, learning direction, and an optional personal goal; saves answers to the study profile and uses them in tutor/judge prompts
- Course setup: upload syllabus/PDF/HTML/Moodle .mbz, review and edit topics/assignments/due dates, confirm graph mappings, then build the plan and up to 12 starter cards
- B3: judge rubric has shared 0–5 anchors and the overall score is derived from rubric dimensions; live sample-answer calibration remains unverified
- B4: POST /api/cards/generate creates 3–5 cards for a concept or linked assignment; missing concepts from interviews get offline-safe cards automatically
- B5: quiz mastery evidence ramps over three concept reviews; one Good review stays below the mastered threshold
- B6: solution mode requires two stored teach/hint attempts per assignment; tutor responses stream from the configured LLM provider with an offline fallback
- B9/B10: RPG profile reports a consecutive study-day streak; interview supports optional browser speech recognition
- Classes v2: 2 specializations per class (Academy, switch any time), 4 talents at Lv 1/2/4/6 (XP boosts, fog reveal, rarity up), 16x16 class heroes; mentor renamed Einstein (no fake real-person quotes)
- Grandmaster Gradien: mentor character (persona for tutor/interviewer/judge in learning/persona.py; rule-based guide POST /api/mentor; RPG dialog box on every B screen; reacts to interviews and quizzes; bachelor/master picker in hero creation). World map has a 'side-quest' region (The Wandering Isles).
- Planner tab (B11): daily minute budget + max new concepts/day, buffer days before each deadline, EDF urgency order, learn prereq gaps before assignment work, rescue hint; map ★ quests come from today's plan. /api/plan*
- RPG: 6 AI learning tracks, item per mastered concept (rarity by prereq depth), XP/levels (1.5x on class focus), stats, study streak, quest log; /api/rpg/*
- World map (Map tab): one themed region per domain, landmark per concept, roads = prereq edges, fog on undiscovered regions, semantic zoom, click -> interview/tutor via navigate params
- B2 judge missing_concepts -> MasteryEvent(score=0) -> gap on the graph
- contract: navigate(screen, params?) (0086b39); ontology +25 concepts in new domains agents/vision/life-science/physical-ai (07f1f89)
- B1 interview concept picker: grouped dropdown (gaps first) from /graph/view, one question per pick, "New question" button
- scaffold: tutor, interview + judge, SM-2 quiz, placeholder screens

## Next
1. Planner: real per-assignment estimates (A: optional Assignment.estimate_minutes from ingest would help)
2. Select an overview direction from the Camp / War Table / Road mockups and wire it to live data
3. Optional live-LLM calibration run for the anchored interview judge rubric

## Blocked

## Needs from other
- A, heads-up (B's human OK'd this edit in your area, 2026-12-21): knowledge/graph.py now serves the JKU curriculum from fixtures/jku/knowledge.json:
  one concept per course (id = "<module id>/<course>", so ids contain slashes: use {concept_id:path} in routes, encodeURIComponent in URLs), domain = curriculum module,
  Concept.year = recommended year (new optional field). ingest.py matches by course name only. tests/knowledge moved to JKU ids.
  Also: path.py:185 caps the LLM at max_tokens=300; with gpt-6-luna 400 was too little for one question (thinking uses it up), so raise it.
  Still on the old ids, yours to decide: fixtures/ontology.json + scripts/jku_parse.py RULES + docs/jku-courses.html (the app no longer reads them), `ontology` tags in scripts/splits, fixtures/path_demo.json.

## Side quests + study level (second B agent, worktree EinsteinML-wt2)
- Note for A: the human (B) OK'd this second B agent working in knowledge/ while A is on scraping. status/A.md is yours (reset to template).
- Done: study level (shared/study.py, GET/PUT /api/study-profile, style note in persona.system_prompt).
- Done: side-quest agent. knowledge/quests.py + quest_routes.py, shared/search.py (arXiv, Semantic Scholar, YouTube, Grok web search; links checked; the model picks by ref, never writes URLs). POST/GET/DELETE /api/quests. Without a key it saves fixtures/quest_example.json (XAI -> AI safety).
- Done: Skill Tree explorer + side-quest panel (frontend/src/knowledge/GraphView.tsx, QuestPanel.tsx, graph.css).
- A, touching graph.py: get_graph() now merges saved quests' concepts/edges (domain "side-quest"), and view() treats quest step concepts like course concepts (quest_concepts()). Keep both when you edit it.
- Next: a live run with XAI_API_KEY; one interview per quest checkpoint; quests on the map (B main agent).
