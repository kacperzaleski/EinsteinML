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
