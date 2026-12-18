from fastapi.testclient import TestClient

from app.main import app
from app.shared import llm

client = TestClient(app)


def test_quiz_review_updates_card_and_mastery(monkeypatch):
    cards = client.get("/api/quiz/today").json()
    assert cards
    c = client.post(f"/api/quiz/{cards[0]['id']}/review", json={"quality": 5}).json()
    assert c["reps"] == 1
    statuses = {s["concept_id"]: s for s in client.get("/api/graph/view").json()["statuses"]}
    assert statuses[c["concept_id"]]["state"] == "mastered"


def test_interview_works_without_llm(monkeypatch):
    monkeypatch.setattr(llm, "available", lambda: False)
    q = client.get("/api/interview/pca").json()
    r = client.post("/api/interview/judge", json={**q, "explanation": "variance directions"}).json()
    assert 0 <= r["score"] <= 1 and r["concept_id"] == "pca"
