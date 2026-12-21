from fastapi.testclient import TestClient

from app.knowledge import graph, quests
from app.main import app
from app.shared import llm, search
from app.shared.schemas import Resource

SUP = "ai-bsc/machine-learning-and-perception/machine-learning-supervised-techniques"


def _state(cid):
    return next(s for s in graph.view().statuses if s.concept_id == cid)


def test_without_llm_saves_example_and_it_joins_the_graph(monkeypatch):
    monkeypatch.setattr(llm, "available", lambda provider=None: False)
    monkeypatch.setattr(llm, "_resolve", lambda p: (_ for _ in ()).throw(llm.LLMUnavailable("x")))
    c = TestClient(app)
    q = c.post("/api/quests", json={"goal": "XAI to AI safety", "from_concept": SUP}).json()
    assert q["mock"] and len(q["steps"]) == 5
    g = graph.get_graph()
    assert {"explainable-ai", "ai-safety"} <= {x.id for x in g.concepts}
    assert any(e.prereq == "rlhf" and e.concept == "ai-safety" for e in g.edges)  # attached, not floating
    assert _state("ai-safety").state == "in_course"  # on a quest path, like a course concept
    assert len(c.get("/api/quests").json()) == 1
    assert c.delete(f"/api/quests/{q['id']}").json() == {"ok": True}
    assert "ai-safety" not in {x.id for x in graph.get_graph().concepts}


def test_agent_keeps_only_searched_urls_and_hangs_new_concepts(monkeypatch):
    plan = quests._Plan(title="T", steps=[
        quests._Step(title="Attribution", concept_id="Feature Attribution", new_concept_name="Feature Attribution",
                     prereq_ids=[SUP, "not-a-concept"], summary="s", checkpoint="c",
                     paper_query="p", video_query="v", article_query="a"),
        quests._Step(title="Safety", concept_id="ai-safety-new", new_concept_name="AI Safety", prereq_ids=[],
                     summary="s", checkpoint="c", paper_query="p", video_query="v", article_query="a"),
        quests._Step(title="Deep RL", concept_id="ai-msc/machine-learning-and-perception/deep-reinforcement-learning", summary="s", checkpoint="c",
                     paper_query="p", video_query="v", article_query="a"),
    ])
    picks = quests._Picks(steps=[quests._StepPicks(step=0, picks=[quests._Pick(ref="s0r1", why="good"),
                                                                  quests._Pick(ref="s9r9", why="made up")])])
    calls = iter([plan, picks])
    monkeypatch.setattr(llm, "structured", lambda **k: next(calls))
    monkeypatch.setattr(llm, "available", lambda provider=None: True)
    monkeypatch.setattr(search, "resources", lambda *a: [
        Resource(kind="paper", title=f"P{i}", url=f"https://arxiv.org/abs/{i}", source="arxiv") for i in range(3)])

    q = quests.design(quests.QuestRequest(goal="g", from_concept=SUP))
    ids = [c.id for c in q.new_concepts]
    assert ids == ["feature-attribution", "ai-safety-new"]
    assert {(e.prereq, e.concept) for e in q.new_edges} == {
        (SUP, "feature-attribution"), ("feature-attribution", "ai-safety-new")}
    assert all(c.domain == "side-quest" for c in q.new_concepts)
    assert [r.url for r in q.steps[0].resources] == ["https://arxiv.org/abs/1"]  # invented ref dropped
    assert q.steps[0].resources[0].why == "good"
    assert len(q.steps[1].resources) == 2  # no valid pick: top search hits
