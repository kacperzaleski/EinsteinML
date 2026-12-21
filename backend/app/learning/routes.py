"""Owner: B."""
import logging
import uuid

from pydantic import BaseModel as _BaseModel

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.knowledge.graph import get_graph
from app.knowledge.routes import get_assignment
from app.learning import cards as learning_cards, interview, moodle, quiz_choices, quiz_grade, rpg, srs, tutor
from app.shared import mastery, store
from app.shared.schemas import (AgentReply, AgentRequest, Card, InterviewAnswer, InterviewQuestion,
                                InterviewResult, MasteryEvent, Review, TutorReply, TutorRequest)

log = logging.getLogger(__name__)
router = APIRouter(tags=["learning"])
router.include_router(moodle.router)


@router.post("/agent", response_model=AgentReply)
def ask_game_agent(req: AgentRequest):
    from app.learning import game_agent
    return game_agent.reply(req)


def _cards() -> list[Card]:
    """The deck. A new game starts with cards built from the JKU Studienhandbuch for the student's study level."""
    raw = store.load("cards", None)
    if raw is None:
        from app.learning import jku_cards
        from app.shared import study
        deck = jku_cards.seed(study.get().level)
        store.save("cards", [c.model_dump(mode="json") for c in deck])
        return deck
    return [Card(**c) for c in raw]


@router.post("/tutor", response_model=TutorReply)
def tutor_reply(req: TutorRequest):
    assignment = _prepare_tutor_request(req)
    return tutor.reply(req, assignment)


@router.post("/tutor/stream")
def tutor_reply_stream(req: TutorRequest):
    assignment = _prepare_tutor_request(req)
    return StreamingResponse(tutor.reply_stream(req, assignment),
                             media_type="text/plain; charset=utf-8")


def _prepare_tutor_request(req: TutorRequest):
    assignment = get_assignment(req.assignment_id)
    attempts = tutor.attempt_count(req.assignment_id)
    if req.mode == "solution":
        if attempts < 2:
            raise HTTPException(403, "Try at least two tutor prompts in teach or hint mode before unlocking the solution.")
    elif req.message.strip():
        tutor.record_attempt(req.assignment_id)
    return assignment


@router.get("/tutor/status/{assignment_id}")
def tutor_status(assignment_id: str):
    get_assignment(assignment_id)
    attempts = tutor.attempt_count(assignment_id)
    return {"attempts": attempts, "solution_unlocked": attempts >= 2}


@router.get("/interview/{concept_id:path}", response_model=InterviewQuestion)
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
            concept = next((c for c in get_graph().concepts if c.id == cid), None)
            if concept:
                try:
                    learning_cards.ensure_concept_cards(concept)
                except Exception as e:
                    log.warning("auto card generation failed for %s (%s)", cid, e)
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
            prior_reviews = sum(1 for e in mastery.events()
                                if e.concept_id == c.concept_id and e.source == "quiz")
            score = srs.mastery_score(review.quality, prior_reviews + 1)
            mastery.record(MasteryEvent(concept_id=c.concept_id, score=score, source="quiz"))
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


@router.post("/cards/generate", response_model=learning_cards.GeneratedCards)
def generate_cards(req: learning_cards.GenerateRequest):
    if req.concept_id:
        concept = next((c for c in get_graph().concepts if c.id == req.concept_id), None)
        if not concept:
            raise HTTPException(404, "concept not found")
        generated, source = learning_cards.for_concept(concept, req.count)
    else:
        assignment = get_assignment(req.assignment_id)
        try:
            generated, source = learning_cards.for_assignment(assignment, req.count)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
    return learning_cards.GeneratedCards(cards=generated, source=source)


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
