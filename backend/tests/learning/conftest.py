import pytest

from app.shared import llm


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    """Learning tests never call a real LLM, even when .env holds keys (AGENTS.md §4)."""
    monkeypatch.setattr(llm, "available", lambda provider=None: False)
    monkeypatch.setattr(llm, "_resolve", lambda p=None: (_ for _ in ()).throw(llm.LLMUnavailable("tests: no LLM")))
