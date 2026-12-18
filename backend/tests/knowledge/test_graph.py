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
    mastery.record(MasteryEvent(concept_id="mlp", score=0.0, source="interview"))
    s = _state("mlp")
    assert s.state == "gap"
    assert "backpropagation" in s.needed_for  # in-course concepts that build on it


def test_middling_score_is_learning():
    mastery.record(MasteryEvent(concept_id="backpropagation", score=0.5, source="interview"))
    assert _state("backpropagation").state == "learning"
