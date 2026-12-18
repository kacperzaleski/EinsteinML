"""What Einstein, the grandmaster, says, and when. Owner: B.

Rule-based on purpose: it runs on every screen visit, so it must be instant, free and consistent.
(The LLM roles speak through persona.py.) Each rule fires at most once per trigger (state in the
"mentor" store), so he guides without nagging. Priority, highest first:
event reaction > onboarding > level up > new loot > deadline warning > daily greeting >
too-much-today guard > first-visit screen tip > (only when asked) next step / proverb.
"""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.knowledge import graph as kgraph
from app.learning import planner, rpg
from app.learning.persona import NAME
from app.shared import mastery, store

Mood = Literal["idle", "happy", "proud", "worried", "wise"]
MAX_LINES = 3


class MentorAction(BaseModel):
    label: str
    screen: str  # a ScreenId on the frontend
    concept_id: str | None = None
    assignment_id: str | None = None


class MentorLine(BaseModel):
    mood: Mood
    text: str
    actions: list[MentorAction] = []


class MentorEvent(BaseModel):
    type: Literal["interview_result", "quiz_done"]
    concept_id: str | None = None
    score: float | None = None
    missing: list[str] = []
    count: int | None = None


class MentorRequest(BaseModel):
    screen: str
    event: MentorEvent | None = None
    ask: bool = False  # the user clicked the Grandmaster: always answer something
    hour: int | None = Field(None, ge=0, le=23)  # user's local hour, for the greeting
    today: date | None = None  # overridable for tests/demos


class MentorReply(BaseModel):
    name: str = NAME
    lines: list[MentorLine]


class MentorState(BaseModel):
    level: int = 1
    item_ids: list[str] = []
    greeted_on: date | None = None
    warned_on: date | None = None
    rested_on: date | None = None
    onboarded_on: date | None = None  # the 'new face' welcome: once a day, not on every screen
    screens_seen: list[str] = []


SCREEN_TIPS = {
    "map": "This is the realm of Machine Learning. Zoom out to see the regions, zoom in to find the places. "
           "Red marks are gaps in your knowledge: they become quests. Mastering a place earns its treasure.",
    "planner": "A wise apprentice finishes early. I keep a buffer before every deadline and never pile on more new "
               "runes per day than a mind can hold. Tell me how much time you have; I'll do the arithmetic.",
    "quiz": "Every day, a few cards. Remember one and it returns later; forget one and it comes back tomorrow. "
            "Spaced repetition: dull name, powerful magic.",
    "interview": "Here you explain, I listen. No multiple choice, no hiding. If you can explain it simply, you know it. "
                 "If not, I'll tell you exactly which runes you're missing.",
    "tutor": "Bring me your assignment. I'll guide you with questions and hints; the full solution only if you "
             "insist, and you'll learn less that way.",
}

PROVERBS = [
    "Even gradient descent takes small steps. So should you.",
    "A model that memorizes the training set fails the exam. So does an apprentice.",
    "Regularize your ambitions, apprentice. A little bias never hurt anyone's variance.",
    "When stuck, return to the prerequisites. Most mysteries are just missing roads.",
    "Rest is part of training. Even the deepest network needs its learning rate to decay.",
    "Explain it to a rubber duck. If the duck looks confused, so are you.",
]


def _state() -> MentorState:
    return MentorState(**store.load("mentor", {}))


def _names() -> dict[str, str]:
    return {c.id: c.name for c in kgraph.get_graph().concepts}


def _event_lines(ev: MentorEvent, names: dict[str, str]) -> list[MentorLine]:
    if ev.type == "quiz_done":
        n = ev.count or 0
        return [MentorLine(mood="happy", text=f"{n} card{'s' * (n != 1)} reviewed. Memory is a muscle, apprentice, "
                                                "and you just trained it. Same time tomorrow.")]
    name = names.get(ev.concept_id or "", ev.concept_id or "that")
    s = ev.score or 0
    missing = [names.get(m, m) for m in ev.missing if m != ev.concept_id]
    if s >= 0.8:
        line = MentorLine(mood="proud", text=f"Splendid. You explained {name} like a true scholar. Few apprentices get there so fast.")
    elif s >= 0.5:
        line = MentorLine(mood="happy", text=f"Good. You have the shape of {name}; now sharpen the edges.")
    else:
        line = MentorLine(mood="worried", text=f"No shame in it, apprentice. {name} is a tough beast. We'll come back stronger.")
    lines = [line]
    if missing:
        first = ev.missing[0] if ev.missing[0] != ev.concept_id else ev.missing[-1]
        lines.append(MentorLine(
            mood="wise",
            text=f"Your explanation shows some missing runes: {', '.join(missing[:3])}. I've marked them on your map as quests.",
            actions=[MentorAction(label=f"Learn {names.get(first, first)}", screen="interview", concept_id=first),
                     MentorAction(label="Open map", screen="map")]))
    return lines


def _first_quest_action(plan: planner.Plan, names: dict[str, str]) -> MentorAction | None:
    today = plan.days[0] if plan.days and plan.days[0].date == plan.today else None
    for i in today.items if today else []:
        if i.kind == "review":
            return MentorAction(label="Start with the daily quiz", screen="quiz")
        if i.kind == "learn" and i.concept_id:
            return MentorAction(label=f"Learn {names.get(i.concept_id, i.concept_id)}", screen="interview", concept_id=i.concept_id)
        if i.kind == "work":
            return MentorAction(label=i.title, screen="tutor", assignment_id=i.assignment_id)
    return None


def speak(req: MentorRequest) -> MentorReply:
    today = req.today or date.today()
    st, names = _state(), _names()
    lines: list[MentorLine] = []

    if req.event:
        lines += _event_lines(req.event, names)

    profile = rpg.profile()
    if not profile.character:
        if st.onboarded_on == today:
            return MentorReply(lines=lines[:MAX_LINES])  # welcomed already today: only event reactions
        st.onboarded_on = today
        store.save("mentor", st)
        lines.append(MentorLine(mood="wise", text=f"Ah, a new face. Welcome, apprentice. I am {NAME}, keeper of this realm "
                                                  "of Machine Learning. I'll guide your training, test you, and tell you the truth."))
        lines.append(MentorLine(mood="idle", text="First, tell me where you are with AI and what you want to learn or build. "
                                                  "I'll suggest a track and tune my explanations to your starting point."))
        return MentorReply(lines=lines[:MAX_LINES])

    hero = profile.character.name
    if profile.level > st.level:
        lines.append(MentorLine(mood="proud", text=f"Level {profile.level}, {hero}! The realm takes notice. "
                                                   f"Your {profile.hero_class.name if profile.hero_class else 'training'} grows stronger."))
    new_items = [i for i in profile.items if i.id not in st.item_ids]
    if new_items:
        i = new_items[0]
        more = f" And {len(new_items) - 1} more treasure{'s' * (len(new_items) > 2)} in your bag." if len(new_items) > 1 else ""
        lines.append(MentorLine(mood="happy", text=f"You've earned the {i.name}, a {i.rarity} treasure. {i.flavor}{more}",
                                actions=[MentorAction(label="Open map", screen="map")]))

    plan = planner.current_plan(today)
    late = [a for a in plan.assignments if a.status in ("at_risk", "uses_buffer")]
    if late and st.warned_on != today:
        a = late[0]
        fix = ""
        if plan.rescue and plan.rescue.possible:
            fix = f" With {plan.rescue.daily_minutes} minutes a day we'd make it."
        elif plan.rescue:
            fix = " Even working day and night won't fit everything. We must choose what to drop."
        mood: Mood = "worried" if a.status == "at_risk" else "wise"
        lines.append(MentorLine(mood=mood, text=f"A word of warning: '{a.title}' is due in {a.days_left} days and "
                                                f"{'we are behind' if a.status == 'at_risk' else 'it is eating its buffer'}.{fix}",
                                actions=[MentorAction(label="Open planner", screen="planner")]))
        st.warned_on = today

    if st.greeted_on != today:
        part = "morning" if (req.hour or 9) < 12 else "afternoon" if (req.hour or 9) < 18 else "evening"
        day = plan.days[0] if plan.days and plan.days[0].date == today else None
        if day is None:
            text = f"Good {part}, {hero}. A rest day, by your own plan. Rest well; the runes settle while you sleep."
        elif not day.items:
            text = f"Good {part}, {hero}. Nothing is planned for today. Wander the map if you're curious."
        else:
            text = (f"Good {part}, {hero}. Today: {len(day.items)} quest{'s' * (len(day.items) != 1)}, "
                    f"about {day.load} minutes. Not a minute more than you allowed.")
        act = _first_quest_action(plan, names)
        lines.append(MentorLine(mood="happy", text=text, actions=[act] if act else []))
        st.greeted_on = today

    new_today = {e.concept_id for e in mastery.events() if e.at.date() == today and e.score > 0}
    first_seen = {}
    for e in sorted(mastery.events(), key=lambda e: e.at):
        first_seen.setdefault(e.concept_id, e.at.date())
    new_today = {c for c in new_today if first_seen.get(c) == today}
    if len(new_today) >= plan.settings.max_new_concepts and st.rested_on != today:
        lines.append(MentorLine(mood="wise", text=f"{len(new_today)} new runes today. That's enough, apprentice. "
                                                  "Let them settle; tomorrow's reviews will make them stick."))
        st.rested_on = today

    if req.screen not in st.screens_seen and req.screen in SCREEN_TIPS:
        lines.append(MentorLine(mood="wise", text=SCREEN_TIPS[req.screen]))
        st.screens_seen.append(req.screen)

    if req.ask and not lines:
        act = _first_quest_action(plan, names)
        if act:
            lines.append(MentorLine(mood="wise", text="Next on your path, apprentice:", actions=[act]))
        lines.append(MentorLine(mood="idle", text=PROVERBS[(today.toordinal() + len(req.screen)) % len(PROVERBS)]))

    st.level = profile.level
    st.item_ids = [i.id for i in profile.items]
    store.save("mentor", st)
    return MentorReply(lines=lines[:MAX_LINES])
