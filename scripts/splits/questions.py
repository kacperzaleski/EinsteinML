"""Build the interview-ready course split.

Topic prose lives in data/splits/questions_curriculum.py. This script
resolves ids, prerequisite edges, slide page estimates, and Moodle
assignment metadata, writes data/splits/questions-topics.json, then
emits data/splits/questions.js. It does not embed slide text.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOODLE = ROOT / "data" / "moodle"
OUT_JS = ROOT / "data" / "splits" / "questions.js"
OUT_JSON = ROOT / "data" / "splits" / "questions-topics.json"
SLUG = "questions"
NAME = "D · interview-ready"
ABOUT = (
    "Built for the interviewing agent: every leaf is one Bloom-level competency "
    "with a diagnostic probe and a short model answer, ordered from basic to advanced, "
    "with prerequisite edges the interviewer can walk back."
)

LEVELS = {"remember", "understand", "apply", "analyze"}


def load_curriculum():
    splits = ROOT / "data" / "splits"
    if str(splits) not in sys.path:
        sys.path.insert(0, str(splits))
    path = splits / "questions_curriculum.py"
    spec = importlib.util.spec_from_file_location("questions_curriculum", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.courses()


def slugify(name: str) -> str:
    s = name.lower().replace("'", "").replace("’", "")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return (s or "topic")[:56]


def as_list(value):
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return value
    return [value]


def assign_ids(node, course, path, used, keys):
    base = slugify(node["name"])
    segs = path + [base]
    node_id = course + "/" + "/".join(segs)
    n = 2
    while node_id in used:
        segs = path + [f"{base}-{n}"]
        node_id = course + "/" + "/".join(segs)
        n += 1
    used.add(node_id)
    node["id"] = node_id
    if node.get("key"):
        if node["key"] in keys:
            raise SystemExit(f"duplicate key {node['key']}")
        keys[node["key"]] = node_id
    for child in node["children"]:
        assign_ids(child, course, segs, used, keys)


def tail_id(node):
    """Last leaf under node, so a walk-back stays on testable competencies."""
    if not node["children"]:
        return node["id"]
    return tail_id(node["children"][-1])


def link(node, inherited, keys):
    missing = [k for k in as_list(node.get("pre")) if k not in keys]
    if missing:
        raise SystemExit(f"unknown prereq key(s) {missing} on {node.get('name')}")
    explicit = [keys[k] for k in as_list(node.get("pre"))]
    node["prereqs"] = explicit if explicit else list(inherited)
    prev = None
    chain = bool(node.get("chain", True))
    for child in node["children"]:
        if chain:
            inherited_child = [prev] if prev else list(node["prereqs"])
        else:
            inherited_child = list(node["prereqs"])
        link(child, inherited_child, keys)
        prev = tail_id(child)


def clean(node):
    children = [clean(c) for c in node["children"]]
    out = {
        "id": node["id"],
        "name": node["name"],
        "summary": node["summary"],
        "pages": node.get("pages"),
        "ontology": node.get("ontology"),
        "prereqs": node["prereqs"],
        "children": children,
    }
    if not children:
        out["level"] = node["level"]
        out["probe"] = {
            "question": node["probe"]["question"],
            "answer": node["probe"]["answer"],
        }
    return out


def load_texts():
    texts = {}
    root = MOODLE / "files"
    for p in root.rglob("*.txt"):
        if p.name.endswith(".vtt") or "Recording" in p.name:
            continue
        texts.setdefault(p.name.replace(".pdf.txt", ".pdf").replace(".txt", ""), [])
        # key by the original filename the curriculum cites
    by_name = {}
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if p.suffix == ".txt" and p.name.endswith(".pdf.txt"):
            by_name[p.name[: -len(".txt")]] = p.read_text(encoding="utf-8", errors="replace")
        elif p.suffix == ".txt":
            by_name[p.name] = p.read_text(encoding="utf-8", errors="replace")
    return by_name


def page_count(text: str) -> int:
    if "\f" in text:
        return max(1, text.count("\f"))
    # "12/40" style markers
    marks = [int(b) for a, b in re.findall(r"\b(\d{1,3})\s*/\s*(\d{1,3})\b", text) if a == b or True]
    totals = [int(b) for _, b in re.findall(r"\b(\d{1,3})\s*/\s*(\d{1,3})\b", text)]
    if totals:
        guess = max(totals)
        if 2 <= guess <= 400 and totals.count(guess) >= 2:
            return guess
    return max(8, min(180, len(text) // 900))


def find_page(text: str, anchor: str | None, npages: int):
    if not text or not anchor:
        return None
    norm = re.sub(r"\s+", " ", text).lower()
    needle = re.sub(r"\s+", " ", anchor).lower()
    pos = norm.find(needle)
    if pos < 0:
        return None
    frac = pos / max(len(norm), 1)
    start = max(1, int(frac * npages) + 1)
    end = min(npages, start + 1)
    return f"{start}-{end}" if start != end else str(start)


def stamp_pages(node, text, npages):
    pages = []
    own = find_page(text, node.get("anchor"), npages) if text else None
    if own:
        node["pages"] = own
        pages.append(own)
    for child in node["children"]:
        pages.extend(stamp_pages(child, text, npages))
    if node.get("pages") is None and pages:
        node["pages"] = span(pages)
    return pages


def span(ranges):
    nums = []
    for r in ranges:
        if not r:
            continue
        parts = str(r).split("-")
        nums.append(int(parts[0]))
        nums.append(int(parts[-1]))
    if not nums:
        return None
    lo, hi = min(nums), max(nums)
    return f"{lo}-{hi}" if lo != hi else str(lo)


def walk_topics(topics):
    for t in topics:
        yield t
        yield from walk_topics(t["children"])


def load_details():
    raw = json.loads((MOODLE / "details.json").read_text(encoding="utf-8"))
    return raw["activities"]


def status_text(status) -> str:
    if not status:
        return ""
    if isinstance(status, str):
        return status
    if not isinstance(status, dict):
        return str(status)
    for key in ("Submission status", "Grading status", "Status"):
        if status.get(key):
            return str(status[key])
    bits = []
    for k, v in status.items():
        if not v or "comment" in k.lower() or "picture" in str(v).lower():
            continue
        bits.append(f"{k}: {v}")
    return "; ".join(bits)[:240]


def due_text(dates) -> str:
    if not isinstance(dates, dict):
        return ""
    for key in ("Due", "Closed", "Opened"):
        if dates.get(key):
            return str(dates[key])
    return ""


def bind_assignment(spec, activities):
    course_id = spec["course_id"]
    want = spec["name"]
    kind = spec["kind"]
    found = None
    for url, act in activities.items():
        if act.get("course_id") != course_id:
            continue
        if (act.get("type") or "") != kind:
            continue
        if act.get("name") == want:
            found = (url, act)
            break
    if not found:
        raise SystemExit(f"assignment not in details: {course_id} {kind} {want}")
    url, act = found
    return {
        "name": want,
        "kind": kind,
        "due": due_text(act.get("dates")),
        "status": status_text(act.get("status")),
        "url": url,
        "summary": spec["summary"],
        "_keys_tasks": spec["tasks"],
        "_keys_requires": spec["requires_keys"],
    }


def resolve_requires(assignments, keys):
    for a in assignments:
        a["requires"] = [keys[k] for k in a.pop("_keys_requires")]
        tasks = []
        for task in a.pop("_keys_tasks"):
            tasks.append({"name": task["name"], "requires": [keys[k] for k in task["requires"]]})
        a["tasks"] = tasks
        for k in a["requires"]:
            if "/" not in k:
                raise SystemExit(f"bad require {k}")


def course_urls():
    data = json.loads((MOODLE / "courses.json").read_text(encoding="utf-8"))
    return {c["id"]: c["url"] for c in data["courses"]}


def build():
    urls = course_urls()
    texts = load_texts()
    activities = load_details()
    used, keys = set(), {}
    raw_courses = load_curriculum()
    compiled = []
    for course in raw_courses:
        parts_out = []
        for part in course["parts"]:
            for sess in part["sessions"]:
                for topic in sess["topics"]:
                    assign_ids(topic, course["slug"], [], used, keys)
            parts_out.append(part)
        compiled.append({**course, "parts": parts_out})
    for course in compiled:
        for part in course["parts"]:
            for sess in part["sessions"]:
                for topic in sess["topics"]:
                    link(topic, [], keys)
    # pages
    for course in compiled:
        for part in course["parts"]:
            sessions_out = []
            for sess in part["sessions"]:
                deck = sess.get("deck")
                text = texts.get(deck, "") if deck else ""
                npages = page_count(text) if text else 0
                found = []
                for topic in sess["topics"]:
                    found.extend(stamp_pages(topic, text, npages))
                source = None
                if deck:
                    source = {"deck": deck, "pages": span(found)}
                sessions_out.append({
                    "id": sess["id"],
                    "name": sess["name"],
                    "source": source,
                    "topics": [clean(t) for t in sess["topics"]],
                })
            part["sessions_out"] = sessions_out
    # assignments after keys exist
    result_courses = []
    for course in compiled:
        parts = []
        for part in course["parts"]:
            assignments = []
            for spec in part["assignments"]:
                item = bind_assignment(spec, activities)
                assignments.append(item)
            resolve_requires(assignments, keys)
            for a in assignments:
                a.pop("_keys_requires", None)
                a.pop("_keys_tasks", None)
                a["id"] = f"{slugify(course['name'])}/{part['type'].lower()}/assignment/{slugify(a['name'])}"
            parts.append({
                "type": part["type"],
                "moodle_url": urls[part["course_id"]],
                "sessions": part["sessions_out"],
                "assignments": assignments,
            })
        result_courses.append({"name": course["name"], "parts": parts})
    return {
        "name": NAME,
        "about": ABOUT,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "courses": result_courses,
    }


def emit(split):
    payload = json.dumps(split, ensure_ascii=False, indent=2)
    js = (
        "window.SPLITS = window.SPLITS || {};\n"
        f"window.SPLITS[{json.dumps(SLUG)}] = {payload};\n"
    )
    OUT_JS.write_text(js, encoding="utf-8")
    OUT_JSON.write_text(payload + "\n", encoding="utf-8")


def validate(split):
    text = OUT_JS.read_text(encoding="utf-8")
    if not text.startswith("window.SPLITS = window.SPLITS || {};\n"):
        raise SystemExit("bad header")
    if f'window.SPLITS["{SLUG}"] = ' not in text.splitlines()[1]:
        raise SystemExit("bad split assignment")
    ids = []
    edges = []
    leaves = 0
    topics = 0
    max_depth = 0
    sessions = 0
    assignments = 0
    attention = None

    def walk(node, depth, bag):
        nonlocal leaves, topics, max_depth, attention
        topics += 1
        max_depth = max(max_depth, depth)
        if node["id"] in bag:
            raise SystemExit("duplicate id " + node["id"])
        bag.add(node["id"])
        ids.append(node["id"])
        kids = node["children"]
        if kids:
            if "level" in node or "probe" in node:
                raise SystemExit("internal has leaf fields " + node["id"])
        else:
            leaves += 1
            if node.get("level") not in LEVELS:
                raise SystemExit("bad level " + node["id"])
            probe = node.get("probe") or {}
            if not probe.get("question") or not probe.get("answer"):
                raise SystemExit("missing probe " + node["id"])
        if node["id"].endswith("/attention") or node["name"] == "Attention" and node["id"].startswith("lstm/"):
            attention = node
        for p in node["prereqs"]:
            edges.append((node["id"], p))
        for c in kids:
            walk(c, depth + 1, bag)

    bag = set()
    part_types = {}
    for course in split["courses"]:
        types = [p["type"] for p in course["parts"]]
        part_types[course["name"]] = types
        for part in course["parts"]:
            if part["type"] not in ("VL", "UE"):
                raise SystemExit("bad part")
            sessions += len(part["sessions"])
            assignments += len(part["assignments"])
            for sess in part["sessions"]:
                if not sess["id"]:
                    raise SystemExit("session missing id")
                for t in sess["topics"]:
                    walk(t, 1, bag)
            for a in part["assignments"]:
                if a["kind"] not in ("assign", "quiz", "checkmark"):
                    raise SystemExit("bad kind " + a["name"])
                for rid in a["requires"]:
                    edges.append((a["name"], rid))
                for task in a["tasks"]:
                    for rid in task["requires"]:
                        edges.append((task["name"], rid))

    idset = set(ids)
    for src, dst in edges:
        if dst not in idset:
            raise SystemExit(f"dangling ref {src} -> {dst}")
    # cycle check on topic prereqs only
    graph = defaultdict(list)
    for course in split["courses"]:
        for part in course["parts"]:
            for sess in part["sessions"]:
                def edges_of(node):
                    for p in node["prereqs"]:
                        graph[node["id"]].append(p)
                    for c in node["children"]:
                        edges_of(c)
                for t in sess["topics"]:
                    edges_of(t)
    color = {}

    def dfs(n):
        color[n] = 1
        for m in graph.get(n, []):
            if color.get(m, 0) == 1:
                raise SystemExit(f"cycle at {n} -> {m}")
            if color.get(m, 0) == 0:
                dfs(m)
        color[n] = 2

    for n in list(graph):
        if color.get(n, 0) == 0:
            dfs(n)

    expect_both = {
        "Probabilistic Models",
        "Machine Learning: Advanced Techniques",
        "LSTM & Transformers",
        "AI and Visualization",
    }
    for name, types in part_types.items():
        if name in expect_both and types != ["VL", "UE"]:
            raise SystemExit(f"{name} parts {types}")

    if attention is None:
        raise SystemExit("attention subtree missing")
    print("ATTENTION")
    print_tree(attention, 0)
    print("---")
    stats = {
        "courses": len(split["courses"]),
        "sessions": sessions,
        "topics": topics,
        "leaves": leaves,
        "max_depth": max_depth,
        "assignments": assignments,
        "prereq_edges": sum(len(graph[n]) for n in graph),
    }
    print(json.dumps(stats))
    if not (400 <= topics <= 1200):
        print("WARNING topic count outside 400-1200", topics)
    if max_depth < 3:
        raise SystemExit("max depth too shallow")
    return stats


def print_tree(node, depth):
    extra = ""
    if not node["children"]:
        extra = f"  [{node['level']}] {node['probe']['question']}"
    print("  " * depth + node["name"] + extra)
    for c in node["children"]:
        print_tree(c, depth + 1)


def main():
    split = build()
    emit(split)
    # read back the json the emitter wrote, as the published topic source
    split = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    stats = validate(split)
    print("wrote", OUT_JS)


if __name__ == "__main__":
    main()
