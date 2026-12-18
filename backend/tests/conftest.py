import pytest

from app.shared import llm, store


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    """Tests never touch the real data/ dir; they start from fixtures/."""
    monkeypatch.setattr(store, "DATA", tmp_path)


@pytest.fixture(autouse=True)
def no_real_llm(request, monkeypatch):
    """No test spends credits, even when .env holds keys: every provider looks unconfigured.

    Tests marked @pytest.mark.llm (skipped by default) keep real credentials. Tests that mock llm.structured
    or llm.available themselves still work: this only removes the credentials underneath.
    """
    if request.node.get_closest_marker("llm"):
        return
    monkeypatch.setattr(llm, "_anthropic_ok", lambda: False)
    monkeypatch.setattr(llm, "_grok_key", lambda: "")
