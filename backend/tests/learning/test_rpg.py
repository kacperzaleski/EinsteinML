from fastapi.testclient import TestClient

from app.knowledge.graph import get_graph
from app.learning import rpg
from app.main import app
from app.shared import mastery
from app.shared.schemas import MasteryEvent

client = TestClient(app)


def test_classes_and_quiz_are_consistent():
    data = client.get("/api/rpg/classes").json()
    ids = {c["id"] for c in data["classes"]}
    domains = {c.domain for c in get_graph().concepts}
    for c in data["classes"]:
        assert set(c["focus_domains"]) <= domains, c["id"]
    for q in data["quiz"]:
        assert {a["class_id"] for a in q["answers"]} == ids


def test_every_concept_has_an_item_and_catalog_ids_exist():
    g = get_graph()
    ids = {c.id for c in g.concepts}
    assert set(rpg.CATALOG) <= ids
    assert set(rpg.DOMAIN_TEMPLATE) >= {c.domain for c in g.concepts}
    for c in g.concepts:
        rpg.item_for(c.id, g)


def test_level_curve():
    assert rpg.level_for(0) == (1, 0, 100)
    assert rpg.level_for(100) == (2, 0, 200)
    assert rpg.level_for(350) == (3, 50, 300)


def test_profile_flow():
    p = client.get("/api/rpg/profile").json()
    assert p["character"] is None and p["level"] == 1 and p["items"] == []
    assert client.post("/api/rpg/character", json={"name": "Ada", "class_id": "nope"}).status_code == 400

    p = client.post("/api/rpg/character", json={"name": "Ada", "class_id": "neuromancer"}).json()
    assert p["hero_class"]["id"] == "neuromancer" and p["stats"]["ARC"] == 3

    mastery.record(MasteryEvent(concept_id="backpropagation", score=1.0, source="quiz"))  # focus domain: x1.5
    mastery.record(MasteryEvent(concept_id="pca", score=1.0, source="quiz"))
    p = client.get("/api/rpg/profile").json()
    assert p["xp"] == 75 + 50
    assert {i["name"] for i in p["items"]} == {"Chain-Rule Gauntlets", "Prism of Principal Components"}
    assert p["position"] == "pca"
    assert p["quests"], "should suggest something to do next"
