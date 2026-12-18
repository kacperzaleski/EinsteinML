"""Unit tests for Olostep client (mocked; no live network)."""
import pytest

from app.knowledge import olostep


def test_available_reads_env(monkeypatch):
    monkeypatch.delenv("OLOSTEP_API_KEY", raising=False)
    assert olostep.available() is False
    monkeypatch.setenv("OLOSTEP_API_KEY", "olostep_test")
    assert olostep.available() is True


def test_scrape_posts_bearer_and_parses_markdown(monkeypatch):
    monkeypatch.setenv("OLOSTEP_API_KEY", "olostep_test")
    calls = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "id": "scrape_1",
                "result": {"markdown_content": "# Hello", "text_content": "Hello"},
            }

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, url, headers=None, json=None):
            calls["url"] = url
            calls["headers"] = headers
            calls["json"] = json
            return FakeResponse()

    monkeypatch.setattr(olostep.httpx, "Client", FakeClient)
    data = olostep.scrape("https://example.com")
    assert calls["url"] == "https://api.olostep.com/v1/scrapes"
    assert calls["headers"]["Authorization"] == "Bearer olostep_test"
    assert calls["json"]["url_to_scrape"] == "https://example.com"
    assert data["result"]["markdown_content"] == "# Hello"
    assert olostep.scrape_text("https://example.com") == "# Hello"


def test_scrape_raises_on_error(monkeypatch):
    monkeypatch.setenv("OLOSTEP_API_KEY", "olostep_test")

    class FakeResponse:
        status_code = 400
        text = "bad"

        def json(self):
            return {"object": "error", "detail": "Domain not found", "title": "bad"}

    class FakeClient:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, *a, **k):
            return FakeResponse()

    monkeypatch.setattr(olostep.httpx, "Client", FakeClient)
    with pytest.raises(olostep.OlostepError, match="Domain not found"):
        olostep.scrape("https://example.invalid")
