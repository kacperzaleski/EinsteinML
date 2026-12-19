"""Quiz cards built only from the JKU Studienhandbuch: one card per published learning outcome (skill). Owner: B.

front = the outcome's title + level + course; back = the outcome's published text. Multiple-choice distractors are
other outcomes of the same course/module, so every option is real Studienhandbuch text, none invented.
"""
import hashlib
import random
from datetime import date, timedelta
from functools import lru_cache

from app.learning import jku
from app.shared.schemas import Card

PER_DAY = 5  # a new deck is spread over days, so day one isn't a wall of cards
START = {  # study level -> where the first deck comes from (compulsory subjects, earliest year first)
    "master": ["ai-msc/machine-learning-and-perception"],
    "bachelor": ["ai-bsc/ai-basics-and-practical-training", "ai-bsc/machine-learning-and-perception",
                 "ai-bsc/mathematics", "ai-bsc/data-science"],
}


def card_id(skill_id: str) -> str:
    return "jku-" + hashlib.sha1(skill_id.encode()).hexdigest()[:10]  # URL-safe; skill ids contain / and #


@lru_cache(maxsize=1)
def index() -> dict[str, tuple[dict, dict]]:
    """card id -> (skill, course) for every skill that has published text."""
    return {card_id(s["id"]): (s, c) for c in jku.knowledge()["courses"] for s in c["skills"] if s["text"]}


def card_for(skill: dict, course: dict, due: date) -> Card:
    k = f" ({skill['k']})" if skill["k"] else ""
    return Card(id=card_id(skill["id"]), concept_id=course["id"],
                front=f"{course['name']}: what does the learning outcome “{skill['title']}”{k} say you can do?",
                back=skill["text"], due=due)


def seed(level: str = "master", limit: int = 30, today: date | None = None) -> list[Card]:
    today = today or date.today()
    picked = []
    for mid in START.get(level, START["master"]):
        cs = sorted(jku.module_courses(mid), key=lambda c: (jku.year(c["id"]), c["name"]))
        picked += [(s, c) for c in cs for s in c["skills"] if s["text"]]
    return [card_for(s, c, today + timedelta(days=i // PER_DAY)) for i, (s, c) in enumerate(picked[:limit])]


def distractors(card: Card, n: int = 3) -> list[str]:
    """Other real outcomes: same course first, then the same module, then the same program."""
    hit = index().get(card.id)
    if not hit:
        return []
    skill, course = hit
    pools = [
        [s["text"] for s in course["skills"] if s["text"] and s["id"] != skill["id"]],
        [s["text"] for c in jku.module_courses(course["module_id"]) if c["id"] != course["id"] for s in c["skills"] if s["text"]],
        [s["text"] for c in jku.knowledge()["courses"] if c["program"] == course["program"] and c["id"] != course["id"]
         for s in c["skills"] if s["text"]],
    ]
    out: list[str] = []
    rnd = random.Random(card.id)
    for pool in pools:
        pool = [t for t in dict.fromkeys(pool) if t != card.back and t not in out]
        rnd.shuffle(pool)
        out += pool[: n - len(out)]
        if len(out) >= n:
            break
    return out
