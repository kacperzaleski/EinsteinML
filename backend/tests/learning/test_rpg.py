from fastapi.testclient import TestClient

from app.learning import jku, rpg
from app.main import app
from app.shared import mastery
from app.shared.schemas import MasteryEvent

client = TestClient(app)
DLB = "ai-msc/machine-learning-and-perception/deep-learning-basic-techniques"

MATH1 = "ai-bsc/mathematics/mathematics-for-ai-i"


def test_classes_are_the_official_tracks_and_quiz_is_consistent():
    data = client.get("/api/rpg/classes").json()
    ids = {c["id"] for c in data["classes"]}
    modules = jku.modules()
    for c in data["classes"]:
        assert set(c["focus_domains"]) <= set(modules), c["id"]
        assert "(Curriculum §1)" in c["description"]  # quoted from the curriculum, not invented
        assert c["specs"] and c["weapon"] and c["role"]
        for sp in c["specs"]:
            assert set(sp["concept_ids"]) <= set(jku.courses()), (c["id"], sp["id"])
        assert [t["level"] for t in c["talents"]] == [1, 2, 4, 6]
    for q in data["quiz"]:
        assert {a["class_id"] for a in q["answers"]} == ids


def test_items_come_from_courses():
    i = rpg.item_for(DLB)
    assert i.name == "Charm of Deep Learning: Basic Techniques" and "Studienhandbuch" in i.flavor
    assert i.rarity == "epic"  # M1 = curriculum year 4 -> 4th tier
    assert rpg.item_for(MATH1).rarity == "common"  # B1
    assert {it["concept_id"] for it in client.get("/api/rpg/items").json()}  # every graph concept still gets one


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

    mastery.record(MasteryEvent(concept_id=DLB, score=1.0, source="quiz"))  # home region: x1.5
    mastery.record(MasteryEvent(concept_id=MATH1, score=1.0, source="quiz"))
    p = client.get("/api/rpg/profile").json()
    assert p["xp"] == 75 + 50
    assert {i["name"] for i in p["items"]} == {"Charm of Deep Learning: Basic Techniques", "Tome of Mathematics for AI I"}
    assert p["position"] == MATH1


def test_spec_talents_xp_reveal_and_rarity():
    client.post("/api/rpg/character", json={"name": "Ada", "class_id": "alchemist", "spec_id": "life-sciences-pool"})
    assert client.put("/api/rpg/spec", json={"spec_id": "mathematical-foundations"}).status_code == 400  # not alchemist
    p = client.get("/api/rpg/profile").json()
    assert p["spec"]["id"] == "life-sciences-pool" and p["talents_unlocked"] == ["xp_class"]
    assert client.put("/api/rpg/spec", json={"spec_id": "ai-and-life-sciences"}).json()["spec"]["id"] == "ai-and-life-sciences"

    track = next(c for c in rpg.CLASS_BY_ID["alchemist"].specs if c.id == "ai-and-life-sciences").concept_ids
    mastery.record(MasteryEvent(concept_id=MATH1, score=1.0, source="quiz"))  # not home: x1
    mastery.record(MasteryEvent(concept_id=MATH1, score=1.0, source="quiz"))  # 100 -> level 2
    mastery.record(MasteryEvent(concept_id=track[0], score=1.0, source="quiz"))  # spec course at level 2 -> x2
    p = client.get("/api/rpg/profile").json()
    assert p["xp"] == 50 + 50 + 100 and "xp_spec" in p["talents_unlocked"]

    for _ in range(16):  # level 6 needs 1500 XP
        mastery.record(MasteryEvent(concept_id=track[0], score=1.0, source="quiz"))
    p = client.get("/api/rpg/profile").json()
    assert p["level"] >= 6 and {"reveal", "rarity_up"} <= set(p["talents_unlocked"])
    mine = {i["concept_id"]: i["rarity"] for i in p["items"]}
    assert rpg.RARITIES.index(mine[track[0]]) == min(4, rpg.RARITIES.index(rpg.item_for(track[0]).rarity) + 1)
    assert mine[MATH1] == rpg.item_for(MATH1).rarity  # not a spec course: unchanged
