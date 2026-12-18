"""Multiple-choice options for quiz cards. Owner: B.

Each card gets 1 correct + 3 plausible wrong options, generated once and cached in store "quiz_choices"
(keyed by card id), so the shared Card schema stays unchanged. Order is shuffled deterministically per card.
With an LLM (Grok preferred, the other provider as fallback), options are written for the card. Without one, the
demo cards use hand-written distractors and any other card borrows other cards' answers.
"""
import logging
import random

from pydantic import BaseModel, Field

from app.learning import persona
from app.shared import llm, store
from app.shared.schemas import Card

log = logging.getLogger(__name__)

CHOICES_TASK = """Write a 4-option multiple-choice version of one flashcard.
correct = the reference answer, shortened to at most ~20 words, meaning unchanged.
distractors = exactly 3 WRONG answers that a student with a typical misconception would find plausible:
same length and style as `correct`, same topic, no "all/none of the above", no joke options.
Each distractor must be clearly wrong to an expert."""

# Hand-written distractors for the demo cards in fixtures/cards.json (mock mode).
DEMO_DISTRACTORS: dict[str, list[str]] = {
    "c1": ["Bias increases, variance decreases; test error falls steadily.",
           "Both bias and variance decrease, so test error keeps falling.",
           "Both stay constant; only training time grows."],
    "c2": ["Ridge (L2): its round constraint pushes weights exactly to 0.",
           "Both equally: any penalty makes weights sparse.",
           "Lasso, because L1 is differentiable everywhere, unlike L2."],
    "c3": ["The raw (uncentered) data matrix X itself.",
           "The Hessian of the reconstruction loss.",
           "The inverse of the correlation matrix of the labels."],
    "c4": ["The product rule, applied forward from input to output.",
           "The fundamental theorem of calculus, integrating the loss.",
           "L'Hôpital's rule, applied to each layer's activation."],
    "c5": ["Minimizing mean squared error under a uniform prior.",
           "Maximizing the margin between the classes, as in an SVM.",
           "Maximum a posteriori estimation with an L1 prior."],
}


class _Gen(BaseModel):
    correct: str
    distractors: list[str] = Field(min_length=3, max_length=3)


class Choices(BaseModel):
    card_id: str
    options: list[str]
    answer: int  # index of the correct option (a self-study quiz: no need to hide it from the client)
    by: str  # "llm" | "demo" | "borrowed"


def _assemble(card: Card, correct: str, wrong: list[str], by: str) -> Choices:
    opts = [correct] + [w for w in dict.fromkeys(wrong) if w and w != correct][:3]
    random.Random(card.id).shuffle(opts)  # stable per card, so a reload doesn't reshuffle
    return Choices(card_id=card.id, options=opts, answer=opts.index(correct), by=by)


_DEMO_BACKS = {
    "c1": "Bias decreases, variance increases; test error is U-shaped.",
    "c2": "Lasso (L1): its diamond-shaped constraint has corners on the axes, so optima often set weights exactly to 0.",
    "c3": "The covariance matrix of the centered data (equivalently right singular vectors of X).",
    "c4": "The chain rule, applied in reverse topological order over the computation graph.",
    "c5": "Maximum likelihood estimation under a categorical/Bernoulli model.",
}


def _fallback(card: Card, all_cards: list[Card]) -> Choices:
    if _DEMO_BACKS.get(card.id) == card.back:  # the unchanged demo card, not just a reused id
        return _assemble(card, card.back, DEMO_DISTRACTORS[card.id], "demo")
    others = [c.back for c in all_cards if c.id != card.id and c.back != card.back]
    random.Random(card.id + ":d").shuffle(others)
    return _assemble(card, card.back, others[:3], "borrowed")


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
