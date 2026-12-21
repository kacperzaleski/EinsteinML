from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.knowledge import graph as kgraph
from app.learning import planner
from app.main import app
from app.shared.schemas import Assignment, Course

client = TestClient(app)
TODAY = date(2026, 12, 18)
MATH1, MATH3 = "ai-bsc/mathematics/mathematics-for-ai-i", "ai-bsc/mathematics/mathematics-for-ai-iii"


def _plan(courses, settings=None, progress=None):
    return planner.build_plan(courses, kgraph.view(courses), [], progress or {},
                              settings or planner.PlanSettings(), TODAY)


def _course(*asgs):
    return [Course(id="c", title="C", semester="S", concept_ids=[cid for a in asgs for cid in a.concept_ids],
                   assignments=list(asgs))]


def _asg(id, due_in, concepts):
    return Assignment(id=id, course_id="c", title=id, description="", concept_ids=concepts,
                      due=TODAY + timedelta(days=due_in))


def test_never_exceeds_daily_budget_or_new_concept_cap():
    s = planner.PlanSettings(daily_minutes=60, max_new_concepts=1)
    p = _plan(_course(_asg("a", 10, ["ai-bsc/mathematics/mathematics-for-ai-iii", "ai-bsc/machine-learning-and-perception/reinforcement-learning"]), _asg("b", 12, ["ai-bsc/data-science/statistics-for-ai"])), s)
    for d in p.days:
        assert d.load <= 60
        assert sum(i.kind == "learn" for i in d.items) <= 1


def test_learns_prereq_gaps_before_working():
    p = _plan(_course(_asg("a", 30, [MATH3])))
    items = [i for d in p.days for i in d.items if i.assignment_id == "a"]
    first_work = next(n for n, i in enumerate(items) if i.kind == "work")
    learned = [i.concept_id for i in items[:first_work]]
    assert MATH3 in learned and learned.index(MATH1) < learned.index(MATH3)
    assert all(i.kind == "work" for i in items[first_work:])


def test_most_urgent_first_and_buffer_respected():
    p = _plan(_course(_asg("later", 40, ["ai-bsc/data-science/statistics-for-ai"]), _asg("soon", 9, ["ai-bsc/mathematics/mathematics-for-ai-ii"])))
    assert [a.id for a in p.assignments] == ["soon", "later"]
    first = next(i for i in p.days[0].items if i.kind != "review")
    assert first.assignment_id == "soon"
    soon = p.assignments[0]
    assert soon.status == "on_track" and soon.finish <= soon.target == soon.due - timedelta(days=2)


def test_impossible_deadline_is_flagged_with_rescue_hint():
    courses = _course(_asg("rush", 2, [MATH3]))
    plan = planner.with_rescue_hint(
        lambda s: planner.build_plan(courses, kgraph.view(courses), [], {}, s, TODAY),
        planner.PlanSettings(daily_minutes=30))
    assert plan.assignments[0].status == "at_risk" and plan.warnings and plan.rescue is not None


def test_done_assignments_drop_out_and_progress_endpoint():
    r = client.put("/api/plan/assignments/ml1-a1", json={"add_minutes": 60})
    assert r.json()["spent_minutes"] == 60
    client.put("/api/plan/assignments/ml1-a1", json={"done": True})
    p = client.get("/api/plan", params={"today": "2026-12-18"}).json()
    a1 = next(a for a in p["assignments"] if a["id"] == "ml1-a1")
    assert a1["status"] == "done"
    assert not any(i.get("assignment_id") == "ml1-a1" for d in p["days"] for i in d["items"])


def test_rescue_prefers_more_time_over_more_new_concepts():
    courses = _course(_asg("a", 8, ["ai-bsc/mathematics/mathematics-for-ai-ii"]))
    plan = planner.with_rescue_hint(
        lambda s: planner.build_plan(courses, kgraph.view(courses), [], {}, s, TODAY),
        planner.PlanSettings(daily_minutes=30, max_new_concepts=2))
    assert plan.rescue and plan.rescue.possible
    fixed = planner.build_plan(courses, kgraph.view(courses), [], {},
                               planner.PlanSettings(daily_minutes=plan.rescue.daily_minutes,
                                                    max_new_concepts=plan.rescue.max_new_concepts), TODAY)
    assert fixed.assignments[0].status == "on_track"
