from app.knowledge import graph
from app.shared import mastery
from app.shared.schemas import MasteryEvent


def test_gaps_are_uncovered_prereqs():
    v = graph.view()
    states = {s.concept_id: s for s in v.statuses}
    gaps = [s for s in v.statuses if s.state == "gap"]
    assert gaps, "fixture courses should leave some gaps"
    for g in gaps:
        assert g.needed_for and all(states[c].state == "in_course" for c in g.needed_for)


def test_mastery_removes_gap():
    gap = next(s for s in graph.view().statuses if s.state == "gap")
    mastery.record(MasteryEvent(concept_id=gap.concept_id, score=0.9, source="manual"))
    after = {s.concept_id: s for s in graph.view().statuses}
    assert after[gap.concept_id].state == "mastered"


def _state(cid):
    return next(s for s in graph.view().statuses if s.concept_id == cid)


def test_weak_interview_score_is_gap_even_in_course():
    # B records score 0 for each of a judge's missing_concepts
    mastery.record(MasteryEvent(concept_id="ai-bsc/data-science/machine-learning-basic-techniques", score=0.0, source="interview"))
    s = _state("ai-bsc/data-science/machine-learning-basic-techniques")
    assert s.state == "gap"


def test_middling_score_is_learning():
    mastery.record(MasteryEvent(concept_id="ai-bsc/machine-learning-and-perception/machine-learning-supervised-techniques", score=0.5, source="interview"))
    assert _state("ai-bsc/machine-learning-and-perception/machine-learning-supervised-techniques").state == "learning"


def test_graph_is_the_jku_curriculum():
    from app.learning import jku
    g = graph.get_graph()
    assert {c.id for c in g.concepts} == set(jku.courses()) and {c.domain for c in g.concepts} <= set(jku.modules())
    year = {c.id: c.year for c in g.concepts}
    pairs = [(e.prereq, e.concept) for e in g.edges]
    assert len(pairs) == len(set(pairs))
    assert all(year[a] is None or year[b] is None or year[a] <= year[b] for a, b in pairs)  # never back in time
