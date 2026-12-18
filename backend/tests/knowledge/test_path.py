from fastapi.testclient import TestClient

from app.knowledge import path
from app.main import app
from app.shared import llm


def _client(monkeypatch):
    monkeypatch.setattr(llm, "available", lambda *a, **k: False)
    monkeypatch.setattr(path, "MOODLE_DERIVED", path.store.FIXTURES / "no-such-file.json")  # tests use the demo fixture
    return TestClient(app)


def test_path_nodes_and_edges(monkeypatch):
    r = _client(monkeypatch).get("/api/path").json()
    kinds = {n["kind"] for n in r["nodes"]}
    assert kinds == {"topic", "subtask", "deliverable"}
    assert r["edges"] and r["next"]
    assert all(n["state"] == "unchecked" for n in r["nodes"] if n["kind"] == "topic")
    # nothing known yet: only root topics (no prereqs) are on the frontier
    assert r["next"] == ["probability-basics"]


def test_drill_dont_know_goes_deep(monkeypatch):
    c = _client(monkeypatch)
    step = c.post("/api/drill/start", json={"subtask_id": "ex4-2b"}).json()
    assert step["topic_id"] == "mle-gaussian" and step["depth"] == 0
    depths = []
    while not step["done"]:
        depths.append(step["depth"])
        step = c.post("/api/drill/answer", json={"drill_id": step["drill_id"], "answer": "I don't know"}).json()
    assert max(depths) >= 2
    assert step["gaps"] and step["start_here"] and not step["known"]
    assert len(depths) <= path.BUDGET


def test_drill_all_keywords_stops_early(monkeypatch):
    c = _client(monkeypatch)
    topics = path._topics(path.demo())
    step = c.post("/api/drill/start", json={"subtask_id": "a3-1"}).json()
    asked = 0
    while not step["done"]:
        asked += 1
        ans = " ".join(topics[step["topic_id"]]["keywords"])
        step = c.post("/api/drill/answer", json={"drill_id": step["drill_id"], "answer": ans}).json()
    assert asked == 2
    assert step["gaps"] == [] and set(step["known"]) == {"em-algorithm", "latent-variables"}
    r = c.get("/api/path").json()
    states = {n["id"]: n["state"] for n in r["nodes"]}
    assert states["probability-basics"] == "known"


def test_master_student_has_bsc_topics_behind(monkeypatch):
    from app.shared.schemas import StudyProfile
    topics = {"bg": {"id": "bg", "prereqs": [], "level": "bsc"}, "t": {"id": "t", "prereqs": ["bg"], "level": "msc"}}
    monkeypatch.setattr(path.mastery, "scores", lambda: {})
    monkeypatch.setattr(path.study, "get", lambda: StudyProfile(level="master"))
    assert path._states(topics) == {"bg": "assumed", "t": "unchecked"}
    monkeypatch.setattr(path.study, "get", lambda: StudyProfile(level="bachelor"))
    assert path._states(topics)["bg"] == "unchecked"
