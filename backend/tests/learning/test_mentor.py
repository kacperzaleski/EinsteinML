
from fastapi.testclient import TestClient

from app.main import app
from app.shared import mastery
from app.shared.schemas import MasteryEvent

client = TestClient(app)
TODAY = "2026-12-18"


def say(screen="map", **kw):
    return client.post("/api/mentor", json={"screen": screen, "today": TODAY, **kw}).json()["lines"]


def test_onboarding_before_character():
    lines = say()
    assert "Welcome" in lines[0]["text"]


def test_greets_once_per_day_and_tips_once_per_screen():
    client.post("/api/rpg/character", json={"name": "Ada", "class_id": "sage"})
    first = say("map")
    assert any("Good" in l["text"] and "Ada" in l["text"] for l in first)
    assert any("realm of Machine Learning" in l["text"] for l in first)
    assert say("map") == []  # nothing new: he stays quiet
    assert any("buffer" in l["text"] for l in say("planner"))


def test_ask_always_answers():
    client.post("/api/rpg/character", json={"name": "Ada", "class_id": "sage"})
    say("map")
    lines = say("map", ask=True)
    assert lines and lines[-1]["mood"] == "idle"


def test_loot_and_level_up_announced_once():
    client.post("/api/rpg/character", json={"name": "Ada", "class_id": "sage"})
    say("map")
    for c in ["ai-bsc/mathematics/mathematics-for-ai-i", "ai-bsc/mathematics/mathematics-for-ai-ii", "ai-bsc/data-science/statistics-for-ai"]:
        mastery.record(MasteryEvent(concept_id=c, score=1.0, source="quiz"))
    lines = say("map")
    text = " ".join(l["text"] for l in lines)
    assert "Level 2" in text and "earned" in text
    assert not any("earned" in l["text"] for l in say("map"))


def test_interview_reaction_points_to_missing_concepts():
    client.post("/api/rpg/character", json={"name": "Ada", "class_id": "sage"})
    lines = say("interview", event={"type": "interview_result", "concept_id": "ai-bsc/mathematics/mathematics-for-ai-ii", "score": 0.3,
                                    "missing": ["ai-bsc/mathematics/mathematics-for-ai-i"]})
    assert lines[0]["mood"] == "worried"
    assert lines[1]["actions"][0] == {"label": "Learn Mathematics for AI I", "screen": "interview",
                                      "concept_id": "ai-bsc/mathematics/mathematics-for-ai-i", "assignment_id": None}


def test_deadline_warning_once_per_day():
    client.post("/api/rpg/character", json={"name": "Ada", "class_id": "sage"})
    late = client.post("/api/mentor", json={"screen": "map", "today": "2027-01-09"}).json()["lines"]
    assert any(l["mood"] == "worried" and "due in" in l["text"] for l in late)
    again = client.post("/api/mentor", json={"screen": "planner", "today": "2027-01-09"}).json()["lines"]
    assert not any("due in" in l["text"] for l in again)


def test_onboarding_welcome_once_a_day_not_on_every_screen():
    first = client.post("/api/mentor", json={"screen": "map", "today": "2026-12-18"}).json()["lines"]
    again = client.post("/api/mentor", json={"screen": "planner", "today": "2026-12-18"}).json()["lines"]
    assert first and "new face" in first[0]["text"] and again == []
