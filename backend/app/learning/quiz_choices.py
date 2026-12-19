"""Multiple-choice options for quiz cards. Owner: B.

Each card gets 1 correct + 3 wrong options, generated once and cached in store "quiz_choices" (keyed by card id).
Studienhandbuch cards (jku-*): the wrong options are other published learning outcomes of the same course or
module, so no option is invented. Other cards: an LLM writes options when available, else other cards' answers.
"""
import logging
import random

from pydantic import BaseModel, Field

from app.learning import jku_cards, persona
from app.shared import llm, store
from app.shared.schemas import Card

log = logging.getLogger(__name__)

CHOICES_TASK = """Write a 4-option multiple-choice version of one flashcard.
correct = the reference answer, shortened to at most ~20 words, meaning unchanged.
distractors = exactly 3 WRONG answers that a student with a typical misconception would find plausible:
same length and style as `correct`, same topic, no "all/none of the above", no joke options.
Each distractor must be clearly wrong to an expert."""


class _Gen(BaseModel):
    correct: str
    distractors: list[str] = Field(min_length=3, max_length=3)


class Choices(BaseModel):
    card_id: str
    options: list[str]
    answer: int  # index of the correct option (a self-study quiz: no need to hide it from the client)
    by: str  # "jku" | "llm" | "borrowed"


def _assemble(card: Card, correct: str, wrong: list[str], by: str) -> Choices:
    opts = [correct] + [w for w in dict.fromkeys(wrong) if w and w != correct][:3]
    random.Random(card.id).shuffle(opts)  # stable per card, so a reload doesn't reshuffle
    return Choices(card_id=card.id, options=opts, answer=opts.index(correct), by=by)


def _fallback(card: Card, all_cards: list[Card]) -> Choices:
    real = jku_cards.distractors(card)
    if len(real) == 3:
        return _assemble(card, card.back, real, "jku")
    others = [c.back for c in all_cards if c.id != card.id and c.back != card.back]
    random.Random(card.id + ":d").shuffle(others)
    return _assemble(card, card.back, (real + others)[:3], "borrowed")


def _generate(card: Card) -> Choices:
    provider = "grok" if llm.available("grok") else None
    g = llm.structured(
        system=persona.system_prompt("interviewer", CHOICES_TASK),
        prompt=f"Question: {card.front}\nReference answer: {card.back}",
        schema=_Gen, effort="low", max_tokens=2000, provider=provider,
    )
    return _assemble(card, g.correct.strip(), [d.strip() for d in g.distractors], "llm")


def get(card: Card, all_cards: list[Card]) -> Choices:
    cache: dict = store.load("quiz_choices", {}) or {}
    hit = cache.get(card.id)
    if hit and hit.get("by") == "llm":
        return Choices(**hit)
    if card.id.startswith("jku-"):  # sourced options beat generated ones: never ask an LLM to invent wrong outcomes
        return _fallback(card, all_cards)
    ch: Choices | None = None
    if llm.available():
        try:
            ch = _generate(card)
        except Exception as e:  # no key, provider error, bad JSON: fall back, try again next time
            log.warning("quiz choices: LLM failed for %s (%s), using offline options", card.id, e)
            ch = None
    if ch is None:
        return _fallback(card, all_cards)  # cheap and deterministic: not cached, so an LLM can replace it later
    cache[card.id] = ch.model_dump()
    store.save("quiz_choices", cache)
    return ch
