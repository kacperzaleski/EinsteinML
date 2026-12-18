import pytest

from app.shared import store


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    """Tests never touch the real data/ dir; they start from fixtures/."""
    monkeypatch.setattr(store, "DATA", tmp_path)
