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


def test_non_xai_key_is_ignored(monkeypatch):
    from app.shared import llm
    monkeypatch.undo()  # drop the conftest guard for this check
    monkeypatch.setattr(llm, "_anthropic_ok", lambda: False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)  # else grok falls back to openai
    monkeypatch.setenv("XAI_API_KEY", "crsr_" + "x" * 40)
    assert llm._grok_key() == "" and not llm.available("grok")
    monkeypatch.setenv("XAI_API_KEY", "xai-" + "x" * 40)
    assert llm.available("grok")


def test_grok_400_falls_back_instead_of_500(monkeypatch):
    import httpx
    from app.shared import llm
    monkeypatch.setattr(llm, "_grok_key", lambda: "xai-test")
    monkeypatch.setattr(httpx, "post", lambda url, **k: httpx.Response(
        400, text='{"error":"Incorrect API key provided."}', request=httpx.Request("POST", url)))
    try:
        llm.complete("s", [{"role": "user", "content": "hi"}], provider="grok")
        raise AssertionError("expected LLMUnavailable")
    except llm.LLMUnavailable as e:
        assert "400" in str(e)
