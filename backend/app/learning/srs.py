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
