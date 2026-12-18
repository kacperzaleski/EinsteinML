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


def test_judge_missing_concepts_become_gaps(monkeypatch):
    from app.learning import interview
    from app.shared.schemas import InterviewResult, Rubric

    fake = InterviewResult(concept_id="backpropagation", score=0.3, feedback="",
                           rubric=Rubric(correctness=1, completeness=1, clarity=2, terminology=1),
                           missing_concepts=["multivariable-calculus"])
    monkeypatch.setattr(interview, "judge", lambda ans: fake)
    client.post("/api/interview/judge", json={"concept_id": "backpropagation", "question": "q", "explanation": "e"})
    statuses = {s["concept_id"]: s["state"] for s in client.get("/api/graph/view").json()["statuses"]}
    assert statuses["multivariable-calculus"] == "gap"


def test_quiz_grade_suggests_rating_without_llm():
    card = client.get("/api/quiz/today").json()[0]
    empty = client.post(f"/api/quiz/{card['id']}/grade", json={"answer": "  "}).json()
    assert empty["quality"] == 1 and empty["by"] == "keywords"
    full = client.post(f"/api/quiz/{card['id']}/grade", json={"answer": card["back"]}).json()
    assert full["quality"] == 5 and full["why"]
    assert client.post("/api/quiz/nope/grade", json={"answer": "x"}).status_code == 404


def test_keyword_grade_ignores_words_the_question_gives_away():
    from app.learning.quiz_grade import keyword_grade
    from app.shared.schemas import Card
    c = Card(id="x", concept_id="bias-variance", front="What happens to bias and variance as model complexity grows?",
             back="Bias decreases, variance increases; test error is U-shaped.")
    assert keyword_grade(c, "bias and variance, model complexity").quality == 1
    assert keyword_grade(c, "bias decreases while variance increases, so test error is U shaped").quality == 5
