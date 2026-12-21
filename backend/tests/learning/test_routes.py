from fastapi.testclient import TestClient

from app.main import app
from app.shared import llm

client = TestClient(app)


def test_quiz_review_updates_card_and_mastery(monkeypatch):
    cards = client.get("/api/quiz/today").json()
    assert cards
    c = client.post(f"/api/quiz/{cards[0]['id']}/review", json={"quality": 5}).json()
    assert c["reps"] == 1

    from app.knowledge.graph import MASTERED
    from app.shared import mastery as m

    # Mastery evidence ramps over three reviews (B5): one review alone stays below mastered.
    assert m.scores()[c["concept_id"]] < MASTERED
    for _ in range(2):
        client.post(f"/api/quiz/{cards[0]['id']}/review", json={"quality": 5})
    assert m.scores()[c["concept_id"]] >= MASTERED


def test_interview_works_without_llm(monkeypatch):
    monkeypatch.setattr(llm, "available", lambda: False)
    q = client.get("/api/interview/ai-bsc/mathematics/mathematics-for-ai-i").json()
    r = client.post("/api/interview/judge", json={**q, "explanation": "variance directions"}).json()
    assert 0 <= r["score"] <= 1 and r["concept_id"] == "ai-bsc/mathematics/mathematics-for-ai-i"


def test_judge_missing_concepts_become_gaps(monkeypatch):
    from app.learning import interview
    from app.shared.schemas import InterviewResult, Rubric

    fake = InterviewResult(concept_id="ai-bsc/mathematics/mathematics-for-ai-ii", score=0.3, feedback="",
                           rubric=Rubric(correctness=1, completeness=1, clarity=2, terminology=1),
                           missing_concepts=["ai-bsc/mathematics/mathematics-for-ai-i"])
    monkeypatch.setattr(interview, "judge", lambda ans: fake)
    client.post("/api/interview/judge", json={"concept_id": "ai-bsc/mathematics/mathematics-for-ai-ii", "question": "q", "explanation": "e"})
    statuses = {s["concept_id"]: s["state"] for s in client.get("/api/graph/view").json()["statuses"]}
    assert statuses["ai-bsc/mathematics/mathematics-for-ai-i"] == "gap"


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


def test_quiz_choices_have_one_correct_answer_and_are_stable():
    cards = client.get("/api/quiz/today").json()
    for card in cards:
        ch = client.get(f"/api/quiz/{card['id']}/choices").json()
        assert len(ch["options"]) == 4 and len(set(ch["options"])) == 4
        assert ch["options"][ch["answer"]] == card["back"]
        assert client.get(f"/api/quiz/{card['id']}/choices").json() == ch  # no reshuffle on reload
    assert client.get("/api/quiz/nope/choices").status_code == 404


def test_quiz_choices_borrow_other_answers_for_new_cards():
    from app.learning import quiz_choices
    from app.shared.schemas import Card
    cards = [Card(id=f"n{i}", concept_id="ai-bsc/mathematics/mathematics-for-ai-i", front=f"q{i}", back=f"a{i}") for i in range(5)]
    ch = quiz_choices._fallback(cards[0], cards)
    assert ch.by == "borrowed" and ch.options[ch.answer] == "a0" and len(ch.options) == 4


def test_new_deck_is_built_from_the_studienhandbuch():
    from app.learning import jku
    cards = client.get("/api/quiz/today").json()
    assert 0 < len(cards) <= 5  # spread over days, not a wall
    for card in cards:
        course = jku.course(card["concept_id"])
        assert course and card["back"] in {s["text"] for s in course["skills"]}
        ch = client.get(f"/api/quiz/{card['id']}/choices").json()
        assert ch["by"] == "jku" and ch["options"][ch["answer"]] == card["back"]
        published = {s["text"] for c in jku.knowledge()["courses"] for s in c["skills"]}
        assert set(ch["options"]) <= published  # every option is real Studienhandbuch text


def test_interview_on_a_course_uses_its_published_outcomes(monkeypatch):
    from urllib.parse import quote

    from app.learning import jku
    monkeypatch.setattr(llm, "available", lambda: False)
    cid = "ai-msc/machine-learning-and-perception/deep-learning-basic-techniques"
    for path in (cid, quote(cid, safe="")):  # ids contain slashes; the frontend encodes them
        q = client.get(f"/api/interview/{path}").json()
        assert q["concept_id"] == cid and any(s["text"] and s["text"] in q["question"] for s in jku.course(cid)["skills"])
