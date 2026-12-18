from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get("/api/health").json()["ok"]


def test_ontology_is_a_dag_with_valid_ids():
    g = client.get("/api/graph").json()
    ids = {c["id"] for c in g["concepts"]}
    assert len(ids) == len(g["concepts"])
    for e in g["edges"]:
        assert e["prereq"] in ids and e["concept"] in ids, e


def test_fixture_courses_reference_known_concepts():
    ids = {c["id"] for c in client.get("/api/graph").json()["concepts"]}
    for course in client.get("/api/courses").json():
        assert set(course["concept_ids"]) <= ids
        for a in course["assignments"]:
            assert set(a["concept_ids"]) <= ids
