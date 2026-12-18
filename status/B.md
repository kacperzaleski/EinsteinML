# Status: B (Learning)

## Doing
next up: B3 judge calibration

## Done
- Quiz v2: multiple choice by default (GET /quiz/{id}/choices: LLM/Grok-generated + cached, demo distractors or borrowed answers offline); typed mode kept as a toggle
- Quiz: typed answers + "I don't know"; POST /quiz/{id}/grade suggests a rating (LLM, else keyword guess), student confirms Again/Hard/Good/Easy
- Classes v2: 2 specializations per class (Academy, switch any time), 4 talents at Lv 1/2/4/6 (XP boosts, fog reveal, rarity up), 16x16 class heroes; mentor renamed Einstein (no fake real-person quotes)
- Grandmaster Gradien: mentor character (persona for tutor/interviewer/judge in learning/persona.py; rule-based guide POST /api/mentor; RPG dialog box on every B screen; reacts to interviews and quizzes; bachelor/master picker in hero creation). World map has a 'side-quest' region (The Wandering Isles).
- Planner tab (B11): daily minute budget + max new concepts/day, buffer days before each deadline, EDF urgency order, learn prereq gaps before assignment work, rescue hint; map ★ quests come from today's plan. /api/plan*
- RPG: 6 hero classes (one per track) + personality quiz, item per mastered concept (rarity by prereq depth), XP/levels (1.5x on class focus), stats, quest log; /api/rpg/*
- World map (Map tab): one themed region per domain, landmark per concept, roads = prereq edges, fog on undiscovered regions, semantic zoom, click -> interview/tutor via navigate params
- B2 judge missing_concepts -> MasteryEvent(score=0) -> gap on the graph
- contract: navigate(screen, params?) (0086b39); ontology +25 concepts in new domains agents/vision/life-science/physical-ai (07f1f89)
- B1 interview concept picker: grouped dropdown (gaps first) from /graph/view, one question per pick, "New question" button
- scaffold: tutor, interview + judge, SM-2 quiz, placeholder screens

## Next
3. B3 judge calibration: 3 sample answers per concept, @llm test that bad < ok < great
4. B4 POST /api/cards/generate (concept or assignment -> 3-5 cards, provider="grok"); auto-run for missing concepts
5. B5 quiz mastery weighting: one "Good" must not mark a concept mastered
6. B6 tutor: solution mode unlocked only after attempts; streaming replies
7. B9 streaks, B10 voice input for interviews
8. planner: real per-assignment estimates (A: optional Assignment.estimate_minutes from ingest would help)

## Blocked

## Needs from other
- A: heads-up, I added domains agents, vision, life-science, physical-ai to fixtures/ontology.json (07f1f89). Pull before A2 grows it. The world map draws one region per domain, so please keep domain names stable or tell me.

## Side quests + study level (second B agent, worktree EinsteinML-wt2)
- Note for A: the human (B) OK'd this second B agent working in knowledge/ while A is on scraping. status/A.md is yours (reset to template).
- Done: study level (shared/study.py, GET/PUT /api/study-profile, style note in persona.system_prompt).
- Done: side-quest agent. knowledge/quests.py + quest_routes.py, shared/search.py (arXiv, Semantic Scholar, YouTube, Grok web search; links checked; the model picks by ref, never writes URLs). POST/GET/DELETE /api/quests. Without a key it saves fixtures/quest_example.json (XAI -> AI safety).
- Done: Skill Tree explorer + side-quest panel (frontend/src/knowledge/GraphView.tsx, QuestPanel.tsx, graph.css).
- A, touching graph.py: get_graph() now merges saved quests' concepts/edges (domain "side-quest"), and view() treats quest step concepts like course concepts (quest_concepts()). Keep both when you edit it.
- Next: a live run with XAI_API_KEY; one interview per quest checkpoint; quests on the map (B main agent).
