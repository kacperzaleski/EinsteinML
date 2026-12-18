from datetime import date

from app.learning import srs
from app.shared.schemas import Card

TODAY = date(2026, 1, 1)


def test_sm2_intervals_grow_and_reset():
    c = Card(id="c", concept_id="pca", front="?", back="!", due=TODAY)
    c = srs.review(c, 5, TODAY); assert c.interval_days == 1
    c = srs.review(c, 5, TODAY); assert c.interval_days == 6
    c = srs.review(c, 4, TODAY); assert c.interval_days > 6
    c = srs.review(c, 1, TODAY); assert (c.reps, c.interval_days) == (0, 1)
    assert c.ease >= 1.3


def test_due_filters_future():
    cards = [Card(id="a", concept_id="x", front="", back="", due=TODAY),
             Card(id="b", concept_id="x", front="", back="", due=date(2027, 1, 1))]
    assert [c.id for c in srs.due(cards, TODAY)] == ["a"]
