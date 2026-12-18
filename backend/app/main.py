import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.knowledge import olostep
from app.knowledge.path import router as path_router
from app.knowledge.quest_routes import router as quest_router
from app.knowledge.routes import router as knowledge_router
from app.learning.routes import router as learning_router
from app.learning.study_routes import router as study_router
from app.shared import llm, store


def _reset_on_start() -> bool:
    """EINSTEIN_RESET_ON_START=1 in the environment or in .env (read fresh, so no server restart is needed)."""
    v = os.getenv("EINSTEIN_RESET_ON_START")
    if v is None and (env := store.ROOT / ".env").exists():
        for line in env.read_text().splitlines():
            if line.strip().startswith("EINSTEIN_RESET_ON_START="):
                v = line.split("=", 1)[1]
    return (v or "").strip().strip("\"'").lower() in ("1", "true", "yes")


@asynccontextmanager
async def lifespan(_app):
    # Dev option: every backend start, including each --reload after a code change, begins a new game.
    if _reset_on_start() and (backup := store.reset()):
        print(f"EinsteinML: new game; previous data/ saved in {backup}")
    yield


app = FastAPI(title="EinsteinML", lifespan=lifespan)
app.include_router(knowledge_router, prefix="/api")
app.include_router(learning_router, prefix="/api")
app.include_router(study_router, prefix="/api")
app.include_router(quest_router, prefix="/api")
app.include_router(path_router)


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "llm": llm.available(),
        "model": llm.active_model() if llm.available() else None,
        "olostep": olostep.available(),
    }
