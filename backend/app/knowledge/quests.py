"""Side-quest agent: designs a personal learning branch off the concept graph, on the fly.

plan (LLM) -> search real resources per step (shared/search) -> pick the best (LLM, by reference only)
-> validate (ids, edges, links) -> save. New concepts join this student's graph with domain "side-quest",
always attached by edges to real prerequisites. Runs on Grok when XAI_API_KEY is set (cheap bulk work).
Owner: B's second agent, in A's area with the humans' OK.
"""
import json
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel

from app.knowledge import graph as kgraph
from app.shared import llm, mastery, search, store, study
from app.shared.schemas import Concept, Edge, Quest, QuestRequest, QuestStep

DOMAIN = "side-quest"
EXAMPLE = Path(__file__).resolve().parents[3] / "fixtures" / "quest_example.json"


class _Step(BaseModel):
    title: str
    concept_id: str  # an existing id from the list, or a new kebab-case id
    new_concept_name: str = ""  # set only for a new concept
    new_concept_description: str = ""
    prereq_ids: list[str] = []  # for a new concept: existing ids or earlier steps' ids
    summary: str
    checkpoint: str
    paper_query: str
    video_query: str
    article_query: str


class _Plan(BaseModel):
    title: str
    steps: list[_Step]


class _Pick(BaseModel):
    ref: str  # candidate reference like "s2r3"
    why: str


class _StepPicks(BaseModel):
    step: int
    picks: list[_Pick]


class _Picks(BaseModel):
    steps: list[_StepPicks]


PLAN_SYSTEM = """You design personal side quests: short learning paths that branch off a student's ML concept graph
toward a goal they chose. Output 4-6 ordered steps from what they know toward the goal.
Rules:
- Reuse an existing concept id from the list whenever one fits. Only invent a concept for something the list lacks;
  give it a new kebab-case id, a name, a one-sentence description, and prereq_ids that are existing ids or
  earlier steps' concept ids. Every new concept needs at least one prereq.
- Skip concepts the student has mastered, but you may build on them as prereqs.
- summary: 2-3 sentences on what to learn in this step and why it moves toward the goal.
- checkpoint: one open interview question that proves the step ("explain", not "define").
- Search queries: short and specific (3-8 words), the way an expert would search.
{style}"""

PICK_SYSTEM = """You pick learning resources for each step of a side quest. Choose 1-3 per step, only by their ref,
from that step's candidates. Prefer seminal or very clear sources; mix kinds (paper, video, article) when they fit
the student's level. {level_hint} Give a one-sentence reason for each pick. Never invent a ref."""


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "concept"


def list_quests() -> list[Quest]:
    return [Quest(**q) for q in store.load("quests", [])]


def delete(quest_id: str) -> bool:
    qs = list_quests()
    keep = [q for q in qs if q.id != quest_id]
    store.save("quests", keep)
    return len(keep) < len(qs)


def example(req: QuestRequest) -> Quest:
    """Fixture quest (XAI -> AI safety) for running without an LLM key."""
    q = Quest(**json.loads(EXAMPLE.read_text()))
    q.id, q.goal = uuid.uuid4().hex[:8], req.goal or q.goal
    return q


def design(req: QuestRequest) -> Quest:
    """Run the agent. Raises llm.LLMUnavailable without credentials (the route falls back to example())."""
    profile = study.get()
    level = profile.level
    g = kgraph.get_graph()
    names = {c.id: c.name for c in g.concepts}
    scores = mastery.scores()
    mastered = [names[c] for c, s in scores.items() if s >= kgraph.MASTERED and c in names]
    provider = "grok" if llm.available("grok") else None

    # 1. Plan the path.
    plan = llm.structured(
        system=PLAN_SYSTEM.format(style=study.style_note("tutor")),
        prompt=(f"Goal: {req.goal}\n"
                f"Starting from: {names.get(req.from_concept or '', 'not given')}\n"
                f"Level: {level}. Interests: {', '.join(profile.interests) or 'none given'}\n"
                f"Mastered: {', '.join(mastered) or 'nothing yet'}\n\n"
                "Existing concepts (id: name):\n" + "\n".join(f"{c.id}: {c.name}" for c in g.concepts)),
        schema=_Plan, effort="medium", provider=provider)
    steps = plan.steps[:6]

    # 2. Validate ids and build the new branch: new concepts must hang off real prerequisites.
    known = set(names)
    new_concepts: list[Concept] = []
    new_edges: list[Edge] = []
    prev: str | None = req.from_concept if req.from_concept in known else None
    for s in steps:
        if s.concept_id in known:  # existing concept, even if the model also named it
            prev = s.concept_id
            continue
        cid = _slug(s.concept_id or s.new_concept_name)
        while cid in known:
            cid += "-x"
        s.concept_id = cid
        prereqs = [p for p in s.prereq_ids if p in known] or ([prev] if prev else [])
        if not prereqs:  # nothing valid to hang on: attach to the root of the graph rather than float
            prereqs = [g.concepts[0].id]
        new_concepts.append(Concept(id=cid, name=s.new_concept_name or s.title, domain=DOMAIN,
                                    description=s.new_concept_description))
        new_edges += [Edge(prereq=p, concept=cid) for p in dict.fromkeys(prereqs)]
        known.add(cid)
        prev = cid

    # 3. Search real resources for every step, in parallel.
    with ThreadPoolExecutor(len(steps) or 1) as ex:
        found = list(ex.map(lambda s: search.resources(s.paper_query, s.video_query, s.article_query, level), steps))

    # 4. Let the model choose, by reference only: it never writes a URL.
    refs = {f"s{i}r{j}": r for i, rs in enumerate(found) for j, r in enumerate(rs[:10])}
    chosen: dict[int, list] = {i: [] for i in range(len(steps))}
    if refs:
        listing = "\n\n".join(
            f"Step {i}: {s.title}\n" + "\n".join(f"  {k}: [{r.kind}] {r.title} ({r.source}{', ' + str(r.year) if r.year else ''}"
                                                f"{'; ' + r.why if r.why else ''})"
                                                for k, r in refs.items() if k.startswith(f"s{i}r"))
            for i, s in enumerate(steps))
        hint = ("Bachelor student: favour clear videos and tutorials, at most one paper per step." if level == "bachelor"
                else "Master student: favour the original papers, plus one accessible companion if useful.")
        picks = llm.structured(system=PICK_SYSTEM.format(level_hint=hint), prompt=f"Goal: {req.goal}\n\n{listing}",
                               schema=_Picks, effort="low", provider=provider)
        for sp in picks.steps:
            for p in sp.picks[:3]:
                if p.ref in refs and sp.step in chosen and p.ref.startswith(f"s{sp.step}r"):
                    chosen[sp.step].append(refs[p.ref].model_copy(update={"why": p.why}))
    for i, rs in enumerate(found):  # model picked nothing valid: keep the top search hits
        if not chosen[i]:
            chosen[i] = rs[:2]

    quest = Quest(
        id=uuid.uuid4().hex[:8], title=plan.title, goal=req.goal, from_concept=req.from_concept, level=level,
        steps=[QuestStep(concept_id=s.concept_id, title=s.title, summary=s.summary, checkpoint=s.checkpoint,
                         resources=chosen[i]) for i, s in enumerate(steps)],
        new_concepts=new_concepts, new_edges=new_edges)
    return quest


def save(q: Quest) -> Quest:
    store.append("quests", q)
    return q
