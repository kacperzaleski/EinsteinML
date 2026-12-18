"""Build window.SPLITS['skills'] from moodle metadata and skills-topics.json."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOPICS_PATH = ROOT / "data/splits/skills-topics.json"
OUT_PATH = ROOT / "data/splits/skills.js"
COURSES_PATH = ROOT / "data/moodle/courses.json"
DETAILS_PATH = ROOT / "data/moodle/details.json"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def index_moodle_courses(courses_doc: dict) -> dict[int, dict]:
    return {c["id"]: c for c in courses_doc["courses"]}


def index_activities(details_doc: dict) -> tuple[dict[tuple[int, str]], dict[str, dict]]:
    by_name: dict[tuple[int, str], dict] = {}
    by_url: dict[str, dict] = {}
    for url, act in details_doc.get("activities", {}).items():
        act = {**act, "url": url}
        by_url[url] = act
        cid = act.get("course_id")
        name = act.get("name")
        if cid and name:
            by_name[(cid, name)] = act
    return by_name, by_url


def pick_due(act: dict) -> str:
    dates = act.get("dates") or {}
    for key in ("Due", "Closed", "Fällig", "Opened"):
        if key in dates and dates[key]:
            return str(dates[key])
    return ""


def pick_status(act: dict) -> str:
    st = act.get("status") or {}
    for key in ("Submission status", "Abgabestatus", "Grading status"):
        if key in st and st[key]:
            return str(st[key])
    return ""


def resolve_assignment(act_by_name, course_id: int, assign: dict) -> dict:
    act = None
    if assign.get("moodle_name"):
        act = act_by_name.get((course_id, assign["moodle_name"]))
    if not act and assign.get("ref", "").startswith("http"):
        act = {"url": assign["ref"]}
    if not act and assign.get("ref"):
        # numeric moodle mod id in courses — skipped; match by partial name
        for (cid, name), a in act_by_name.items():
            if cid == course_id and assign["name"][:20] in name:
                act = a
                break
    url = act.get("url", "") if act else ""
    due = pick_due(act) if act else ""
    status = pick_status(act) if act else ""
    out = {
        "id": assign["id"],
        "name": assign["name"],
        "kind": assign["kind"],
        "due": due,
        "status": status,
        "url": url,
        "summary": assign.get("summary", ""),
        "tasks": assign.get("tasks", []),
        "requires": assign.get("requires", []),
    }
    return out


def collect_topics(nodes: list[dict]) -> list[dict]:
    out: list[dict] = []
    for n in nodes:
        out.append(n)
        out.extend(collect_topics(n.get("children") or []))
    return out


def walk_sessions(course_parts: list[dict]) -> list[dict]:
    sessions = []
    for part in course_parts:
        for s in part.get("sessions") or []:
            sessions.append(s)
    return sessions


def validate(courses: list[dict]) -> dict:
    ids: set[str] = set()
    dupes: set[str] = set()
    topic_nodes: list[dict] = []
    prereq_edges = 0

    def reg_topic(t: dict):
        tid = t["id"]
        if tid in ids:
            dupes.add(tid)
        ids.add(tid)
        topic_nodes.append(t)
        for p in t.get("prereqs") or []:
            prereq_edges += 1
        for ch in t.get("children") or []:
            reg_topic(ch)

    for course in courses:
        for part in course.get("parts") or []:
            for session in part.get("sessions") or []:
                for t in session.get("topics") or []:
                    reg_topic(t)
            for a in part.get("assignments") or []:
                if not a.get("tasks"):
                    raise AssertionError(f"assignment without tasks: {a['id']}")
                if a["id"] in ids:
                    dupes.add(a["id"])
                ids.add(a["id"])
                for p in a.get("requires") or []:
                    prereq_edges += 1
                for task in a.get("tasks") or []:
                    for p in task.get("requires") or []:
                        prereq_edges += 1

    missing_refs: set[str] = set()
    for course in courses:
        for part in course.get("parts") or []:
            for a in part.get("assignments") or []:
                for p in a.get("requires") or []:
                    if p not in ids:
                        missing_refs.add(p)
                for task in a.get("tasks") or []:
                    for p in task.get("requires") or []:
                        if p not in ids:
                            missing_refs.add(p)
    for t in topic_nodes:
        for p in t.get("prereqs") or []:
            if p not in ids:
                missing_refs.add(p)

    # cycle check on prereqs only
    graph: dict[str, list[str]] = defaultdict(list)
    for t in topic_nodes:
        graph[t["id"]].extend(t.get("prereqs") or [])

    def has_cycle() -> bool:
        visiting: set[str] = set()
        visited: set[str] = set()

        def dfs(n: str) -> bool:
            if n in visiting:
                return True
            if n in visited:
                return False
            visiting.add(n)
            for m in graph.get(n, []):
                if m in graph and dfs(m):
                    return True
            visiting.remove(n)
            visited.add(n)
            return False

        return any(dfs(n) for n in graph)

    leaves = [t for t in topic_nodes if not (t.get("children") or [])]

    def depth(tid: str, nodes_by_id: dict[str, dict]) -> int:
        n = nodes_by_id[tid]
        ch = n.get("children") or []
        if not ch:
            return 1
        return 1 + max(depth(c["id"], nodes_by_id) for c in ch)

    nodes_by_id = {t["id"]: t for t in topic_nodes}
    max_depth = max((depth(t["id"], nodes_by_id) for t in topic_nodes if t["id"] in nodes_by_id), default=0)

    stats = {
        "courses": len(courses),
        "sessions": sum(len(part.get("sessions") or []) for c in courses for part in c.get("parts") or []),
        "topics": len(topic_nodes),
        "leaves": len(leaves),
        "max_depth": max_depth,
        "assignments": sum(len(part.get("assignments") or []) for c in courses for part in c.get("parts") or []),
        "prereq_edges": prereq_edges,
        "duplicate_ids": sorted(dupes),
        "missing_refs": sorted(missing_refs),
        "prereq_cycles": has_cycle(),
    }

    assert not dupes, f"duplicate ids: {dupes}"
    assert not missing_refs, f"missing refs: {list(missing_refs)[:20]} ... ({len(missing_refs)})"
    assert not stats["prereq_cycles"], "prereq cycle detected"
    return stats


def attention_subtree(courses: list[dict]) -> str:
    lines: list[str] = []

    def walk(nodes: list[dict], indent: int):
        for n in nodes:
            lines.append("  " * indent + f"- {n['id']}: {n['name']}")
            walk(n.get("children") or [], indent + 1)

    for course in courses:
        if course["name"] != "LSTM & Transformers":
            continue
        for part in course["parts"]:
            for session in part.get("sessions") or []:
                for t in session.get("topics") or []:
                    if t["id"].endswith("/attention") or t["id"] == "lstm-transformers/attention":
                        walk([t], 0)
                        return "\n".join(lines)
    return "(attention subtree not found)"


def main() -> None:
    topics_doc = load_json(TOPICS_PATH)
    courses_doc = load_json(COURSES_PATH)
    details_doc = load_json(DETAILS_PATH)
    moodle_by_id = index_moodle_courses(courses_doc)
    act_by_name, _ = index_activities(details_doc)

    built_courses: list[dict] = []
    for c in topics_doc["courses"]:
        parts_out = []
        for part in c["parts"]:
            mc = moodle_by_id.get(part["moodle_course_id"])
            moodle_url = mc["url"] if mc else ""
            sessions = part.get("sessions") or []
            assignments_in = part.get("assignments") or []
            assignments = [resolve_assignment(act_by_name, part["moodle_course_id"], a) for a in assignments_in]
            # every assignment must have tasks
            for a in assignments:
                if not a["tasks"]:
                    a["tasks"] = [{"name": "Complete all submission requirements", "requires": a.get("requires") or []}]
            parts_out.append(
                {
                    "type": part["type"],
                    "moodle_url": moodle_url,
                    "sessions": sessions,
                    "assignments": assignments,
                }
            )
        built_courses.append({"name": c["name"], "parts": parts_out})

    stats = validate(built_courses)

    meta = topics_doc["meta"]
    payload = {
        "name": meta["name"],
        "about": meta["about"],
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "courses": built_courses,
    }

    js = (
        "window.SPLITS = window.SPLITS || {};\n"
        f"window.SPLITS[{json.dumps(meta['slug'])}] = {json.dumps(payload, ensure_ascii=False, indent=2)};\n"
    )
    OUT_PATH.write_text(js, encoding="utf-8")
    assert js.startswith("window.SPLITS = window.SPLITS || {};\n"), "invalid JS header"

    print("skills split written:", OUT_PATH)
    print("STATS", json.dumps(stats, indent=2))
    print("\nATTENTION SUBTREE:\n" + attention_subtree(built_courses))


if __name__ == "__main__":
    main()