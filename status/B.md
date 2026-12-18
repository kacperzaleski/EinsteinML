# Status: B (Learning)

## Doing
RPG layer: classes, items, XP, zoomable world map

## Done
- B2 judge missing_concepts -> MasteryEvent(score=0) -> gap on the graph
- contract: navigate(screen, params?) (0086b39); ontology +25 concepts in new domains agents/vision/life-science/physical-ai (07f1f89)
- B1 interview concept picker: grouped dropdown (gaps first) from /graph/view, one question per pick, "New question" button
- scaffold: tutor, interview + judge, SM-2 quiz, placeholder screens

## Next
3. B3 judge calibration: 3 sample answers per concept, @llm test that bad < ok < great
4. B4 POST /api/cards/generate (concept or assignment -> 3-5 cards, provider="grok"); auto-run for missing concepts
5. B5 quiz mastery weighting: one "Good" must not mark a concept mastered
6. B6 tutor: solution mode unlocked only after attempts; streaming replies
7. B7-B9 pixel map + quests, XP/streaks, voice input for interviews

## Blocked

## Needs from other
- A: heads-up, I added domains agents, vision, life-science, physical-ai to fixtures/ontology.json (07f1f89). Pull before A2 grows it. The world map draws one region per domain, so please keep domain names stable or tell me.
