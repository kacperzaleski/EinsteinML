"""Concept graph + gap detection. Owner: A."""
from app.learning import jku
from app.shared import mastery, store
from app.shared.schemas import Concept, ConceptStatus, Course, Edge, Graph, GraphView

MASTERED = 0.7
WEAK = 0.4  # assessed below this = gap, e.g. an interview's missing_concepts (B records score 0)


def get_graph() -> Graph:
    """The JKU curriculum plus this student's side-quest branches (concepts with domain "side-quest").

    One concept per course, one domain per curriculum module, all from fixtures/jku/knowledge.json. Edges are the
    published course series and the recommended year order; the Studienhandbuch lists no other prerequisites.
    """
    k = jku.knowledge()
    g = Graph(concepts=[Concept(id=c["id"], name=c["name"], domain=c["module_id"], description=c["competences"] or "",
                                year=jku.year(c["id"]) or None) for c in k["courses"]],
              edges=[Edge(prereq=e["prereq"], concept=e["course"]) for e in k["edges"]])
    ids = {c.id for c in g.concepts}
    edges = {(e.prereq, e.concept) for e in g.edges}
    for q in store.load("quests", []):
        for c in q.get("new_concepts", []):
            if c["id"] not in ids:
                g.concepts.append(Concept(**c))
                ids.add(c["id"])
        for e in q.get("new_edges", []):
            if (e["prereq"], e["concept"]) not in edges and e["prereq"] in ids and e["concept"] in ids:
                g.edges.append(Edge(**e))
                edges.add((e["prereq"], e["concept"]))
    return g


def quest_concepts() -> set[str]:
    """Concepts on the student's side-quest paths: treated like course concepts, so their prereqs can be gaps."""
    return {s["concept_id"] for q in store.load("quests", []) for s in q.get("steps", [])}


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
    in_course = {cid for c in courses for cid in c.concept_ids} | quest_concepts()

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
