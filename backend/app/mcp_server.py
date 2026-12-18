"""EinsteinML as an MCP server: use your skill tree, side quests and quizzes from any AI assistant.

Run (stdio):  uv run --directory backend python -m app.mcp_server
It calls the same functions as the web API on the same data/ folder, so whatever the assistant does
(a new side quest, a quiz review) shows up in the game. Reads keys from the repo's .env like dev.sh does.
"""
import os
from collections import Counter

from mcp.server.mcpserver import MCPServer

from app.shared import store


def _load_env() -> None:
    env = store.ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("\"'"))


_load_env()

# Imported after .env is loaded: llm.py reads its settings at import time.
from app.knowledge import graph, quest_routes, quests  # noqa: E402
from app.learning import routes as learning  # noqa: E402
from app.shared import study  # noqa: E402
from app.shared.schemas import QuestRequest, Review, StudyProfile  # noqa: E402

LABEL = {"mastered": "done", "learning": "learning", "in_course": "on your path", "gap": "gap", "unknown": "not started"}

server = MCPServer(
    name="einsteinml",
    title="EinsteinML",
    instructions=(
        "EinsteinML turns a student's ML courses into a game. Use these tools to see their skill tree and gaps, "
        "explore what a concept needs and unlocks, design personal side quests with real papers and videos, "
        "and quiz them with multiple choice. Tool results are the student's real game state. When quizzing, "
        "ask one question at a time, let the student pick, then call quiz_answer with their choice."
    ),
)


def _ctx():
    v = graph.view()
    names = {c.id: c.name for c in v.graph.concepts}
    status = {s.concept_id: s for s in v.statuses}
    parents: dict[str, list[str]] = {}
    children: dict[str, list[str]] = {}
    for e in v.graph.edges:
        parents.setdefault(e.concept, []).append(e.prereq)
        children.setdefault(e.prereq, []).append(e.concept)
    return v, names, status, parents, children


def _find(concept: str, names: dict[str, str]) -> str | None:
    """Accept an id or a name, case-insensitive; fall back to a unique substring match."""
    q = concept.strip().lower()
    for cid, n in names.items():
        if q in (cid, n.lower()):
            return cid
    hits = [cid for cid, n in names.items() if q in n.lower() or q in cid]
    return hits[0] if len(hits) == 1 else None


def _line(cid: str, names, status) -> str:
    s = status.get(cid)
    pct = f" {round(s.mastery * 100)}%" if s and s.mastery is not None else ""
    return f"{names.get(cid, cid)} [{LABEL[s.state] if s else 'not started'}{pct}]"


@server.tool()
def skill_tree() -> str:
    """Overview of the student's skill tree: counts by state, knowledge gaps, what's ready to learn next, side quests."""
    v, names, status, parents, _ = _ctx()
    counts = Counter(LABEL[s.state] for s in v.statuses)
    gaps = sorted((s for s in v.statuses if s.state == "gap"), key=lambda s: -len(s.needed_for))
    done = lambda c: status[c].state == "mastered"  # noqa: E731
    ready = [c for c in names if not done(c) and all(done(p) for p in parents.get(c, []))]
    out = [f"{len(names)} concepts: " + ", ".join(f"{n} {k}" for k, n in counts.items()),
           f"Study level: {study.get().level}", "", "Gaps (prerequisites the courses assume but don't teach):"]
    out += [f"- {names[g.concept_id]}: needed for {', '.join(names[x] for x in g.needed_for[:4]) or 'weak score'}"
            for g in gaps[:12]]
    out += ["", "Ready to learn next: " + ", ".join(names[c] for c in ready[:12])]
    qs = quests.list_quests()
    if qs:
        out += ["", "Side quests: " + "; ".join(f"{q.title} ({len(q.steps)} steps)" for q in qs)]
    return "\n".join(out)


@server.tool()
def explore_concept(concept: str) -> str:
    """What one concept needs (prerequisites, all the way back) and what it unlocks, with the student's progress.

    concept: an id like "backpropagation" or a name like "Backpropagation".
    """
    _, names, status, parents, children = _ctx()
    cid = _find(concept, names)
    if not cid:
        return f"No concept matches '{concept}'. Try skill_tree for names."

    def walk(start: str, nxt: dict[str, list[str]]) -> list[list[str]]:
        seen, layers, front = {start}, [], [start]
        while front:
            layer = [n for c in front for n in nxt.get(c, []) if n not in seen]
            layer = list(dict.fromkeys(layer))
            seen.update(layer)
            if layer:
                layers.append(layer)
            front = layer
        return layers

    s = status[cid]
    desc = next((c.description for c in graph.get_graph().concepts if c.id == cid), "")
    out = [_line(cid, names, status)] + ([desc] if desc else [])
    if s.needed_for:
        out.append("Needed for: " + ", ".join(names[x] for x in s.needed_for))
    behind = walk(cid, parents)
    out.append("\nBehind it (prerequisites), nearest first:")
    out += [f"  {i + 1} step{'s' if i else ''} back: " + "; ".join(_line(c, names, status) for c in layer)
            for i, layer in enumerate(behind)] or ["  nothing: a starting point"]
    out.append("\nAhead of it (what it unlocks):")
    out += [f"  {i + 1} step{'s' if i else ''} ahead: " + "; ".join(_line(c, names, status) for c in layer)
            for i, layer in enumerate(walk(cid, children))] or ["  nothing builds on it yet"]
    return "\n".join(out)


@server.tool()
def design_side_quest(goal: str, from_concept: str = "") -> str:
    """Design a personal side quest: a new branch of the skill tree toward the student's goal, with real papers,
    videos and articles per step. It is saved to the student's game. Takes 30-90 s with an LLM key.

    goal: what they want, e.g. "after the explainable-AI lecture, go deeper toward AI safety".
    from_concept: where to branch from (id or name), optional.
    """
    _, names, *_ = _ctx()
    start = _find(from_concept, names) if from_concept else None
    q = quest_routes.create_quest(QuestRequest(goal=goal, from_concept=start))
    out = [f"Side quest saved: {q.title} ({q.level} level){' [example quest: no LLM key set]' if q.mock else ''}"]
    for i, s in enumerate(q.steps, 1):
        out.append(f"\n{i}. {s.title}\n   {s.summary}")
        out += [f"   - [{r.kind}] {r.title}{f' ({r.year})' if r.year else ''}: {r.url}" for r in s.resources]
        if s.checkpoint:
            out.append(f"   Checkpoint: {s.checkpoint}")
    if q.new_concepts:
        out.append("\nNew on the skill tree: " + ", ".join(c.name for c in q.new_concepts))
    return "\n".join(out)


@server.tool()
def list_side_quests() -> str:
    """The student's saved side quests with their steps."""
    qs = quests.list_quests()
    if not qs:
        return "No side quests yet. Use design_side_quest."
    return "\n".join(f"{q.id}: {q.title}. Goal: {q.goal}. Steps: " + " -> ".join(s.title for s in q.steps)
                     for q in qs)


@server.tool()
def quiz_due(limit: int = 5) -> str:
    """Quiz cards due today, each with 4 multiple-choice options (A-D). Ask them one at a time; don't reveal answers."""
    cards = learning.quiz_today()[:max(1, min(limit, 20))]
    if not cards:
        return "No cards due today."
    out = []
    for c in cards:
        ch = learning.quiz_card_choices(c.id)
        out.append(f"card {c.id} ({c.concept_id}): {c.front}\n" +
                   "\n".join(f"  {'ABCD'[i]}) {o}" for i, o in enumerate(ch.options)))
    return "\n\n".join(out)


@server.tool()
def quiz_answer(card_id: str, choice: str, attempt: int = 1) -> str:
    """Check the student's multiple-choice pick and record the review (spaced repetition + mastery).

    choice: "A".."D", or "?" for "I don't know". attempt: 1 for the first pick, 2 after one wrong pick.
    A wrong first pick is not recorded yet: let the student try once more with attempt=2.
    """
    card = next((c for c in learning._cards() if c.id == card_id), None)
    if not card:
        return f"No card {card_id}. Use quiz_due for current card ids."
    ch = learning.quiz_card_choices(card_id)
    pick = choice.strip().upper()[:1]
    valid = pick != "" and pick in "ABCD"
    right = valid and "ABCD".index(pick) == ch.answer
    if valid and not right and attempt == 1:
        return "Not quite. Let them try once more (call again with attempt=2)."
    quality = 4 if right and attempt == 1 else 3 if right else 1
    after = learning.quiz_review(card_id, Review(quality=quality))
    verdict = "Correct" if right else f"The answer was {'ABCD'[ch.answer]}) {ch.options[ch.answer]}"
    return f"{verdict}. Explanation: {card.back}\nRecorded as {['', 'Again', '', 'Hard', 'Good', 'Easy'][quality]}; next review {after.due}."


@server.tool()
def set_study_level(level: str) -> str:
    """Set how explanations are pitched: "bachelor" (intuition first, simple) or "master" (formal, papers, depth)."""
    if level not in ("bachelor", "master"):
        return 'level must be "bachelor" or "master"'
    p = study.get()
    study.save(StudyProfile(level=level, interests=p.interests))
    return f"Study level set to {level}."


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
