"""Generate the v3 "Submission coach" variant data.

Run from backend with:
    uv run python ../scripts/variants/v3_submit.py

Inputs (private, gitignored):
    data/moodle/courses.json, details.json, files/**
    data/variants/v3_submit-kb-topics.txt     lectures + fine topics + prerequisites
    data/variants/v3_submit-kb-tasks.txt      assignments split into sub-tasks (+ virtual items)
    data/variants/v3_submit-kb-questions.txt  question bank
Outputs:
    data/variants/v3_submit.js   (window.VARIANT_DATA_V3_SUBMIT = {...})
    data/variants/v3_submit.json
The KB files are authored from the slide decks / notebooks and are derived course
material, so they stay out of git; this script contains no course content.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOODLE = ROOT / "data" / "moodle"
VAR = ROOT / "data" / "variants"
OUT_JS = VAR / "v3_submit.js"
OUT_JSON = VAR / "v3_submit.json"
KB_TOPICS = VAR / "v3_submit-kb-topics.txt"
KB_TASKS = VAR / "v3_submit-kb-tasks.txt"
KB_QUESTIONS = VAR / "v3_submit-kb-questions.txt"

# course key -> (moodle id, logical course id, logical title, kind)
COURSE_KEYS = {
    "pm_vl": (45658, "pm", "Probabilistic Models", "VL"),
    "pm_ue": (45948, "pm", "Probabilistic Models", "UE"),
    "ml_vl": (45503, "ml", "Machine Learning: Advanced Techniques", "VL"),
    "ml_ue": (45723, "ml", "Machine Learning: Advanced Techniques", "UE"),
    "ls_vl": (43895, "ls", "LSTM & Transformers", "VL"),
    "ls_ue": (43940, "ls", "LSTM & Transformers", "UE"),
    "dl": (45389, "dl", "Deep Learning: Basic Techniques", "VL"),
    "cv": (43716, "cv", "Computer Vision", "VL"),
    "av": (43753, "av", "AI and Visualization", "VL/UE"),
    "lw": (45919, "lw", "AI and Law I", "VL"),
}

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "januar": 1, "februar": 2, "märz": 3, "juni": 6, "juli": 7, "oktober": 10, "dezember": 12,
}
DUE_KEYS = ["Due", "Fällig", "Closed", "Closes", "Geschlossen", "Schließt", "Closing"]
OPEN_KEYS = ["Opened", "Opens", "Geöffnet"]
SUBMITTED_WORDS = ["submitted for grading", "zur bewertung abgegeben", "submitted"]
NOT_SUBMITTED_WORDS = ["no submissions have been made", "bisher wurden keine"]

problems: list[str] = []


def warn(msg: str) -> None:
    problems.append(msg)


def clean(v: str | None, limit: int = 0) -> str:
    v = re.sub(r"[ \t]+", " ", (v or "").replace("\r", ""))
    v = re.sub(r"\n{3,}", "\n\n", v).strip()
    if limit and len(v) > limit:
        v = v[: limit - 1] + "…"
    return v


def parse_date(text: str) -> str | None:
    """'Monday, 19 October 2026, 6:00 PM' / 'Montag, 26. Oktober 2026, 23:59' -> ISO (local, no tz)."""
    if not text:
        return None
    m = re.search(r"(\d{1,2})\.?\s+([A-Za-zäöüÄÖÜ]+)\s+(\d{4}),?\s*(\d{1,2}):(\d{2})\s*(AM|PM)?", text)
    if not m:
        return None
    day, mon, year, hh, mm, ap = m.groups()
    mon_n = MONTHS.get(mon.lower())
    if not mon_n:
        return None
    hh = int(hh)
    if ap == "PM" and hh < 12:
        hh += 12
    if ap == "AM" and hh == 12:
        hh = 0
    return f"{int(year):04d}-{mon_n:02d}-{int(day):02d}T{hh:02d}:{int(mm):02d}"


def pick_date(dates: dict, keys: list[str]) -> str | None:
    for k in keys:
        for dk, dv in (dates or {}).items():
            if dk.strip().lower().startswith(k.lower()):
                iso = parse_date(dv) or parse_date(dk)
                if iso:
                    return iso
    return None


# --------------------------------------------------------------------------- KB parsing
def split_fields(line: str) -> list[str]:
    return [p.strip() for p in line.split("|")]


def parse_topics_kb():
    lectures: dict[str, dict] = {}
    topics: dict[str, dict] = {}
    cur = None
    for ln, raw in enumerate(KB_TOPICS.read_text(encoding="utf8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("LEC "):
            f = split_fields(line[4:])
            f += [""] * (8 - len(f))
            lid, ck, kind, title, files, video, date, note = f[:8]
            if ck not in COURSE_KEYS and ck != "bg":
                warn(f"topics:{ln} unknown course key {ck}")
            cur = {
                "id": lid, "course": ck, "kind": kind, "title": title,
                "fileNames": [x.strip() for x in files.split(";") if x.strip()],
                "video": video, "date": date or None, "note": note, "topics": [],
            }
            lectures[lid] = cur
        elif line.startswith("T "):
            f = split_fields(line[2:])
            if len(f) < 2 or cur is None:
                warn(f"topics:{ln} bad T line")
                continue
            tid = f[0]
            pre = f[-1] if len(f) >= 3 else ""
            name = " | ".join(f[1:-1]) if len(f) >= 3 else f[1]
            if tid in topics:
                warn(f"topics:{ln} duplicate topic {tid}")
            topics[tid] = {
                "id": tid, "name": name, "lec": cur["id"],
                "pre": [p.strip() for p in pre.split(",") if p.strip()],
            }
            cur["topics"].append(tid)
        else:
            warn(f"topics:{ln} unparsed line: {line[:60]}")
    return lectures, topics


def parse_tasks_kb():
    items: list[dict] = []
    cur = None
    for ln, raw in enumerate(KB_TASKS.read_text(encoding="utf8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("ASG "):
            f = split_fields(line[4:])
            f += [""] * (3 - len(f))
            cur = {"virtual": False, "ck": f[0], "match": f[1], "note": f[2], "tasks": []}
            items.append(cur)
        elif line.startswith("VIRT "):
            f = split_fields(line[5:])
            f += [""] * (10 - len(f))
            key, ck, typ, title, due, when, status, session, desc, source = f[:10]
            cur = {
                "virtual": True, "key": key, "ck": ck, "type": typ, "title": title,
                "due": (due + "T23:59") if due else None, "when": when, "status": status or "unknown",
                "session": session, "desc": desc, "source": source, "tasks": [],
            }
            items.append(cur)
        elif line.startswith("TASK "):
            f = split_fields(line[5:])
            f += [""] * (4 - len(f))
            pts, title, text, topics = f[:4]
            if cur is None:
                warn(f"tasks:{ln} TASK without ASG")
                continue
            cur["tasks"].append({
                "pts": pts if pts and pts != "-" else "",
                "title": title, "text": text,
                "topics": [t.strip() for t in topics.split(",") if t.strip()],
            })
        else:
            warn(f"tasks:{ln} unparsed line: {line[:60]}")
    return items


def parse_questions_kb():
    qs: dict[str, list[dict]] = defaultdict(list)
    for ln, raw in enumerate(KB_QUESTIONS.read_text(encoding="utf8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if not line.startswith("Q "):
            warn(f"questions:{ln} unparsed line")
            continue
        parts = [p.strip() for p in line[2:].split(" @@ ")]
        topic, kind = parts[0], parts[1] if len(parts) > 1 else ""
        try:
            if kind == "mc":
                opts = [o.strip() for o in parts[3].split(";;")]
                opts = [o for o in opts if o]
                ans = int(parts[4])
                if ans >= len(opts):
                    raise ValueError("answer index out of range")
                qs[topic].append({"t": "mc", "q": parts[2], "o": opts, "a": ans, "e": parts[5] if len(parts) > 5 else ""})
            elif kind == "self":
                qs[topic].append({"t": "self", "q": parts[2], "m": parts[3] if len(parts) > 3 else ""})
            else:
                raise ValueError("kind")
        except (ValueError, IndexError) as e:
            warn(f"questions:{ln} bad question ({e}) topic={topic}")
    return dict(qs)


# --------------------------------------------------------------------------- Moodle
def load_moodle():
    courses = json.loads((MOODLE / "courses.json").read_text(encoding="utf8"))
    dpath = MOODLE / "details.json"
    details = json.loads(dpath.read_text(encoding="utf8")) if dpath.exists() else {"activities": {}, "scraped_at": ""}
    return courses, details


def read_text_file(rel: str | None, limit: int) -> str:
    if not rel:
        return ""
    p = ROOT / rel
    if not p.exists():
        return ""
    return clean(p.read_text(encoding="utf8", errors="replace"), limit)


def course_title(fullname: str) -> tuple[str, str]:
    parts = [p.strip() for p in fullname.split(",")]
    return parts[0], parts[1] if len(parts) > 1 else fullname


def main() -> int:
    for p in (KB_TOPICS, KB_TASKS, KB_QUESTIONS):
        if not p.exists():
            print(f"missing KB file: {p}", file=sys.stderr)
            return 1
    courses_raw, details_raw = load_moodle()
    mcourses = {c["id"]: c for c in courses_raw["courses"]}
    activities = details_raw.get("activities", {})
    scraped = (details_raw.get("scraped_at") or "")[:10] or "2026-12-18"

    lectures, topics = parse_topics_kb()
    task_items = parse_tasks_kb()
    questions = parse_questions_kb()

    # ---- validate topic graph
    for t in topics.values():
        for p in t["pre"]:
            if p not in topics:
                warn(f"topic {t['id']}: unknown prerequisite {p}")
        t["pre"] = [p for p in t["pre"] if p in topics]
    color: dict[str, int] = {}

    def dfs(n: str, stack: list[str]) -> None:
        color[n] = 1
        for p in topics[n]["pre"]:
            if color.get(p) == 1:
                warn("cycle: " + " -> ".join(stack + [n, p]))
            elif p not in color:
                dfs(p, stack + [n])
        color[n] = 2

    sys.setrecursionlimit(10000)
    for n in topics:
        if n not in color:
            dfs(n, [])
    for q in questions:
        if q not in topics:
            warn(f"question for unknown topic {q}")

    # ---- Moodle course nodes
    course_nodes = []
    for ck, (cid, lid, ltitle, kind) in COURSE_KEYS.items():
        mc = mcourses.get(cid)
        if not mc:
            warn(f"course {cid} not in courses.json")
            continue
        code, _ = course_title(mc["fullname"])
        course_nodes.append({
            "key": ck, "moodleId": cid, "logical": lid, "title": ltitle, "kind": kind,
            "code": code, "fullname": mc["fullname"], "url": mc.get("url", ""),
        })

    # ---- index activities by course (courses.json) incl. section names
    act_by_course: dict[int, list[dict]] = defaultdict(list)
    act_section: dict[str, str] = {}
    for c in courses_raw["courses"]:
        for s in c.get("sections", []):
            for a in s.get("activities", []):
                act_by_course[c["id"]].append({**a, "section": s["name"]})
                act_section[a.get("url", "")] = s["name"]

    def file_entry(cid: int, name: str) -> dict | None:
        rel = f"data/moodle/files/{cid}/{name}"
        if (ROOT / rel).exists():
            return {"name": name, "path": rel}
        return None

    # ---- resolve lecture files / videos
    for lec in lectures.values():
        files, videos = [], []
        ck = lec["course"]
        cid = COURSE_KEYS.get(ck, (None,))[0]
        if cid:
            for fn in lec.pop("fileNames"):
                fe = file_entry(cid, fn)
                if fe:
                    files.append(fe)
                else:
                    warn(f"lecture {lec['id']}: file not found {fn}")
            sub = lec["video"]
            if sub:
                for a in act_by_course[cid]:
                    if a["type"] in ("opencast", "zoom", "streamurl", "url", "page") and sub.lower() in a["name"].lower():
                        videos.append({"name": a["name"], "url": a["url"]})
                if not videos:
                    warn(f"lecture {lec['id']}: no video activity for '{sub}'")
        else:
            lec.pop("fileNames", None)
        lec["files"] = files
        lec["videos"] = videos[:3]
        lec["courseUrl"] = mcourses[cid]["url"] if cid in mcourses else ""

    # ---- assignments from details (graded/listed items)
    detail_items = []
    for url, d in activities.items():
        if d.get("type") in ("assign", "quiz", "checkmark"):
            detail_items.append({**d, "url": url})

    def find_detail(cid: int, name: str):
        exact = [d for d in detail_items if d["course_id"] == cid and d["name"] == name]
        if exact:
            return exact[0]
        pre = [d for d in detail_items if d["course_id"] == cid and d["name"].startswith(name) and "(ungraded)" not in d["name"]]
        return pre[0] if pre else None

    def status_of(d: dict) -> tuple[bool | None, str]:
        st = d.get("status") or {}
        txt = " ".join(str(v) for v in st.values()).lower()
        if any(w in txt for w in NOT_SUBMITTED_WORDS):
            return False, next(iter(st.values()), "")
        if st and any(w in txt for w in SUBMITTED_WORDS):
            return True, next(iter(st.values()), "")
        return None, next(iter(st.values()), "")

    assignments: list[dict] = []
    used_urls: set[str] = set()
    all_topic_ids = set(topics)

    def check_topics(label: str, ts: list[str]) -> list[str]:
        out = []
        for t in ts:
            if t in all_topic_ids:
                out.append(t)
            else:
                warn(f"{label}: unknown topic {t}")
        return out

    for it in task_items:
        ck = it["ck"]
        kind = COURSE_KEYS[ck][3] if ck in COURSE_KEYS else "VL"
        tasks = []
        for t in it["tasks"]:
            tasks.append({**t, "topics": check_topics(it.get("match") or it.get("key"), t["topics"])})
        tset: list[str] = []
        for t in tasks:
            for x in t["topics"]:
                if x not in tset:
                    tset.append(x)
        if it["virtual"]:
            assignments.append({
                "id": it["key"], "course": ck, "kind": "UE" if it["type"] in ("lab", "challenge", "presentation") else kind,
                "type": it["type"], "name": it["title"], "due": it["due"], "opened": None,
                "submitted": None, "statusText": it["when"], "url": mcourses[COURSE_KEYS[ck][0]]["url"],
                "section": it["session"], "desc": it["desc"], "files": [], "virtual": True,
                "source": it["source"], "tasks": tasks, "topics": tset, "note": "",
            })
            continue
        cid = COURSE_KEYS[ck][0]
        d = find_detail(cid, it["match"])
        if not d:
            warn(f"assignment not found in Moodle details: {ck} / {it['match']}")
            continue
        used_urls.add(d["url"])
        sub, stxt = status_of(d)
        files = []
        desc_txt = ""
        for f in d.get("files") or []:
            files.append({"name": f["name"], "path": f.get("path", "")})
            if not desc_txt and f.get("text_path"):
                desc_txt = read_text_file(f["text_path"], 1800)
        desc = clean(d.get("intro", ""), 1500)
        content = clean(d.get("content", ""), 800)
        if content and content not in desc:
            desc = (desc + "\n\n" + content).strip()
        assignments.append({
            "id": "a" + re.sub(r"\D", "", d["url"].split("id=")[-1]), "course": ck, "kind": kind,
            "type": d["type"], "name": d["name"], "due": pick_date(d.get("dates", {}), DUE_KEYS),
            "opened": pick_date(d.get("dates", {}), OPEN_KEYS), "submitted": sub, "statusText": stxt,
            "url": d["url"], "section": act_section.get(d["url"], ""), "desc": desc, "pdfText": desc_txt,
            "files": files, "virtual": False, "source": "", "tasks": tasks, "topics": tset,
            "note": it.get("note", ""),
        })

    # ---- checkmark sheets, paired with the matching assignment of the same course
    def pair_key(name: str) -> str:
        n = re.sub(r"(?i)bonus\s+", "", name)
        n = re.sub(r"(?i)checkmarks?\s*", "", n)
        n = re.sub(r"(?i)submission\s*", "", n)
        n = re.sub(r"(?i)tasks\s*", "", n)
        n = re.sub(r"(?i)\s+", " ", n).strip(" :")
        return n.lower()

    for d in detail_items:
        if d["type"] != "checkmark":
            continue
        ck = next((k for k, v in COURSE_KEYS.items() if v[0] == d["course_id"]), None)
        if not ck:
            continue
        pk = pair_key(d["name"])
        partner = next((a for a in assignments if a["course"] == ck and not a["virtual"] and a["type"] == "assign"
                        and pair_key(a["name"]) == pk), None)
        a_topics = list(partner["topics"]) if partner else []
        due = pick_date(d.get("dates", {}), DUE_KEYS)
        bonus = d["name"].lower().startswith(("bonus", )) or " bonus " in d["name"].lower()
        assignments.append({
            "id": "a" + re.sub(r"\D", "", d["url"].split("id=")[-1]), "course": ck, "kind": COURSE_KEYS[ck][3],
            "type": "checkmark", "name": d["name"], "due": due, "opened": pick_date(d.get("dates", {}), OPEN_KEYS),
            "submitted": None, "statusText": "Exercise checklist (tick the exercises you solved)",
            "url": d["url"], "section": act_section.get(d["url"], ""),
            "desc": clean(d.get("intro", ""), 800) or "Checklist for the exercise session: tick which exercises you can present. Same topics as the matching assignment.",
            "files": [], "virtual": False, "source": "", "bonus": bonus,
            "tasks": [{"pts": "", "title": "Exercises of the matching sheet" + (" (bonus)" if bonus else ""),
                       "text": "Be ready to present any ticked exercise at the blackboard.", "topics": a_topics}],
            "topics": a_topics, "note": f"topics inherited from: {partner['name']}" if partner else "no matching assignment",
            "pairedWith": partner["id"] if partner else None,
        })

    # remaining quiz/assign without KB entry (keep them listed; topics unknown)
    for d in detail_items:
        if d["url"] in used_urls or d["type"] == "checkmark":
            continue
        if "(ungraded)" in d["name"] or "Introduction Quiz" in d["name"]:
            continue
        ck = next((k for k, v in COURSE_KEYS.items() if v[0] == d["course_id"]), None)
        if not ck:
            continue
        warn(f"no KB entry for Moodle item {ck}/{d['name']}")

    # ---- session nodes for the exercise courses (UE), one per section holding assignments/quizzes
    ue_sessions: list[dict] = []
    for ck in ("pm_ue", "ml_ue", "ls_ue"):
        cid = COURSE_KEYS[ck][0]
        by_section: dict[str, list[dict]] = defaultdict(list)
        for a in assignments:
            if a["course"] == ck and a["section"]:
                by_section[a["section"]].append(a)
        c = mcourses[cid]
        for i, s in enumerate(c.get("sections", [])):
            group = by_section.get(s["name"])
            if not group:
                continue
            tset: list[str] = []
            for a in group:
                for t in a["topics"]:
                    if t not in tset:
                        tset.append(t)
            files = []
            for a in group:
                files.extend(a["files"])
            ue_sessions.append({
                "id": f"ue.{ck}.{i}", "course": ck, "kind": "UE", "title": s["name"], "files": files,
                "videos": [], "date": None, "note": "exercise session: " + ", ".join(a["name"] for a in group[:4]),
                "topics": [], "needs": tset, "courseUrl": c["url"],
            })
            for a in group:
                a["session"] = f"ue.{ck}.{i}"
    # also UE-ish lab session for AI&Vis / virtual items
    for a in assignments:
        a.setdefault("session", "")

    # ---- questions: fallback self-checks for topics without bank
    lec_of = lectures
    for t in topics.values():
        if t["id"] in questions:
            continue
        lec = lec_of[t["lec"]]
        src = lec["files"][0]["name"] if lec["files"] else lec["title"]
        questions[t["id"]] = [{
            "t": "self",
            "q": f"Explain in your own words: {t['name']}. Could you use it to solve an exercise without looking at the slides?",
            "m": f"Check against “{lec['title']}” ({src}). Fallback self-check: no authored question for this topic yet.",
            "fallback": True,
        }]

    # ---- assignments sorted by due (client re-sorts); drop empty descs
    for a in assignments:
        a["topics"] = [t for t in a["topics"] if t in topics]

    prereq_edges = sum(len(t["pre"]) for t in topics.values())
    covered = [a for a in assignments if a["topics"]]
    all_lecs = list(lectures.values()) + ue_sessions
    data = {
        "generated": "v3_submit.py",
        "today": scraped,
        "courses": course_nodes,
        "lectures": all_lecs,
        "topics": list(topics.values()),
        "assignments": assignments,
        "questions": questions,
        "stats": {
            "courses": len(course_nodes),
            "logicalCourses": len({c["logical"] for c in course_nodes}),
            "lectures": len(lectures) - (1 if "bg.math" in lectures else 0),
            "ueSessions": len(ue_sessions),
            "topics": len(topics),
            "assignments": len(assignments),
            "assignmentsWithTopics": len(covered),
            "prereqEdges": prereq_edges,
            "authoredQuestions": sum(1 for v in questions.values() for q in v if not q.get("fallback")),
            "topicsWithAuthoredQuestions": sum(1 for v in questions.values() if not v[0].get("fallback")),
        },
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    OUT_JSON.write_text(payload, encoding="utf8")
    OUT_JS.write_text("window.VARIANT_DATA_V3_SUBMIT = " + payload + ";\n", encoding="utf8")
    print(json.dumps(data["stats"], indent=1))
    per_course = defaultdict(int)
    for lec in lectures.values():
        per_course[lec["course"]] += 1
    print("lectures per course:", dict(per_course))
    att = [t for t in topics if t.startswith("ls_") and any(k in t for k in ("qkv", "dot_sim", "scale", "softmax_rows", "weighted", "mask", "multihead", "pos_enc"))]
    print("attention topics:", att)
    print(f"wrote {OUT_JS} ({OUT_JS.stat().st_size // 1024} KB)")
    if problems:
        print(f"\n{len(problems)} problems:")
        for p in problems:
            print(" -", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
