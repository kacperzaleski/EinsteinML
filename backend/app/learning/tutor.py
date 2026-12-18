"""Teach an assignment Socratically; full solution only when asked. Owner: B."""
import logging
from collections.abc import Iterator

from app.learning import persona
from app.shared import llm, store
from app.shared.schemas import Assignment, TutorReply, TutorRequest

log = logging.getLogger(__name__)

MODES = {
    "teach": "Teach the underlying concepts step by step. Ask the student questions. Do NOT give the final solution.",
    "hint": "Give exactly one small hint toward the next step. No solution.",
    "solution": "Give a complete worked solution with explanations of every step.",
}


def attempt_count(assignment_id: str) -> int:
    counts = store.load("tutor_attempts", {})
    return int(counts.get(assignment_id, 0))


def record_attempt(assignment_id: str) -> int:
    counts = store.load("tutor_attempts", {})
    counts[assignment_id] = int(counts.get(assignment_id, 0)) + 1
    store.save("tutor_attempts", counts)
    return counts[assignment_id]


def reply(req: TutorRequest, assignment: Assignment) -> TutorReply:
    if not llm.available():
        return TutorReply(reply=f"(mock: no LLM credentials) Ah, '{assignment.title}'. Every quest starts with one step, "
                                "apprentice. What do you think the first one is?")
    system = persona.system_prompt("tutor", f"Assignment: {assignment.title}\n{assignment.description}\n\n{MODES[req.mode]}")
    msgs = [m.model_dump() for m in req.history] + [{"role": "user", "content": req.message}]
    return TutorReply(reply=llm.complete(system, msgs))


def reply_stream(req: TutorRequest, assignment: Assignment) -> Iterator[str]:
    """Stream tutor text as it is generated, with an offline fallback when no provider is usable."""
    if not llm.available():
        yield (f"(mock: no LLM credentials) Ah, '{assignment.title}'. Every quest starts with one step, "
               "apprentice. What do you think the first one is?")
        return
    system = persona.system_prompt("tutor", f"Assignment: {assignment.title}\n{assignment.description}\n\n{MODES[req.mode]}")
    messages = [m.model_dump() for m in req.history] + [{"role": "user", "content": req.message}]
    emitted = False
    try:
        for chunk in llm.stream_complete(system, messages):
            if chunk:
                emitted = True
                yield chunk
    except Exception as e:
        log.warning("tutor stream failed (%s)", e)
        if emitted:
            yield "\n\n(Connection interrupted. Ask me to continue.)"
        else:
            yield (f"(mock: tutor service unavailable) Ah, '{assignment.title}'. Start by naming the goal, "
                   "then list what information the problem gives you.")
