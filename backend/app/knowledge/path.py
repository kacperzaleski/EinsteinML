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

from app.shared import llm, mastery, store
from app.shared.schemas import MasteryEvent

router = APIRouter(prefix="/api")

BUDGET = 8
PASS = 0.6
_DRILLS: dict[str, dict] = {}


def demo() -> dict:
    return json.loads((store.FIXTURES / "path_demo.json").read_text(encoding="utf-8"))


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
    frontier = {tid for tid, t in topics.items() if tid in deadline and st[tid] != "known"
                and all(st.get(p) == "known" for p in t["prereqs"])}
    for t in topics.values():
        nodes.append({"id": t["id"], "kind": "topic", "label": t["name"], "state": st[t["id"]],
                      "due": deadline.get(t["id"]), "frontier": t["id"] in frontier, "lecture": t.get("lecture")})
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
    queue = deque((tid, 0) for tid in sub["topic_ids"] if tid in topics and st[tid] != "known")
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
            if p not in drill["seen"] and drill["st"].get(p) != "known":
                drill["seen"].add(p)
                drill["queue"].append((p, depth + 1))
    return _step(drill)
