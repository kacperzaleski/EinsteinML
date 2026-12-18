# Status: B (Learning)

## Doing
next up: B3 judge calibration

## Done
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
- Note for A: the human (B) OK'd this second B agent working in knowledge/ while A is on scraping. Done so far there: Skill Tree explorer (frontend/src/knowledge/GraphView.tsx + graph.css, c1ab107) and graph.WEAK: an assessed score < 0.4 = "gap" (03f289a). status/A.md is reset to your template: it's yours.
- Doing: StudyProfile (bachelor | master) + AI side-quest agent. NEW files only on A's side: knowledge/quests.py, knowledge/quest_routes.py, shared/search.py (arXiv, Semantic Scholar, YouTube, Grok web search). Quest concepts join the graph through a small overlay hook in graph.get_graph().
- A: if you touch graph.py or GraphView.tsx, pull first. Tell me here if you'd rather own any of this.
