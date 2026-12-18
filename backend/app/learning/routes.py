"""Owner: B."""
import logging
import uuid

from pydantic import BaseModel as _BaseModel

from fastapi import APIRouter, HTTPException

from app.knowledge.routes import get_assignment
from app.learning import interview, quiz_choices, quiz_grade, rpg, srs, tutor
from app.shared import llm, mastery, store
from app.shared.schemas import (Card, InterviewAnswer, InterviewQuestion, InterviewResult,
                                MasteryEvent, Review, TutorReply, TutorRequest)

log = logging.getLogger(__name__)
router = APIRouter(tags=["learning"])


def _cards() -> list[Card]:
    return [Card(**c) for c in store.load("cards", [])]


@router.post("/tutor", response_model=TutorReply)
def tutor_reply(req: TutorRequest):
    return tutor.reply(req, get_assignment(req.assignment_id))


@router.get("/interview/{concept_id}", response_model=InterviewQuestion)
def interview_question(concept_id: str):
    return interview.question(concept_id)


@router.post("/interview/judge", response_model=InterviewResult)
def interview_judge(ans: InterviewAnswer):
    res = interview.judge(ans)
    mastery.record(MasteryEvent(concept_id=res.concept_id, score=res.score, source="interview"))
    # Core loop: each concept the judge saw missing becomes a gap (graph.WEAK) and so a quest on the map.
    for cid in res.missing_concepts:
        if cid != res.concept_id:
            mastery.record(MasteryEvent(concept_id=cid, score=0.0, source="interview"))
    return res


@router.get("/quiz/today", response_model=list[Card])
def quiz_today():
    return srs.due(_cards())


@router.post("/quiz/{card_id}/review", response_model=Card)
def quiz_review(card_id: str, review: Review):
    cards = _cards()
    for i, c in enumerate(cards):
        if c.id == card_id:
            cards[i] = srs.review(c, review.quality)
            store.save("cards", cards)
            mastery.record(MasteryEvent(concept_id=c.concept_id, score=review.quality / 5, source="quiz"))
            return cards[i]
    raise HTTPException(404, "card not found")


@router.get("/quiz/{card_id}/choices", response_model=quiz_choices.Choices)
def quiz_card_choices(card_id: str):
    """4 options (1 correct) for the multiple-choice quiz; generated once per card and cached."""
    cards = _cards()
    card = next((c for c in cards if c.id == card_id), None)
    if not card:
        raise HTTPException(404, "card not found")
    return quiz_choices.get(card, cards)


@router.post("/quiz/{card_id}/grade", response_model=quiz_grade.QuizGrade)
def quiz_grade_answer(card_id: str, body: quiz_grade.QuizAnswer):
    """Suggest a rating for a typed answer; the student confirms it via /review."""
    card = next((c for c in _cards() if c.id == card_id), None)
    if not card:
        raise HTTPException(404, "card not found")
    try:
        return quiz_grade.grade(card, body.answer)
    except Exception as e:  # no key, provider error, bad JSON: the quiz must keep working
        log.warning("quiz grade: LLM failed (%s), using keyword guess", e)
        return quiz_grade.keyword_grade(card, body.answer)


@router.post("/cards", response_model=Card)
def add_card(card: Card):
    card.id = card.id or uuid.uuid4().hex[:8]
    store.append("cards", card)
    return card


@router.post("/mastery", response_model=MasteryEvent)
def add_mastery(event: MasteryEvent):
    mastery.record(event)
    return event


# ---------- RPG ----------

@router.get("/rpg/classes")
def rpg_classes():
    return {"classes": rpg.CLASSES, "quiz": rpg.PERSONALITY_QUIZ, "stat_names": rpg.STAT_NAMES}


@router.get("/rpg/profile", response_model=rpg.Profile)
def rpg_profile():
    return rpg.profile()


@router.post("/rpg/character", response_model=rpg.Profile)
def rpg_create_character(new: rpg.NewCharacter):
    try:
        rpg.create_character(new)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return rpg.profile()


class _SpecChange(_BaseModel):
    spec_id: str


@router.put("/rpg/spec", response_model=rpg.Profile)
def rpg_set_spec(body: _SpecChange):
    """The Academy: switch specialization any time; progress is kept."""
    try:
        rpg.set_spec(body.spec_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return rpg.profile()


@router.get("/rpg/items", response_model=list[rpg.Item])
def rpg_loot_table():
    """The item each concept drops when mastered (for map previews)."""
    from app.knowledge.graph import get_graph
    g = get_graph()
    return [rpg.item_for(c.id, g) for c in g.concepts]


# ---------- planner ----------

from datetime import date as _date  # noqa: E402



from app.learning import planner  # noqa: E402


class ProgressUpdate(_BaseModel):
    done: bool | None = None
    estimate_minutes: int | None = None
    spent_minutes: int | None = None
    add_minutes: int | None = None  # convenience: log time spent


@router.get("/plan", response_model=planner.Plan)
def get_plan(today: _date | None = None):
    """`today` is overridable for demos and tests."""
    return planner.current_plan(today)


@router.get("/plan/settings", response_model=planner.PlanSettings)
def get_plan_settings():
    return planner.get_settings()


@router.put("/plan/settings", response_model=planner.PlanSettings)
def put_plan_settings(s: planner.PlanSettings):
    planner.save_settings(s)
    return s


@router.put("/plan/assignments/{assignment_id}", response_model=planner.AssignmentProgress)
def put_assignment_progress(assignment_id: str, u: ProgressUpdate):
    get_assignment(assignment_id)  # 404 if unknown
    spent = u.spent_minutes
    if u.add_minutes:
        spent = planner.get_progress().get(assignment_id, planner.AssignmentProgress()).spent_minutes + u.add_minutes
    return planner.update_progress(assignment_id, done=u.done, estimate_minutes=u.estimate_minutes, spent_minutes=spent)


# ---------- mentor ----------

from app.learning import mentor  # noqa: E402


@router.post("/mentor", response_model=mentor.MentorReply)
def mentor_speak(req: mentor.MentorRequest):
    """What the Grandmaster says on this screen right now (marks what he said as said)."""
    return mentor.speak(req)
