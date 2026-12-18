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


def test_every_class_has_two_specs_with_real_concepts_and_four_talents():
    ids = {c.id for c in get_graph().concepts}
    for c in rpg.CLASSES:
        assert len(c.specs) == 2 and c.weapon and c.role
        for sp in c.specs:
            assert set(sp.concept_ids) <= ids, (c.id, sp.id, set(sp.concept_ids) - ids)
        assert [t.level for t in c.talents] == [1, 2, 4, 6]


def test_spec_talents_xp_reveal_and_rarity():
    client.post("/api/rpg/character", json={"name": "Ada", "class_id": "summoner", "spec_id": "wordsmith"})
    assert client.put("/api/rpg/spec", json={"spec_id": "oracle"}).status_code == 400  # not a summoner spec
    p = client.get("/api/rpg/profile").json()
    assert p["spec"]["id"] == "wordsmith" and p["talents_unlocked"] == ["xp_class"] and p["revealed_domains"] == []

    # level 1: no spec bonus yet; agents is a summoner home region -> x1.5
    mastery.record(MasteryEvent(concept_id="language-models", score=1.0, source="quiz"))
    assert client.get("/api/rpg/profile").json()["xp"] == 75
    mastery.record(MasteryEvent(concept_id="pca", score=1.0, source="quiz"))  # 125 -> level 2
    mastery.record(MasteryEvent(concept_id="rag", score=1.0, source="quiz"))  # spec concept at level 2 -> x2
    p = client.get("/api/rpg/profile").json()
    assert p["xp"] == 75 + 50 + 100 and "xp_spec" in p["talents_unlocked"]

    for c in ["linear-algebra", "probability", "calculus", "statistics", "optimization", "supervised-learning",
              "loss-functions", "gradient-descent", "mlp", "embeddings", "transformers", "attention", "prompting"]:
        mastery.record(MasteryEvent(concept_id=c, score=1.0, source="quiz"))
    for _ in range(6):  # repeated spec practice, x2 each
        mastery.record(MasteryEvent(concept_id="rlhf", score=1.0, source="quiz"))
    p = client.get("/api/rpg/profile").json()
    assert p["level"] >= 6 and {"reveal", "rarity_up"} <= set(p["talents_unlocked"])
    assert "agents" in p["revealed_domains"] and "deep-learning" in p["revealed_domains"]
    plain = {i["concept_id"]: i["rarity"] for i in client.get("/api/rpg/items").json()}
    mine = {i["concept_id"]: i["rarity"] for i in p["items"]}
    assert rpg.RARITIES.index(mine["rag"]) == min(4, rpg.RARITIES.index(plain["rag"]) + 1)
    assert mine["pca"] == plain["pca"]  # not a spec concept: unchanged

    assert client.put("/api/rpg/spec", json={"spec_id": "spiritbinder"}).json()["spec"]["id"] == "spiritbinder"
