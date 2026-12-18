"""Concept graph + gap detection. Owner: A."""
from app.shared import mastery, store
from app.shared.schemas import ConceptStatus, Course, Graph, GraphView

MASTERED = 0.7
WEAK = 0.4  # assessed below this = gap, e.g. an interview's missing_concepts (B records score 0)


def get_graph() -> Graph:
    return Graph(**store.load("ontology"))


def get_courses() -> list[Course]:
    return [Course(**c) for c in store.load("courses", [])]


def ancestors(graph: Graph, concept_id: str) -> set[str]:
    parents: dict[str, list[str]] = {}
    for e in graph.edges:
        parents.setdefault(e.concept, []).append(e.prereq)
    seen, stack = set(), [concept_id]
    while stack:
        for p in parents.get(stack.pop(), []):
            if p not in seen:
                seen.add(p)
                stack.append(p)
    return seen


def view(courses: list[Course] | None = None) -> GraphView:
    """Every concept gets a state: mastered > learning > in_course > gap > unknown.

    gap = a (transitive) prerequisite of something in the user's courses that no course covers
    and that the user hasn't mastered: the knowledge "between the nodes". Also any concept the user
    was assessed on and scored below WEAK, in a course or not.
    """
    graph = get_graph()
    courses = get_courses() if courses is None else courses
    scores = mastery.scores()
    in_course = {cid for c in courses for cid in c.concept_ids}

    needed_for: dict[str, list[str]] = {}
    for cid in in_course:
        for anc in ancestors(graph, cid):
            weak = scores.get(anc) is not None and scores[anc] < WEAK
            if (anc not in in_course or weak) and scores.get(anc, 0) < MASTERED:
                needed_for.setdefault(anc, []).append(cid)

    statuses = []
    for c in graph.concepts:
        s = scores.get(c.id)
        if s is not None and s >= MASTERED:
            state = "mastered"
        elif s is not None and s < WEAK:
            state = "gap"
        elif s is not None:
            state = "learning"
        elif c.id in in_course:
            state = "in_course"
        elif c.id in needed_for:
            state = "gap"
        else:
            state = "unknown"
        statuses.append(ConceptStatus(concept_id=c.id, state=state, mastery=s,
                                      needed_for=sorted(needed_for.get(c.id, []))))
    return GraphView(graph=graph, statuses=statuses)
