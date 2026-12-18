"""Grade a typed quiz answer against the card's back. Owner: B.

The grade is a *suggestion*: the student still confirms Again/Hard/Good/Easy, so SM-2 always gets a quality.
With an LLM, Einstein grades meaning. Without one, a keyword-overlap guess (marked by="keywords") stands in.
"""
import re
from typing import Literal

from pydantic import BaseModel, Field

from app.learning import persona
from app.shared import llm
from app.shared.schemas import Card

Quality = Literal[1, 3, 4, 5]  # the four buttons: Again, Hard, Good, Easy

GRADE_TASK = """Grade the apprentice's typed answer to one flashcard against the reference answer.
Judge meaning, not wording: a correct answer in other words is fully correct.
quality: 5 = complete and precise, 4 = correct with a small gap, 3 = partly right / key piece missing,
1 = wrong, empty or "I don't know".
why = ONE short sentence in your voice naming what was right or what was missing."""

_STOP = set("""a an the and or of to in on for with by is are be as at it its this that from into than then
which what when where how why not no can may each per over under between your their them they these those
also more most less such only very using used use uses we you our""".split())


class QuizAnswer(BaseModel):
    answer: str = Field(default="", max_length=2000)


class QuizGrade(BaseModel):
    quality: Quality
    why: str
    by: Literal["llm", "keywords"] = "llm"


def _words(text: str) -> dict[str, str]:
    """stem -> first original word. Crude stemming: lowercase, drop short/stop words, strip a trailing "s"."""
    out: dict[str, str] = {}
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if len(w) > 2 and w not in _STOP:
            out.setdefault(w.rstrip("s"), w)
    return out


def keyword_grade(card: Card, answer: str) -> QuizGrade:
    got = _words(answer)
    if not got:
        return QuizGrade(quality=1, why="Nothing written yet: no shame, apprentice. Read the answer and try again tomorrow.", by="keywords")
    back = _words(card.back)
    # Words the question already gives away prove nothing: only count what the answer adds.
    key = {k: w for k, w in back.items() if k not in _words(card.front)} or back
    hits = [key[k] for k in key if k in got]
    hit = len(hits) / len(key)
    q: Quality = 5 if hit >= 0.6 else 4 if hit >= 0.4 else 3 if hit >= 0.2 else 1
    why = (f"Rough guess (no LLM): your answer has {len(hits)} of {len(key)} key terms"
           + (f" ({', '.join(hits[:3])})." if hits else ". Compare with the answer and rate yourself honestly."))
    return QuizGrade(quality=q, why=why, by="keywords")


def grade(card: Card, answer: str) -> QuizGrade:
    if not answer.strip() or not llm.available():
        return keyword_grade(card, answer)
    res = llm.structured(
        system=persona.system_prompt("judge", GRADE_TASK),
        prompt=f"Question: {card.front}\nReference answer: {card.back}\nApprentice's answer:\n{answer}",
        schema=QuizGrade, effort="low", max_tokens=2000,
    )
    res.by = "llm"
    return res
