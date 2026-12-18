from fastapi import FastAPI

from app.knowledge.quest_routes import router as quest_router
from app.knowledge.routes import router as knowledge_router
from app.learning.routes import router as learning_router
from app.learning.study_routes import router as study_router
from app.shared import llm

app = FastAPI(title="EinsteinML")
app.include_router(knowledge_router, prefix="/api")
app.include_router(learning_router, prefix="/api")
app.include_router(study_router, prefix="/api")
app.include_router(quest_router, prefix="/api")


@app.get("/api/health")
def health():
    return {"ok": True, "llm": llm.available(), "model": llm.MODEL}
