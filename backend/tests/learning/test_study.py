from fastapi.testclient import TestClient

from app.learning import persona
from app.main import app


def test_study_level_round_trip_and_reaches_prompts():
    c = TestClient(app)
    assert c.get("/api/study-profile").json()["level"] == "bachelor"
    assert "analogy" in persona.system_prompt("tutor", "t")
    assert c.put("/api/study-profile", json={"level": "master", "interests": ["ai safety"]}).status_code == 200
    assert c.get("/api/study-profile").json() == {"level": "master", "interests": ["ai safety"]}
    assert "derivations" in persona.system_prompt("tutor", "t")
    assert "master level" in persona.system_prompt("judge", "t")
