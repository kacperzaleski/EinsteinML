"""SM-2 spaced repetition. Owner: B."""
from datetime import date, timedelta

from app.shared.schemas import Card


def review(card: Card, quality: int, today: date | None = None) -> Card:
    today = today or date.today()
    c = card.model_copy()
    if quality < 3:
        c.reps, c.interval_days = 0, 1
    else:
        c.reps += 1
        c.interval_days = 1 if c.reps == 1 else 6 if c.reps == 2 else round(c.interval_days * c.ease)
    c.ease = max(1.3, c.ease + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    c.due = today + timedelta(days=c.interval_days)
    return c


def due(cards: list[Card], today: date | None = None, limit: int = 20) -> list[Card]:
    today = today or date.today()
    return sorted((c for c in cards if c.due <= today), key=lambda c: c.due)[:limit]


def mastery_score(quality: int, review_count: int) -> float:
    """Turn an SRS rating into mastery evidence, requiring repeated reviews to reach mastery.

    A first "Good" (quality 4) scores 0.6, below the graph's 0.7 mastered threshold.
    Evidence ramps up over three reviews of cards for the same concept.
    """
    evidence = min(max(review_count, 1), 3) / 3
    return 0.5 + (quality / 5 - 0.5) * evidence
