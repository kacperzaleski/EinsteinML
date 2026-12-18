"""Build data/splits/slides.js  -- split "A · slide outline".

Strategy: mirror the lecturers' own structure (slide titles / section headings per deck), then refine every leaf
into single testable ideas. The hand-authored topic content (private, derived from the slides) lives in
data/splits/slides-topics-*.txt (indent outline DSL, see parse()). This script contains no slide text; it
  * parses the outline files,
  * attaches Moodle assignments/quizzes/checkmarks (names, due dates, status) from data/moodle/*.json,
  * validates (unique ids, refs, no cycles) and writes the JS file.

Run from backend/:  uv run python ../scripts/splits/slides.py

DSL (one file per course, UTF-8):
  @course <slug> | <Course name>
  @part VL|UE | <moodle course id>
  @session <key> | <name> | <deck file or -> | <pages or ->
  @map <moodle section name> | <ue session key> | <lecture session key or ->      (UE part: links Moodle sections to sessions)
  @task <ue session key> | <task name> | <comma separated aliases/ids required>
  @asum <ue session key> | <summary of the graded assignment>
  - Topic name :: one sentence summary @p pages @o ontology-id @r prereq,prereq @id alias
    (children are indented by 2 spaces per level; all `@` fields optional)
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SPLITS = ROOT / "data" / "splits"
SLUG = "slides"

TAIL = re.compile(r"\s@(p|o|r|id)\s+([^@]+?)(?=\s@(?:p|o|r|id)\s|$)")


def slugify(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:42].strip("-") or "x"


def parse_topic_line(text: str):
    text = text.strip()
    fields = {}
    # strip tail fields first (they follow the summary)
    for m in TAIL.finditer(" " + text):
        fields[m.group(1)] = m.group(2).strip()
    cut = TAIL.search(" " + text)
    body = (" " + text)[: cut.start()] if cut else text
    body = body.strip()
    if " :: " in body:
        name, summary = body.split(" :: ", 1)
    else:
        name, summary = body, ""
    return name.strip(), summary.strip(), fields


def parse_files():
    courses = []
    cur_course = cur_part = cur_session = None
    stack = []  # (depth, topic)
    for f in sorted(SPLITS.glob("slides-topics*.txt")):
        for ln, raw in enumerate(f.read_text(encoding="utf-8-sig").splitlines(), 1):
            if not raw.strip() or raw.lstrip().startswith("#"):
                continue
            where = f"{f.name}:{ln}"
            if raw.startswith("@"):
                cmd, _, rest = raw[1:].partition(" ")
                args = [a.strip() for a in rest.split("|")]
                if cmd == "course":
                    cur_course = {"slug": args[0], "name": args[1], "parts": []}
                    courses.append(cur_course)
                    cur_part = cur_session = None
                elif cmd == "part":
                    cur_part = {"type": args[0], "moodle_id": int(args[1]), "sessions": [], "maps": [], "tasks": [], "asum": {}}
                    cur_course["parts"].append(cur_part)
                    cur_session = None
                elif cmd == "session":
                    cur_session = {"key": args[0], "name": args[1], "deck": None if args[2] == "-" else args[2],
                                   "pages": None if args[3] == "-" else args[3], "topics": []}
                    cur_part["sessions"].append(cur_session)
                    stack = []
                elif cmd == "map":
                    cur_part["maps"].append({"section": args[0], "ue": args[1], "vl": None if len(args) < 3 or args[2] == "-" else args[2]})
                elif cmd == "task":
                    reqs = [r.strip() for r in args[2].split(",") if r.strip()] if len(args) > 2 else []
                    cur_part["tasks"].append({"ue": args[0], "name": args[1], "req": reqs})
                elif cmd == "asum":
                    cur_part["asum"][args[0]] = args[1]
                else:
                    raise SystemExit(f"{where}: unknown directive {cmd}")
                continue
            m = re.match(r"^( *)- (.*)$", raw)
            if not m:
                raise SystemExit(f"{where}: cannot parse line: {raw!r}")
            indent = len(m.group(1))
            if indent % 2:
                raise SystemExit(f"{where}: odd indent")
            depth = indent // 2
            name, summary, fields = parse_topic_line(m.group(2))
            t = {"name": name, "summary": summary, "pages": fields.get("p"), "ontology": fields.get("o"),
                 "pre": [x.strip() for x in fields.get("r", "").split(",") if x.strip()],
                 "alias": fields.get("id"), "children": [], "_where": where}
            while stack and stack[-1][0] >= depth:
                stack.pop()
            if depth == 0:
                cur_session["topics"].append(t)
            else:
                if not stack or stack[-1][0] != depth - 1:
                    raise SystemExit(f"{where}: bad nesting")
                stack[-1][1]["children"].append(t)
            stack.append((depth, t))
    return courses


def assign_ids(courses):
    alias = {}
    ids = {}
    all_topics = []

    def walk(topics, prefix, cslug):
        seen = {}
        for t in topics:
            s = slugify(t["name"])
            seen[s] = seen.get(s, 0) + 1
            if seen[s] > 1:
                s = f"{s}-{seen[s]}"
            t["id"] = f"{prefix}/{s}"
            if t["id"] in ids:
                raise SystemExit(f"duplicate id {t['id']} ({t['_where']})")
            ids[t["id"]] = t
            all_topics.append(t)
            if t["alias"]:
                if t["alias"] in alias:
                    raise SystemExit(f"duplicate alias {t['alias']} ({t['_where']})")
                alias[t["alias"]] = t["id"]
            walk(t["children"], t["id"], cslug)

    for c in courses:
        for p in c["parts"]:
            for s in p["sessions"]:
                s["gid"] = f"{c['slug']}/{p['type'].lower()}-{s['key']}"
                walk(s["topics"], s["gid"], c["slug"])
    return ids, alias, all_topics


def resolve(ref, ids, alias, where):
    if ref in alias:
        return alias[ref]
    if ref in ids:
        return ref
    raise SystemExit(f"{where}: unknown reference {ref!r}")


def clean(t, ids, alias):
    out = {
        "id": t["id"],
        "name": t["name"],
        "summary": t["summary"],
        "pages": t["pages"],
        "ontology": t["ontology"],
        "prereqs": sorted({resolve(r, ids, alias, t["_where"]) for r in t["pre"]}),
        "children": [clean(c, ids, alias) for c in t["children"]],
    }
    return out


DUE_KEYS = ["Due", "Fällig", "Closes", "Closed", "Geschlossen"]


SEEN_ACT = set()


def moodle_assignments(part, course, ids, alias, moodle, details, session_by_key):
    cj = next((c for c in moodle["courses"] if c["id"] == part["moodle_id"]), None)
    if cj is None:
        raise SystemExit(f"moodle course {part['moodle_id']} not found")
    maps = {m["section"]: m for m in part["maps"]}
    out = []
    n = 0
    for sec in cj["sections"]:
        for a in sec["activities"]:
            if a["type"] not in ("assign", "quiz", "checkmark"):
                continue
            if (course["slug"], a["url"]) in SEEN_ACT:
                continue
            SEEN_ACT.add((course["slug"], a["url"]))
            n += 1
            d = details.get(a["url"], {})
            dates = d.get("dates", {})
            due = ""
            for k in DUE_KEYS:
                for dk, dv in dates.items():
                    if dk.startswith(k) and dv:
                        due = dv
                        break
                if due:
                    break
            st = d.get("status", {})
            status = st.get("Abgabestatus") or st.get("Bewertungsstatus") or ("not started" if a["type"] != "checkmark" else "tick off when solved")
            mp = maps.get(sec["name"])
            tasks, requires = [], []
            summary = ""
            kind = a["type"]
            if mp:
                ue_s = session_by_key.get(("UE", mp["ue"])) if ("UE", mp["ue"]) in session_by_key else session_by_key.get((part["type"], mp["ue"]))
                vl_keys = mp["vl"].split(",") if mp["vl"] else []
                vl_all = [session_by_key[("VL", k.strip())] for k in vl_keys if ("VL", k.strip()) in session_by_key]
                vl_s = vl_all[0] if vl_all else None
                top_ue = [t["id"] for t in ue_s["topics"]] if ue_s else []
                top_vl = [t["id"] for s_ in vl_all for t in s_["topics"]]
                if kind == "quiz":
                    requires = top_vl or top_ue
                    summary = f"Moodle quiz on: {'; '.join(s_['name'] for s_ in vl_all) if vl_all else (ue_s['name'] if ue_s else sec['name'])}."
                elif kind == "assign":
                    tk = [t for t in part["tasks"] if t["ue"] == mp["ue"]]
                    tasks = [{"name": t["name"], "requires": sorted({resolve(r, ids, alias, f'task {t["name"]}') for r in t["req"]})} for t in tk]
                    requires = sorted({r for t in tasks for r in t["requires"]}) or top_ue
                    summary = part["asum"].get(mp["ue"]) or f"Graded task sheet for '{sec['name']}'."
                else:
                    requires = top_ue
                    summary = f"Checkmarks (self-declared solved tasks, checked in the interview) for '{sec['name']}'."
            else:
                summary = f"{kind} in section '{sec['name']}'."
            out.append({
                "id": f"{course['slug']}/{part['type'].lower()}/asg-{n:02d}-{kind}",
                "name": a["name"], "kind": kind, "due": due, "status": status, "url": a["url"],
                "summary": summary, "tasks": tasks, "requires": requires,
            })
    return out


def check_cycles(ids_clean):
    graph = {i: t["prereqs"] for i, t in ids_clean.items()}
    state = {}

    def dfs(n, path):
        state[n] = 1
        for m in graph[n]:
            if state.get(m) == 1:
                raise SystemExit("prereq cycle: " + " -> ".join(path + [n, m]))
            if m not in state:
                dfs(m, path + [n])
        state[n] = 2

    sys.setrecursionlimit(10000)
    for n in graph:
        if n not in state:
            dfs(n, [])


def main():
    moodle = json.loads((ROOT / "data/moodle/courses.json").read_text(encoding="utf-8"))
    details = json.loads((ROOT / "data/moodle/details.json").read_text(encoding="utf-8"))["activities"]
    course_url = {c["id"]: c["url"] for c in moodle["courses"]}
    courses = parse_files()
    ids, alias, all_topics = assign_ids(courses)

    out_courses = []
    flat = {}
    n_sessions = n_asg = 0
    for c in courses:
        parts_out = []
        for p in c["parts"]:
            sbk = {(q["type"], s["key"]): s for q in c["parts"] for s in q["sessions"]}
            sessions = []
            for s in p["sessions"]:
                n_sessions += 1
                ct = [clean(t, ids, alias) for t in s["topics"]]
                s["topics_clean"] = ct
                sessions.append({"id": s["gid"], "name": s["name"],
                                 "source": ({"deck": s["deck"], "pages": s["pages"] or ""} if s["deck"] else None),
                                 "topics": ct})
            # for requires lookup we need topics with ids at top-level
            parts_out.append((p, sessions))
        # resolve assignments after all sessions of the course are cleaned
        sbk_all = {}
        for p in c["parts"]:
            for s in p["sessions"]:
                sbk_all[(p["type"], s["key"])] = {"name": s["name"], "topics": [{"id": t["id"]} for t in s["topics"]]}
        co = {"name": c["name"], "parts": []}
        for p, sessions in parts_out:
            asg = moodle_assignments(p, c, ids, alias, moodle, details, sbk_all)
            n_asg += len(asg)
            co["parts"].append({"type": p["type"], "moodle_url": course_url[p["moodle_id"]], "sessions": sessions, "assignments": asg})
        out_courses.append(co)

    # flatten for validation
    def walk(ts, depth, sess_id):
        for t in ts:
            flat[t["id"]] = (t, depth)
            walk(t["children"], depth + 1, sess_id)

    for co in out_courses:
        for p in co["parts"]:
            for s in p["sessions"]:
                walk(s["topics"], 1, s["id"])
    all_ids = set(flat)
    edges = 0
    for i, (t, d) in flat.items():
        for r in t["prereqs"]:
            assert r in all_ids, f"{i}: prereq {r} missing"
            assert r != i, f"{i}: self prereq"
            edges += 1
    for co in out_courses:
        for p in co["parts"]:
            sess_ids = [s["id"] for s in p["sessions"]]
            assert len(sess_ids) == len(set(sess_ids))
            for a in p["assignments"]:
                for r in a["requires"]:
                    assert r in all_ids, f"{a['id']} requires {r}"
                for tk in a["tasks"]:
                    for r in tk["requires"]:
                        assert r in all_ids, f"{a['id']} task requires {r}"
    check_cycles({i: t for i, (t, d) in flat.items()})
    leaves = sum(1 for i, (t, d) in flat.items() if not t["children"])
    maxd = max(d for t, d in flat.values())

    payload = {
        "name": "A · slide outline",
        "about": "Mirrors the lecturers' own structure: each deck's slide titles/sections become the topic tree (repeated titles = one topic), refined into single testable leaf ideas from the slide bodies, with exact page ranges; exercise sessions list the skills each task sheet practises.",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "courses": out_courses,
    }
    js = ("window.SPLITS = window.SPLITS || {};\n"
          f'window.SPLITS["{SLUG}"] = ' + json.dumps(payload, ensure_ascii=False, indent=1) + ";\n")
    (SPLITS / f"{SLUG}.js").write_text(js, encoding="utf-8", newline="\n")

    # re-read validation of header
    txt = (SPLITS / f"{SLUG}.js").read_text(encoding="utf-8")
    assert txt.startswith('window.SPLITS = window.SPLITS || {};\nwindow.SPLITS["slides"] = {')
    assert txt.rstrip().endswith("};")
    parsed = json.loads(txt.split(' = ', 2)[2].rstrip().rstrip(";"))
    assert parsed["name"]

    print(f"courses={len(out_courses)} sessions={n_sessions} topics={len(flat)} leaves={leaves} max_depth={maxd} assignments={n_asg} prereq_edges={edges}")
    for co in out_courses:
        cnt = 0
        for p in co["parts"]:
            def c(ts):
                return sum(1 + c(t["children"]) for t in ts)
            cnt += sum(c(s["topics"]) for s in p["sessions"])
        print(f"  {co['name']}: parts={[p['type'] for p in co['parts']]} topics={cnt}")

    def show(ts, ind=0):
        for t in ts:
            print("  " * ind + "- " + t["name"] + (f"  [p.{t['pages']}]" if t["pages"] else ""))
            show(t["children"], ind + 1)

    for co in out_courses:
        for p in co["parts"]:
            for s in p["sessions"]:
                for t in s["topics"]:
                    if s["id"].startswith("lstm/vl-c5"):
                        print("\nATTENTION SUBTREE (" + s["name"] + ")")
                        show([t])


if __name__ == "__main__":
    main()
