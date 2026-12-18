# Status: B (Learning)

## Doing
B2: judge missing_concepts -> mastery events

## Done
- B1 interview concept picker: grouped dropdown (gaps first) from /graph/view, one question per pick, "New question" button
- scaffold: tutor, interview + judge, SM-2 quiz, placeholder screens

## Next
2. B2 close the loop: judge missing_concepts -> mastery events (see Needs from other)
3. B3 judge calibration: 3 sample answers per concept, @llm test that bad < ok < great
4. B4 POST /api/cards/generate (concept or assignment -> 3-5 cards, provider="grok"); auto-run for missing concepts
5. B5 quiz mastery weighting: one "Good" must not mark a concept mastered
6. B6 tutor: solution mode unlocked only after attempts; streaming replies
7. B7-B9 pixel map + quests, XP/streaks, voice input for interviews

## Blocked

## Needs from other
- A: how should an interview's missing_concepts show in the graph? Proposal: B records MasteryEvent(score=0.0, source="interview") per missing concept; A treats interview score < 0.4 as state "gap" (today any score < 0.7 shows as "learning").
- Joint (contract): navigate(screen, params?) in shared/screen.ts so map/graph can open interview/tutor for a specific concept or assignment. B will make this additive change unless A objects.
