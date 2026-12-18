"""Mastery events: written by B (quiz/interview/tutor), read by A (graph coloring, gaps)."""
from app.shared import store
from app.shared.schemas import MasteryEvent


def record(event: MasteryEvent) -> None:
    store.append("mastery", event)


def events() -> list[MasteryEvent]:
    return [MasteryEvent(**e) for e in store.load("mastery", [])]


def scores() -> dict[str, float]:
    """concept_id -> mastery in 0..1 (exponential moving average, newest weighs most)."""
    out: dict[str, float] = {}
    for e in sorted(events(), key=lambda e: e.at):
        prev = out.get(e.concept_id)
        out[e.concept_id] = e.score if prev is None else 0.6 * e.score + 0.4 * prev
    return out
