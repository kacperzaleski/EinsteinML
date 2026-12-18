"""Daily study planner. Owner: B.

Turns open assignments into a day-by-day plan that
- learns what each assignment needs, prerequisite gaps first, before working on it,
- aims to finish `buffer_days` before every deadline (the buffer stays free for surprises),
- never plans more than `daily_minutes` per study day or more than `max_new_concepts` new concepts per day,
- puts the most urgent work first: earliest target date first (EDF, optimal for meeting deadlines).

`build_plan` is a pure function (easy to test); `current_plan` loads everything from the stores.
"""
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, Field

from app.knowledge import graph as kgraph
from app.shared import store
from app.shared.schemas import Card, Course, GraphView

HORIZON_DAYS = 90
REVIEW_MIN_PER_CARD = 1.5
REVIEW_SHARE = 0.25  # reviews take at most this share of a day
WORK_CHUNK = 60
MIN_WORK_SLOT = 30  # a work chunk may be split to use up the rest of a day, but not into crumbs
LEARN_MIN = {"learning": 20}  # partly known concepts are quicker; everything else uses DEFAULT_LEARN_MIN
DEFAULT_LEARN_MIN = 30


class PlanSettings(BaseModel):
    daily_minutes: int = Field(90, ge=15, le=600)
    buffer_days: int = Field(2, ge=0, le=14)
    max_new_concepts: int = Field(2, ge=1, le=8)
    study_weekdays: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5, 6])  # 0 = Monday


class AssignmentProgress(BaseModel):
    done: bool = False
    estimate_minutes: int = Field(180, ge=15, le=6000)
    spent_minutes: int = Field(0, ge=0)


class PlanItem(BaseModel):
    kind: Literal["review", "learn", "work"]
    title: str
    minutes: int
    assignment_id: str | None = None
    concept_id: str | None = None


class PlanDay(BaseModel):
    date: date
    capacity: int
    load: int
    items: list[PlanItem]


AssignmentStatus = Literal["on_track", "uses_buffer", "at_risk", "done"]


class AssignmentPlan(BaseModel):
    id: str
    title: str
    course_id: str
    due: date
    target: date  # due - buffer
    remaining_minutes: int
    learn_concepts: list[str]  # concept ids still to learn for it, in order
    finish: date | None  # projected; None = doesn't fit in the horizon
    status: AssignmentStatus
    days_left: int


class Plan(BaseModel):
    today: date
    settings: PlanSettings
    days: list[PlanDay]
    assignments: list[AssignmentPlan]  # most urgent first
    warnings: list[str]
    rescue: "Rescue | None" = None  # set when something is late or eats its buffer


class Rescue(BaseModel):
    """Smallest settings change that puts every assignment back on track (None fields = no change needed)."""
    daily_minutes: int
    max_new_concepts: int
    possible: bool  # False: even 10 h/day and 8 new concepts/day can't make it; triage needed


class _Unit(BaseModel):
    item: PlanItem
    new_concept: bool


def _depths(view: GraphView) -> dict[str, int]:
    parents: dict[str, list[str]] = {}
    for e in view.graph.edges:
        parents.setdefault(e.concept, []).append(e.prereq)
    memo: dict[str, int] = {}

    def d(c: str) -> int:
        if c not in memo:
            memo[c] = 0
            memo[c] = 1 + max((d(p) for p in parents.get(c, [])), default=-1)
        return memo[c]

    return {c.id: d(c.id) for c in view.graph.concepts}


def build_plan(courses: list[Course], view: GraphView, cards: list[Card],
               progress: dict[str, AssignmentProgress], settings: PlanSettings, today: date) -> Plan:
    state = {s.concept_id: s.state for s in view.statuses}
    names = {c.id: c.name for c in view.graph.concepts}
    depth = _depths(view)

    open_asg = []
    for c in courses:
        for a in c.assignments:
            p = progress.get(a.id, AssignmentProgress())
            if a.due and not p.done:
                open_asg.append((a, p))
    open_asg.sort(key=lambda ap: (ap[0].due, ap[0].id))

    # Units per assignment, in the order they must happen. A concept is learned once, for the
    # earliest-due assignment that needs it.
    claimed: set[str] = set()
    queues: dict[str, list[_Unit]] = {}
    learn_ids: dict[str, list[str]] = {}
    for a, p in open_asg:
        need = {cid for cid in a.concept_ids if state.get(cid) != "mastered"}
        for cid in a.concept_ids:
            need |= {anc for anc in kgraph.ancestors(view.graph, cid) if state.get(anc) in ("gap", "learning")}
        order = sorted(need - claimed, key=lambda c: (depth.get(c, 0), c))
        claimed |= need
        units = [_Unit(item=PlanItem(kind="learn", title=f"Learn {names.get(cid, cid)}", concept_id=cid, assignment_id=a.id,
                                     minutes=LEARN_MIN.get(state.get(cid, ""), DEFAULT_LEARN_MIN)), new_concept=True)
                 for cid in order]
        left = max(0, p.estimate_minutes - p.spent_minutes)
        n = -(-left // WORK_CHUNK)
        for i in range(n):
            m = min(WORK_CHUNK, left - i * WORK_CHUNK)
            units.append(_Unit(item=PlanItem(kind="work", title=f"{a.title} ({i + 1}/{n})", minutes=m, assignment_id=a.id),
                               new_concept=False))
        queues[a.id] = units
        learn_ids[a.id] = order

    due_reviews: dict[date, int] = {}
    for card in cards:
        d = max(card.due, today)
        due_reviews[d] = due_reviews.get(d, 0) + 1

    # Day-by-day EDF fill.
    finish: dict[str, date] = {}
    days: list[PlanDay] = []
    for offset in range(HORIZON_DAYS):
        if all(not q for q in queues.values()) and offset > 13:
            break
        day = today + timedelta(days=offset)
        if day.weekday() not in settings.study_weekdays:
            continue
        cap = settings.daily_minutes
        items: list[PlanItem] = []
        if n_rev := due_reviews.get(day, 0):
            m = min(round(n_rev * REVIEW_MIN_PER_CARD), int(cap * REVIEW_SHARE))
            m = max(m, 5)
            items.append(PlanItem(kind="review", title=f"Daily quiz ({n_rev} cards)", minutes=m))
        used, new = sum(i.minutes for i in items), 0
        for a, _ in open_asg:
            q = queues[a.id]
            while q:
                u = q[0]
                free = cap - used
                if u.item.kind == "work" and MIN_WORK_SLOT <= free < u.item.minutes:
                    part = u.item.model_copy(update={"minutes": free})
                    q[0] = _Unit(item=u.item.model_copy(update={"minutes": u.item.minutes - free}), new_concept=False)
                    items.append(part)
                    used += free
                    break
                if u.item.minutes > free or (u.new_concept and new >= settings.max_new_concepts):
                    break  # keep each assignment's order; try the next assignment
                items.append(u.item)
                used += u.item.minutes
                new += u.new_concept
                q.pop(0)
            if not q and a.id not in finish:
                finish[a.id] = day
        days.append(PlanDay(date=day, capacity=cap, load=used, items=items))

    asg_plans: list[AssignmentPlan] = []
    for a, p in open_asg:
        target = a.due - timedelta(days=settings.buffer_days)
        f = finish.get(a.id)
        status: AssignmentStatus = ("on_track" if f and f <= target else "uses_buffer" if f and f <= a.due else "at_risk")
        remaining = sum(u.minutes for u in _all_units(a.id, days)) + sum(u.item.minutes for u in queues[a.id])
        asg_plans.append(AssignmentPlan(id=a.id, title=a.title, course_id=a.course_id, due=a.due, target=target,
                                        remaining_minutes=remaining, learn_concepts=learn_ids[a.id], finish=f,
                                        status=status, days_left=(a.due - today).days))
    for c in courses:
        for a in c.assignments:
            if progress.get(a.id, AssignmentProgress()).done and a.due:
                asg_plans.append(AssignmentPlan(id=a.id, title=a.title, course_id=a.course_id, due=a.due,
                                                target=a.due - timedelta(days=settings.buffer_days), remaining_minutes=0,
                                                learn_concepts=[], finish=None, status="done", days_left=(a.due - today).days))

    warnings = []
    for ap in asg_plans:
        if ap.status == "at_risk":
            warnings.append(f"'{ap.title}' is due {ap.due} ({ap.days_left} days) and won't be finished in time at this pace.")
        elif ap.status == "uses_buffer":
            warnings.append(f"'{ap.title}' only fits by using its buffer days. Consider starting it sooner.")
    return Plan(today=today, settings=settings, days=days, assignments=asg_plans, warnings=warnings)


def _all_units(assignment_id: str, days: list[PlanDay]) -> list[PlanItem]:
    return [i for d in days for i in d.items if i.assignment_id == assignment_id]


def with_rescue_hint(plan_fn, settings: PlanSettings) -> Plan:
    """Plan; if anything is late or eats its buffer, find the gentlest change that fixes it:
    first more minutes per day, and only then more new concepts per day (that's what overwhelms)."""
    plan = plan_fn(settings)
    if not any(a.status in ("at_risk", "uses_buffer") for a in plan.assignments):
        return plan
    ok = lambda p: all(a.status in ("on_track", "done") for a in p.assignments)  # noqa: E731
    for new_cap in range(settings.max_new_concepts, 9):
        for minutes in range(settings.daily_minutes, 601, 15):
            if ok(plan_fn(settings.model_copy(update={"daily_minutes": minutes, "max_new_concepts": new_cap}))):
                plan.rescue = Rescue(daily_minutes=minutes, max_new_concepts=new_cap, possible=True)
                return plan
    plan.rescue = Rescue(daily_minutes=600, max_new_concepts=8, possible=False)
    return plan


# ---------- stores ----------

def get_settings() -> PlanSettings:
    return PlanSettings(**store.load("plan_settings", {}))


def save_settings(s: PlanSettings) -> None:
    store.save("plan_settings", s)


def get_progress() -> dict[str, AssignmentProgress]:
    return {k: AssignmentProgress(**v) for k, v in store.load("assignment_progress", {}).items()}


def update_progress(assignment_id: str, **changes) -> AssignmentProgress:
    allp = get_progress()
    p = allp.get(assignment_id, AssignmentProgress()).model_copy(update={k: v for k, v in changes.items() if v is not None})
    p = AssignmentProgress.model_validate(p.model_dump())
    allp[assignment_id] = p
    store.save("assignment_progress", {k: v.model_dump() for k, v in allp.items()})
    return p


def todays_concepts(today: date | None = None) -> list[str]:
    """Concepts the plan schedules for today (no rescue search: cheap enough for every profile call)."""
    today = today or date.today()
    courses, view = kgraph.get_courses(), kgraph.view()
    cards = [Card(**c) for c in store.load("cards", [])]
    p = build_plan(courses, view, cards, get_progress(), get_settings(), today)
    return [i.concept_id for i in (p.days[0].items if p.days and p.days[0].date == today else []) if i.concept_id]


def current_plan(today: date | None = None, settings: PlanSettings | None = None) -> Plan:
    today = today or date.today()
    courses, view = kgraph.get_courses(), kgraph.view()
    cards = [Card(**c) for c in store.load("cards", [])]
    progress = get_progress()
    return with_rescue_hint(lambda s: build_plan(courses, view, cards, progress, s, today), settings or get_settings())


Plan.model_rebuild()
