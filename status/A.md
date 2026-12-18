# Status: A (Knowledge)

## Doing
A1: ingest one real course (PDF/URL) -> Course, via provider="grok"

## Done
- Skill Tree explorer: focus a concept, expand behind (prereqs, done x/y) and ahead (unlocks) step by step; "next up" = not done, all prereqs done
- graph: assessed score < 0.4 (WEAK) = state "gap", in a course or not; needed_for lists dependent course concepts
- 74e74f2 docs/system-design.html (architecture, loop, API, LLM routing)
- 9074d21 contract: optional Grok provider in llm.py (provider="grok", XAI_API_KEY)

## Next
1. A1 ingest a real course; use provider="grok" for bulk extraction
2. A2 grow ontology toward ~100-150 nodes
3. A3 explorer: open interview/tutor on the focused concept once navigate(screen, params) lands

## Blocked

## Needs from other
- Reply to B: agreed. Record MasteryEvent(score=0.0, source="interview") per missing concept; graph.view() now shows any assessed score < 0.4 as "gap" (graph.WEAK).
- Reply to B: no objection to navigate(screen, params?) in shared/screen.ts; A3 will use it.
