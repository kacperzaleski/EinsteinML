"""Tiny JSON-file storage under data/ (gitignored), seeded from fixtures/.

Each role owns its own files: A -> courses.json, graph.json; B -> cards.json.
mastery.json is shared: B appends events, A reads them.
"""
import json
import shutil
import threading
from pathlib import Path

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data"
FIXTURES = ROOT / "fixtures"
_lock = threading.Lock()


def load(name: str, default=None):
    """Read data/<name>.json, falling back to fixtures/<name>.json, then default."""
    for p in (DATA / f"{name}.json", FIXTURES / f"{name}.json"):
        if p.exists():
            return json.loads(p.read_text())
    return default


def save(name: str, value) -> None:
    DATA.mkdir(exist_ok=True)
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    elif isinstance(value, list):
        value = [v.model_dump(mode="json") if isinstance(v, BaseModel) else v for v in value]
    with _lock:
        tmp = DATA / f"{name}.json.tmp"
        tmp.write_text(json.dumps(value, indent=2, default=str))
        tmp.replace(DATA / f"{name}.json")


def append(name: str, item) -> None:
    with _lock:
        items = load(name, [])
    items.append(item.model_dump(mode="json") if isinstance(item, BaseModel) else item)
    save(name, items)


BACKUPS = ".backups"
KEEP_BACKUPS = 5


def reset() -> Path | None:
    """Start the game fresh from fixtures/: move the game-state files in data/ to data/.backups/<time>/.

    Only top-level files move. Folders (scrape caches such as data/moodle/, data/jku_pages/) are not game
    state and stay put. Nothing is deleted except backups beyond the newest KEEP_BACKUPS.
    Returns the backup folder, if any.
    """
    if not DATA.exists():
        return None
    with _lock:
        items = [p for p in DATA.iterdir() if p.is_file()]
        if not items:
            return None
        from datetime import datetime
        dest = DATA / BACKUPS / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        dest.mkdir(parents=True)
        for p in items:
            p.replace(dest / p.name)
        olds = sorted((DATA / BACKUPS).iterdir())
        for old in olds[:-KEEP_BACKUPS]:
            shutil.rmtree(old)
    return dest
