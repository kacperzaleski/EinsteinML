"""Teach an assignment Socratically; full solution only when asked. Owner: B."""
from app.learning import persona
from app.shared import llm
from app.shared.schemas import Assignment, TutorReply, TutorRequest

MODES = {
    "teach": "Teach the underlying concepts step by step. Ask the student questions. Do NOT give the final solution.",
    "hint": "Give exactly one small hint toward the next step. No solution.",
    "solution": "Give a complete worked solution with explanations of every step.",
}


def reply(req: TutorRequest, assignment: Assignment) -> TutorReply:
    if not llm.available():
        return TutorReply(reply=f"(mock: no LLM credentials) Ah, '{assignment.title}'. Every quest starts with one step, "
                                "apprentice. What do you think the first one is?")
    system = persona.system_prompt("tutor", f"Assignment: {assignment.title}\n{assignment.description}\n\n{MODES[req.mode]}")
    msgs = [m.model_dump() for m in req.history] + [{"role": "user", "content": req.message}]
    return TutorReply(reply=llm.complete(system, msgs))
