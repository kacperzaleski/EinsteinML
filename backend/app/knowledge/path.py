"""Path view (topics -> subtasks -> deliverables) and the drill-down diagnosis.

Drill idea: ask the HARD question of each topic first. Pass -> known, stop on that branch.
Fail -> breadth-first into its prereqs (skipping known ones). Budget 8 questions.
"""
import json
import re
import uuid
from collections import deque

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.shared import llm, mastery, store, study
from app.shared.schemas import MasteryEvent

router = APIRouter(prefix="/api")

BUDGET = 8
PASS = 0.6
DONE = {"known", "assumed"}  # states that count as behind the student
_DRILLS: dict[str, dict] = {}


MOODLE_DERIVED = store.DATA / "variants" / "v3_submit.json"  # from the earlier Moodle download, no login
OPEN_DELIVERABLES = 4
_cache: dict = {}


def demo() -> dict:
    """Real courses from the downloaded Moodle data when present, else the committed demo fixture."""
    if MOODLE_DERIVED.exists():
        mtime = MOODLE_DERIVED.stat().st_mtime
        if _cache.get("mtime") != mtime:
            try:
                _cache.update(mtime=mtime, data=_from_moodle(json.loads(MOODLE_DERIVED.read_text(encoding="utf-8"))))
            except (KeyError, TypeError, ValueError):
                _cache.update(mtime=mtime, data=None)
        if _cache.get("data"):
            return _cache["data"]
    return json.loads((store.FIXTURES / "path_demo.json").read_text(encoding="utf-8"))


def _words(text: str) -> list[str]:
    stop = {"the", "and", "for", "with", "from", "that", "this", "into", "are", "its", "what", "how", "why"}
    return [w for w in re.findall(r"[A-Za-z][A-Za-z-]{3,}", text.lower()) if w not in stop]


def _from_moodle(v: dict) -> dict:
    """View C data (courses, lectures, topics, assignments split into tasks, question bank) -> path shape."""
    today = v.get("today") or ""
    courses = {c["key"]: c for c in v["courses"]}
    lectures = {lec["id"]: lec for lec in v["lectures"]}
    raw = {t["id"]: t for t in v["topics"]}
    qbank = v.get("questions") or {}

    def open_(a):
        return a.get("tasks") and a.get("due") and a["due"][:10] >= today and not a.get("submitted")
    pick = sorted((a for a in v["assignments"] if open_(a)), key=lambda a: a["due"])[:OPEN_DELIVERABLES]
    if not pick:  # nothing open: show the latest ones instead of an empty map
        pick = sorted((a for a in v["assignments"] if a.get("tasks") and a.get("due")), key=lambda a: a["due"])[-OPEN_DELIVERABLES:]

    deliverables, needed = [], set()
    for a in pick:
        course = courses.get(a["course"], {})
        subs = []
        for i, t in enumerate(a["tasks"]):
            tids = [x for x in t.get("topics", []) if x in raw]
            needed.update(tids)
            subs.append({"id": f"{a['id']}-{i + 1}", "title": t["title"], "points": t.get("pts", ""), "topic_ids": tids})
        kind = "exercise" if a.get("type") == "checkmark" else a.get("type") if a.get("type") in ("quiz", "presentation", "exam", "lab") else "assignment"
        deliverables.append({"id": a["id"], "title": f"{course.get('title', a['course'])}: {a['name']}", "kind": kind,
                             "due": a["due"][:10], "url": a.get("url"), "subtasks": subs})

    keep, stack = set(), list(needed)  # only topics these deliverables reach
    while stack:
        tid = stack.pop()
        if tid in keep or tid not in raw:
            continue
        keep.add(tid)
        stack.extend(raw[tid].get("pre", []))

    topics = []
    for tid in sorted(keep):
        t = raw[tid]
        qs = qbank.get(tid) or []
        q = next((x for x in qs if x.get("t") == "mc"), None) or (qs[0] if qs else None)
        if q and q.get("t") == "mc":
            hard, model = q["q"], q["o"][q["a"]] if isinstance(q.get("a"), int) and q["a"] < len(q.get("o", [])) else ""
        elif q:
            hard, model = q["q"], q.get("m", "")
        else:
            hard, model = f"Explain {t['name']}: what it is, how it works, and where it shows up in your assignment.", ""
        lec = lectures.get(t.get("lec"), {})
        bsc = lec.get("kind") == "BG"
        world = "Bachelor foundations" if bsc else courses.get(lec.get("course"), {}).get("title") or lec.get("course")
        topics.append({"id": tid, "name": t["name"], "lecture": lec.get("title"), "level": "bsc" if bsc else "msc",
                       "world": world, "prereqs": [p for p in t.get("pre", []) if p in keep],
                       "question_hard": hard, "keywords": (_words(model) or _words(t["name"]))[:5]})
    return {"course": {"id": "moodle", "title": "Your Moodle courses"}, "deliverables": deliverables, "topics": topics}


def _topics(d: dict) -> dict[str, dict]:
    return {t["id"]: t for t in d["topics"]}


def _subtree(topics: dict[str, dict], tid: str) -> set[str]:
    out, stack = set(), [tid]
    while stack:
        t = stack.pop()
        if t in out or t not in topics:
            continue
        out.add(t)
        stack.extend(topics[t]["prereqs"])
    return out


def _state(score: float | None) -> str:
    if score is None:
        return "unchecked"
    return "known" if score >= 0.7 else "partial" if score >= 0.4 else "gap"


def _states(topics: dict[str, dict]) -> dict[str, str]:
    sc = mastery.scores()
    st = {tid: _state(sc.get(tid)) for tid in topics}
    for tid in list(topics):
        if st[tid] == "known":
            for p in _subtree(topics, tid):
                st[p] = "known"
    if study.get().level == "master":  # a master's student has the bachelor foundations behind them
        for tid, t in topics.items():
            if t.get("level") == "bsc" and st[tid] == "unchecked":
                st[tid] = "assumed"
    return st


@router.get("/path")
def get_path():
    d = demo()
    topics = _topics(d)
    st = _states(topics)
    nodes, edges = [], []
    deadline: dict[str, str] = {}  # topic -> earliest due date of a deliverable it feeds
    for t in topics.values():
        for p in t["prereqs"]:
            edges.append({"source": p, "target": t["id"]})
    for dl in d["deliverables"]:
        nodes.append({"id": dl["id"], "kind": "deliverable", "label": dl["title"], "state": None,
                      "due": dl["due"], "frontier": False, "lecture": None})
        for s in dl["subtasks"]:
            nodes.append({"id": s["id"], "kind": "subtask", "label": s["title"], "state": None,
                          "due": dl["due"], "frontier": False, "lecture": None})
            edges.append({"source": s["id"], "target": dl["id"]})
            for tid in s["topic_ids"]:
                edges.append({"source": tid, "target": s["id"]})
                for r in _subtree(topics, tid):
                    if r not in deadline or dl["due"] < deadline[r]:
                        deadline[r] = dl["due"]
    frontier = {tid for tid, t in topics.items() if tid in deadline and st[tid] not in DONE
                and all(st.get(p) in DONE for p in t["prereqs"])}
    for t in topics.values():
        nodes.append({"id": t["id"], "kind": "topic", "label": t["name"], "state": st[t["id"]],
                      "due": deadline.get(t["id"]), "frontier": t["id"] in frontier, "lecture": t.get("lecture"),
                      "world": t.get("world")})
    nxt = sorted(frontier, key=lambda tid: (deadline[tid], tid))
    return {"nodes": nodes, "edges": edges, "next": nxt}


def _keyword_score(topic: dict, answer: str) -> float:
    a = answer.strip().lower()
    if not a or "don't know" in a or "dont know" in a or "no idea" in a:
        return 0.0
    kws = topic.get("keywords") or []
    return sum(1 for k in kws if k.lower() in a) / len(kws) if kws else 0.0


def grade(topic: dict, answer: str) -> float:
    if llm.available():
        try:
            system = ("You grade a student's answer to an exam question. Reply with ONLY a number between 0 and 1 "
                      "(1 = fully correct and complete, 0 = wrong or no answer).")
            msg = (f"Topic: {topic['name']}\nQuestion: {topic['question_hard']}\n"
                   f"A good answer mentions: {', '.join(topic.get('keywords', []))}\nStudent answer: {answer}")
            text = llm.complete(system, [{"role": "user", "content": msg}], max_tokens=300)
            m = re.search(r"\d*\.?\d+", text)
            if m:
                return max(0.0, min(1.0, float(m.group())))
        except Exception:
            pass
    return _keyword_score(topic, answer)


class DrillStart(BaseModel):
    subtask_id: str


class DrillAnswer(BaseModel):
    drill_id: str
    answer: str


def _step(drill: dict) -> dict:
    topics = drill["topics"]
    if drill["queue"] and drill["budget"] > 0:
        tid, depth = drill["queue"][0]
        t = topics[tid]
        return {"drill_id": drill["id"], "done": False, "topic_id": tid, "topic_name": t["name"],
                "question": t["question_hard"], "depth": depth, "budget_left": drill["budget"]}
    failed = drill["failed"]
    start_here = [t for t in failed if not any(p in failed for p in topics[t]["prereqs"])]
    names = ", ".join(topics[t]["name"] for t in start_here) or "nothing"
    expl = (f"Asked {BUDGET - drill['budget']} questions, hardest first. Known: {len(drill['known'])}, "
            f"gaps: {len(failed)}. Start explaining at: {names}.")
    return {"drill_id": drill["id"], "done": True, "known": drill["known"], "gaps": failed,
            "start_here": start_here, "explanation": expl}


@router.post("/drill/start")
def drill_start(body: DrillStart):
    d = demo()
    sub = next((s for dl in d["deliverables"] for s in dl["subtasks"] if s["id"] == body.subtask_id), None)
    if sub is None:
        raise HTTPException(404, f"unknown subtask {body.subtask_id}")
    topics = _topics(d)
    st = _states(topics)
    queue = deque((tid, 0) for tid in sub["topic_ids"] if tid in topics and st[tid] not in DONE)
    drill = {"id": uuid.uuid4().hex, "topics": topics, "queue": queue, "seen": {t for t, _ in queue},
             "budget": BUDGET, "known": [], "failed": [], "st": st}
    _DRILLS[drill["id"]] = drill
    return _step(drill)


@router.post("/drill/answer")
def drill_answer(body: DrillAnswer):
    drill = _DRILLS.get(body.drill_id)
    if drill is None:
        raise HTTPException(404, "unknown drill")
    if not drill["queue"] or drill["budget"] <= 0:
        return _step(drill)
    tid, depth = drill["queue"].popleft()
    topic = drill["topics"][tid]
    score = grade(topic, body.answer)
    drill["budget"] -= 1
    mastery.record(MasteryEvent(concept_id=tid, score=score, source="interview"))
    if score >= PASS:
        drill["known"].append(tid)
    else:
        drill["failed"].append(tid)
        for p in topic["prereqs"]:
            if p not in drill["seen"] and drill["st"].get(p) not in DONE:
                drill["seen"].add(p)
                drill["queue"].append((p, depth + 1))
    return _step(drill)
