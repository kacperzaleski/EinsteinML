# Status: A (Knowledge)

## Doing
A1: load fixtures/courses_jku.json into the live backend courses

## Done
- 9bdbeaa splits: unique assignment ids (course/part/assignment/name) and structured probe {question, answer} in explorer + Obsidian export
- knowledge/moodle.py: Playwright (Edge) login to JKU Moodle with MOODLE_* from .env, scrapes this semester's courses -> data/moodle/courses.json + moodle-data.js (gitignored, never committed); explorer shows them as course -> Moodle sections -> materials
- docs/jku-courses.html: JKU AI BSc/MSc explorer, module -> course -> concept, expand/collapse, search; opens from file:// (Cytoscape vendored in docs/vendor/)
- scripts/jku_parse.py: Studienhandbuch scrape -> fixtures/jku/curriculum.json + fixtures/courses_jku.json (Course shape; 293 courses, 85 mapped to ontology concepts by keyword)
- knowledge/olostep.py: Olostep scrape client (OLOSTEP_API_KEY, server-side only); ingest.text_from_url uses it for public pages; JKU AI handbook pages scraped to fixtures/jku/*.md
- Skill Tree explorer: focus a concept, expand behind (prereqs, done x/y) and ahead (unlocks) step by step; "next up" = not done, all prereqs done
- graph: assessed score < 0.4 (WEAK) = state "gap", in a course or not; needed_for lists dependent course concepts
- 74e74f2 docs/system-design.html (architecture, loop, API, LLM routing)
- 9074d21 contract: optional Grok provider in llm.py (provider="grok", XAI_API_KEY)

## Next
1. A1 serve JKU courses from the backend so the app's Skill Tree shows them
2. A4 map Moodle sections/lectures to concepts (cheap LLM via llm.py, mock without key)
3. A2 grow ontology toward ~100-150 nodes; start with unmapped JKU courses (logic, search, NLP, vision)
4. A3 explorer: open interview/tutor on the focused concept once navigate(screen, params) lands

## Blocked
- check.sh red on main since 7b98bdb (B area, not touched by A): tests/learning/test_routes.py::test_quiz_review_updates_card_and_mastery expects 'mastered' after one Good review (B5 now ramps over three); frontend build on Windows: src/learning/Mentor.tsx vs mentor.ts differ only by case (TS1192 in TutorScreen.tsx)

## Needs from other
