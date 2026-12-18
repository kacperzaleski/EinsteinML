"""Side-quest endpoints. Owner: B's second agent (in A's area with the humans' OK)."""
from fastapi import APIRouter, HTTPException

from app.knowledge import quests
from app.shared import llm
from app.shared.schemas import Quest, QuestRequest

router = APIRouter(tags=["quests"])


@router.get("/quests", response_model=list[Quest])
def list_quests():
    return quests.list_quests()


@router.post("/quests", response_model=Quest)
def create_quest(req: QuestRequest):
    """Runs the agent (about 30-90 s with search). Without an LLM key it saves the example quest (mock=true)."""
    if not req.goal.strip():
        raise HTTPException(400, "goal is required")
    try:
        q = quests.design(req)
    except llm.LLMUnavailable:
        q = quests.example(req)
    return quests.save(q)


@router.delete("/quests/{quest_id}")
def delete_quest(quest_id: str):
    if not quests.delete(quest_id):
        raise HTTPException(404, "quest not found")
    return {"ok": True}
