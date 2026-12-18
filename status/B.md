# Status: B (Learning)

## Doing
next up: B3 judge calibration

## Done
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
