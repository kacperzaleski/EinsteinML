import json

from fastapi.testclient import TestClient

from app import main
from app.shared import store


def test_reset_moves_data_to_backup_and_game_starts_from_fixtures(monkeypatch):
    store.save("mastery", [{"concept_id": "pca", "score": 0.2, "source": "quiz"}])
    monkeypatch.setenv("EINSTEIN_RESET_ON_START", "1")
    with TestClient(main.app):  # runs the startup hook
        pass
    assert not (store.DATA / "mastery.json").exists()
    backups = list((store.DATA / store.BACKUPS).iterdir())
    assert len(backups) == 1 and json.loads((backups[0] / "mastery.json").read_text())[0]["concept_id"] == "pca"


def test_no_reset_without_flag(monkeypatch):
    store.save("mastery", [])
    monkeypatch.setenv("EINSTEIN_RESET_ON_START", "0")
    with TestClient(main.app):
        pass
    assert (store.DATA / "mastery.json").exists()


def test_old_backups_are_pruned():
    for _ in range(store.KEEP_BACKUPS + 2):
        store.save("mastery", [])
        store.reset()
    assert len(list((store.DATA / store.BACKUPS).iterdir())) == store.KEEP_BACKUPS
