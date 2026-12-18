"""Generator for variant v1 'Lecture tree'.

Run from backend/:  uv run python ../scripts/variants/v1_tree.py

Reads (private, gitignored):
  data/moodle/courses.json, data/moodle/details.json, data/moodle/files/**
  data/variants/v1_tree-topics.txt   (hand-authored topic decomposition, see header there)
Writes:
  data/variants/v1_tree.json and data/variants/v1_tree.js  (window.VARIANT_DATA_V1_TREE)
"""
from __future__ import annotations

import glob
import json
import re
import sys
import urllib.parse
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOODLE = ROOT / "data" / "moodle"
OUT = ROOT / "data" / "variants"
TOPICS = OUT / "v1_tree-topics.txt"
TODAY = datetime(2026, 12, 18, 16, 0)

MONTHS = {m: i + 1 for i, m in enumerate(
    "january february march april may june july august september october november december".split())}
MONTHS.update({"januar": 1, "februar": 2, "märz": 3, "maerz": 3, "mai": 5, "juni": 6, "juli": 7,
               "oktober": 10, "dezember": 12})


# --------------------------------------------------------------------------- helpers
def read_text(p: Path) -> str:
    return p.read_text(encoding="utf8", errors="replace")


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def slug(s: str, n: int = 26) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:n].strip("-") or "x"


def parse_dt(text: str) -> str | None:
    """'Monday, 19 October 2026, 6:00 PM' / 'Montag, 26. Oktober 2026, 23:59' -> ISO string."""
    m = re.search(r"(\d{1,2})\.? ([A-Za-zäöüÄÖÜ]+),? (\d{4}),? (\d{1,2}):(\d{2})(?:\s*([AP]M))?", text or "")
    if not m:
        return None
    d, mon, y, hh, mm, ap = m.groups()
    mo = MONTHS.get(mon.lower())
    if not mo:
        return None
    h = int(hh)
    if ap == "PM" and h < 12:
        h += 12
    if ap == "AM" and h == 12:
        h = 0
    return f"{int(y):04d}-{mo:02d}-{int(d):02d}T{h:02d}:{int(mm):02d}"


def file_href(course_id, name) -> str:
    return "../../data/moodle/files/%s/%s" % (course_id, urllib.parse.quote(name))


# --------------------------------------------------------------------------- moodle data
courses = {c["id"]: c for c in json.loads(read_text(MOODLE / "courses.json"))["courses"]}
details_raw = json.loads(read_text(MOODLE / "details.json"))["activities"] if (MOODLE / "details.json").exists() else {}
details_by_url = details_raw
file_pages: dict[tuple[int, str], int] = {}
file_activity_url: dict[tuple[int, str], str] = {}
for url, d in details_raw.items():
    for f in d.get("files") or []:
        if f.get("pages"):
            file_pages[(d["course_id"], f["name"])] = f["pages"]
        file_activity_url[(d["course_id"], f["name"])] = url


def course_files(cid: int) -> list[str]:
    return [Path(p).name for p in glob.glob(str(MOODLE / "files" / str(cid) / "*")) if not p.endswith(".txt") and not p.endswith(".vtt")]


def find_file(cid: int, needle: str) -> str | None:
    n = norm_ws(needle).lower()
    names = course_files(cid)
    for nm in names:
        if norm_ws(nm).lower() == n:
            return nm
    for nm in names:
        if n in norm_ws(nm).lower():
            return nm
    return None


_text_cache: dict[tuple[int, str], str] = {}


def deck_text(cid: int, name: str) -> str:
    key = (cid, name)
    if key not in _text_cache:
        base = MOODLE / "files" / str(cid) / name
        t = ""
        for cand in (Path(str(base) + ".txt"), base.with_suffix(".txt")):
            if cand.exists():
                t = read_text(cand)
                break
        _text_cache[key] = t
    return _text_cache[key]


def deck_info(cid: int, name: str) -> dict:
    t = deck_text(cid, name)
    pages = file_pages.get((cid, name))
    if not pages and name.lower().endswith(".pdf"):
        try:  # crude page count straight from the PDF object table
            raw = (MOODLE / "files" / str(cid) / name).read_bytes()
            pages = len(re.findall(rb"/Type\s*/Page[^s]", raw)) or None
            if pages:
                file_pages[(cid, name)] = pages
        except OSError:
            pass
    footers = [(m.end(), int(m.group(1))) for m in re.finditer(r"(?m)^\s*(\d{1,3}) / (\d{1,3})\s*$", t)]
    exact = bool(pages) and len(footers) >= 0.7 * pages
    # repeated header/footer lines (to strip from excerpts)
    from collections import Counter
    cnt = Counter(l.strip() for l in t.split("\n") if l.strip())
    rep = {l for l, c in cnt.items() if c >= 8}
    # body start: after the first outline page
    body = 0
    m = re.search(r"(?m)^(Outline|Overview|Contents?)\s*$", t)
    if m and m.start() < 0.3 * max(1, len(t)):
        f = next((e for e, _ in footers if e > m.end()), None)
        body = f if f else min(len(t), m.end() + 700)
    return dict(text=t, pages=pages, footers=footers, exact=exact, rep=rep, body=body)


_deck_cache: dict[tuple[int, str], dict] = {}


def get_deck(cid, name):
    if (cid, name) not in _deck_cache:
        _deck_cache[(cid, name)] = deck_info(cid, name)
    return _deck_cache[(cid, name)]


def page_of(deck: dict, pos: int) -> int | None:
    pages = deck["pages"]
    if deck["exact"]:
        for e, n in deck["footers"]:
            if e >= pos:
                return n
        return pages
    if not pages or not deck["text"]:
        return None
    return max(1, min(pages, int(pos / len(deck["text"]) * pages) + 1))


def rx(q: str, flags=re.I):
    try:
        return re.compile(q, flags)
    except re.error:
        return re.compile(re.escape(q), flags)


def search(text: str, query: str, start: int, end: int):
    """Find query in text[start:end]; returns match start or None."""
    if not query:
        return None
    for pat in (rx(query), ):
        m = pat.search(text, start, end)
        if m:
            return m.start()
    return None


def make_excerpt(deck: dict, pos: int, n: int = 300) -> str:
    chunk = deck["text"][pos:pos + 900]
    lines = [l.strip() for l in chunk.split("\n") if l.strip() and l.strip() not in deck["rep"]
             and not re.match(r"^\d+ / \d+$", l.strip())]
    s = norm_ws(" ".join(lines))
    return (s[:n].rsplit(" ", 1)[0] + "…") if len(s) > n else s


# --------------------------------------------------------------------------- topic file parsing
class T:  # parsed topic line
    def __init__(self, level, title, anchor, tid, prereq):
        self.level, self.title, self.anchor, self.tid, self.prereq = level, title, anchor, tid, prereq
        self.children: list[T] = []


def parse_topic_line(raw: str):
    body = raw.strip()
    prereq = []
    m = re.search(r" <([A-Za-z0-9_.,\-/ ]+)$", body)
    if m:
        prereq = [x.strip() for x in m.group(1).split(",") if x.strip()]
        body = body[: m.start()]
    tid = None
    m = re.search(r" #([A-Za-z0-9_.\-]+)$", body)
    if m:
        tid = m.group(1)
        body = body[: m.start()]
    anchor = None
    m = re.search(r" @(.*)$", body)
    if m:
        anchor = m.group(1).strip()
        body = body[: m.start()]
    return body.strip(), anchor, tid, prereq


def parse_file(path: Path):
    spec = {"courses": [], "exams": [], "assignlists": [], "deliverables": []}
    cur_course = cur_part = cur_session = None
    stack: list[T] = []
    for ln, raw in enumerate(read_text(path).split("\n"), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw.startswith("COURSE "):
            k, title, teachers = [x.strip() for x in raw[7:].split("|")]
            cur_course = dict(key=k, title=title, teachers=teachers, parts=[])
            spec["courses"].append(cur_course)
        elif raw.startswith("PART "):
            k, ptype, cid = [x.strip() for x in raw[5:].split("|")]
            cur_part = dict(key=k, ptype=ptype, cid=int(cid), sessions=[])
            cur_course["parts"].append(cur_part)
        elif raw.startswith("SESSION "):
            f = [x.strip() for x in raw[8:].split("|")]
            k, title, date = f[0], f[1], f[2]
            extra = f[3] if len(f) > 3 else "-"
            decks, section = [], None
            if extra != "-":
                for piece in re.split(r"\s;\s", extra):
                    piece = piece.strip()
                    if piece.startswith("deck="):
                        dspec = piece[5:]
                        name, a, b = dspec, None, None
                        if "@" in dspec:
                            name, rng = dspec.split("@", 1)
                            a, _, b = rng.partition("..")
                        decks.append(dict(name=name.strip(), a=a or None, b=b or None))
                    elif piece.startswith("section="):
                        section = piece[8:]
            cur_session = dict(key=k, title=title, date=None if date == "-" else date, decks=decks, section=section,
                               roots=[], tasks=[], needs=[], line=ln)
            cur_part["sessions"].append(cur_session)
            stack = []
        elif raw.startswith("EXAM "):
            f = [x.strip() for x in raw[5:].split("|")]
            e = dict(key=f[0], title=f[1], when=f[2], part=None, needs=[], note="")
            for x in f[3:]:
                if x.startswith("part="):
                    e["part"] = x[5:]
                elif x.startswith("needs="):
                    e["needs"] = [y for y in x[6:].split(",") if y]
                else:
                    e["note"] = x
            spec["exams"].append(e)
        elif raw.startswith("ASSIGNLIST "):
            f = [x.strip() for x in raw[11:].split("|")]
            needs = []
            for x in f[4:]:
                if x.startswith("needs="):
                    needs = x[6:].split(",")
            spec["assignlists"].append(dict(part=f[0], title=f[1], due=f[2], note=f[3], needs=needs))
        elif raw.startswith("DELIVERABLE "):
            f = [x.strip() for x in raw[12:].split("|")]
            spec["deliverables"].append(dict(session=f[0], title=f[1], due=f[2], note=f[3]))
        else:
            ind = len(raw) - len(raw.lstrip(" "))
            s = raw.strip()
            if s.startswith("TASK "):
                f = [x.strip() for x in s[5:].split("|")]
                needs = []
                for x in f[2:]:
                    if x.startswith("needs="):
                        needs = [y for y in x[6:].split(",") if y]
                cur_session["tasks"].append(dict(title=f[0], points=f[1] if len(f) > 1 else "-", needs=needs))
                continue
            if s.startswith("NEEDS "):
                cur_session["needs"] += [y.strip() for y in s[6:].split(",") if y.strip()]
                continue
            level = (ind // 2) - 1
            title, anchor, tid, prereq = parse_topic_line(s)
            t = T(level, title, anchor, tid, prereq)
            while stack and stack[-1].level >= level:
                stack.pop()
            if stack:
                stack[-1].children.append(t)
            else:
                cur_session["roots"].append(t)
            stack.append(t)
    return spec


# --------------------------------------------------------------------------- build
nodes: list[dict] = []
by_id: dict[str, dict] = {}
warnings: list[str] = []


def add(node: dict, parent: str | None):
    node["parent"] = parent
    if node["id"] in by_id:
        warnings.append("duplicate id " + node["id"])
        node["id"] += "~"
    by_id[node["id"]] = node
    nodes.append(node)
    return node


def short_code(fullname: str) -> str:
    return fullname.split(",")[0].strip()


def part_label(fullname: str) -> str:
    code = short_code(fullname)
    m = re.search(r",\s*(VL / UE|VL|UE)\s+", fullname)
    return code


def rec_activities(cid: int, sess_key: str) -> list[dict]:
    """Recording / video / zoom links for a session (best effort per course)."""
    c = courses[cid]
    acts = [a for s in c["sections"] for a in s["activities"]]
    m = re.search(r"\.([lu])(\d+)$", sess_key)
    if not m:
        return []
    n = int(m.group(2))
    outs = []
    pref = sess_key.split(".")[0]

    def add_(a):
        outs.append(dict(name=a["name"], type=a["type"], url=a["url"]))

    for a in acts:
        nm = a["name"]
        if a["type"] not in ("opencast", "streamurl"):
            continue
        if pref == "pm" and re.fullmatch(r"Video Lecture %02d" % n, nm):
            add_(a)
        elif pref == "cv" and nm.startswith("Lecture %d:" % n):
            add_(a)
        elif pref == "lw" and re.search(r"Unit %d\b" % n, nm):
            add_(a)
        elif pref == "av" and sess_key.startswith("av.l") and re.search(r"Lecture 0?%d\b" % n, nm):
            add_(a)
        elif pref == "dl" and sess_key in ("dl.l06",) and nm in ("Lecture 6", "Lecture 7"):
            add_(a)
        elif pref == "dl" and sess_key == "dl.l09" and nm in ("Lecture 9", "Lecture 10"):
            add_(a)
        elif pref == "dl" and sess_key.startswith("dl.l") and nm == "Lecture %d" % n:
            add_(a)
    return outs


def pm_lecture_note(cid: int, n: int) -> str:
    for s in courses[cid]["sections"]:
        for a in s["activities"]:
            if a["type"] == "label" and a["name"].startswith("Lecture %02d" % n):
                return norm_ws(a.get("description") or a["name"])
    return ""


def activity_record(a: dict) -> dict:
    d = details_by_url.get(a["url"], {})
    return d


def status_from(d: dict, due_iso: str | None, kind: str):
    st = d.get("status") or {}
    sub = ""
    grading = ""
    remaining = ""
    for k, v in st.items():
        kl = k.lower()
        if "abgabestatus" in kl or "submission status" in kl:
            sub = v
        elif "bewertungsstatus" in kl or "grading status" in kl:
            grading = v
        elif "zeit" in kl or "time" in kl:
            remaining = v
    sl = sub.lower()
    code, label = "unknown", "no status data on Moodle"
    if sl:
        if "keine" in sl or "no submission" in sl:
            code = "missing"
            label = "not submitted"
        elif "bewertung" in sl or "submitted" in sl:
            code = "submitted"
            label = "submitted for grading"
        else:
            code, label = "unknown", sub
        if code == "missing" and due_iso and datetime.fromisoformat(due_iso) < TODAY:
            code = "overdue"
            label = "not submitted, overdue"
        elif code == "missing" and due_iso:
            code = "open"
            label = "open, not submitted yet"
        if grading and code in ("submitted",):
            label += " · " + grading.lower()
    else:
        if due_iso:
            if datetime.fromisoformat(due_iso) < TODAY:
                code, label = "past", "deadline passed (Moodle shows no submission status for this item type)"
            else:
                code, label = "open", "upcoming (no submission status for this item type)"
    detail = remaining
    return dict(code=code, label=label, detail=norm_ws(detail), grading=grading)


def notebook_intro(cid: int, fname: str) -> str:
    p = MOODLE / "files" / str(cid) / fname
    try:
        nb = json.loads(read_text(p))
    except Exception:
        return ""
    out = []
    for cell in nb.get("cells", []):
        if cell.get("cell_type") == "markdown":
            s = "".join(cell.get("source", []))
            out.append(s)
            if sum(len(x) for x in out) > 700:
                break
    return norm_ws(re.sub(r"[#*`$]", "", "  ".join(out)))[:900]


def file_entry(cid: int, name: str) -> dict:
    return dict(name=name, href=file_href(cid, name), pages=file_pages.get((cid, name)),
                kind=Path(name).suffix.lower().lstrip("."))


def build():
    spec = parse_file(TOPICS)
    stats = dict(courses=0, parts=0, sessions=0, topics=0, concepts=0, assignments=0, tasks=0, quizzes=0, checks=0, exams=0)
    topic_nodes: list[dict] = []
    pending_prereq: list[tuple[str, list[str]]] = []
    pending_needs: list[tuple[str, list[str]]] = []
    part_by_key: dict[str, dict] = {}
    session_nodes: dict[str, dict] = {}

    for co in spec["courses"]:
        add(dict(id=co["key"], kind="course", title=co["title"], teachers=co["teachers"], order=len(nodes)), None)
        stats["courses"] += 1
        for pa in co["parts"]:
            cdata = courses.get(pa["cid"])
            if not cdata:
                warnings.append("missing moodle course %s" % pa["cid"])
                continue
            code = short_code(cdata["fullname"])
            code_short = code.split("/")[0] + ("/…" if "/" in code else "")
            combined = "VL / UE" in cdata["fullname"]
            pnode = add(dict(id=pa["key"], kind="part", ptype=pa["ptype"],
                             title=("VL · Lecture" if pa["ptype"] == "VL" else "UE · Exercise / Lab") + " " + code_short,
                             moodle_id=pa["cid"], url=cdata["url"], fullname=cdata["fullname"], code=code,
                             combined=combined, order=len(nodes)), co["key"])
            part_by_key[pa["key"]] = pnode
            stats["parts"] += 1
            for se in pa["sessions"]:
                build_session(se, pa, pnode, stats, topic_nodes, pending_prereq, pending_needs, session_nodes, spec)

    # exams
    for e in spec["exams"]:
        part = part_by_key[e["part"]]
        when = e["when"]
        if when == "-":
            iso = None
            st = dict(code="unknown", label="date not published yet", detail="")
        else:
            iso = when.replace(" ", "T") if " " in when else when + "T00:00"
            past = datetime.fromisoformat(iso) < TODAY
            st = dict(code="past" if past else "open", label="done / past" if past else "upcoming", detail="")
        node = add(dict(id=e["key"], kind="exam", title=e["title"], due=iso, note=e["note"], order=len(nodes),
                        status=st), part["id"])
        pending_needs.append((node["id"], e["needs"]))
        stats["exams"] += 1

    # assign lists (cv labs)
    for al in spec["assignlists"]:
        part = part_by_key[al["part"]]
        node = add(dict(id=part["id"] + ".lab-" + slug(al["title"]), kind="assign", title=al["title"], due=al["due"] + "T23:59",
                        description=al["note"], order=len(nodes), status=dict(code="unknown", label="no status data on Moodle", detail=""),
                        files=[]), part["id"])
        pending_needs.append((node["id"], al["needs"]))
        stats["assignments"] += 1

    # resolve prereq / needs
    for nid, lst in pending_prereq:
        ok = []
        for x in lst:
            if x in by_id:
                ok.append(x)
            else:
                warnings.append("unresolved prereq %s (from %s)" % (x, nid))
        by_id[nid]["prereq"] = ok
    for nid, lst in pending_needs:
        ok = []
        for x in lst:
            if x in by_id:
                ok.append(x)
            else:
                warnings.append("unresolved needs %s (from %s)" % (x, nid))
        by_id[nid]["needs"] = sorted(set(ok), key=ok.index)
    return stats


def build_session(se, pa, pnode, stats, topic_nodes, pending_prereq, pending_needs, session_nodes, spec):
    cid = pa["cid"]
    cdata = courses[cid]
    sid = se["key"]
    date = se["date"]
    snode = add(dict(id=sid, kind="session", title=se["title"], date=date, order=len(nodes), decks=[], videos=[],
                     note=""), pnode["id"])
    session_nodes[sid] = snode
    stats["sessions"] += 1
    if pa["ptype"] == "VL":
        snode["videos"] = rec_activities(cid, sid)
        m = re.search(r"\.l(\d+)$", sid)
        if sid.startswith("pm.l") and m:
            snode["note"] = pm_lecture_note(cid, int(m.group(1)))

    # ------- decks + topic anchoring
    decks = []
    for d in se["decks"]:
        fname = find_file(cid, d["name"])
        if not fname:
            warnings.append("deck not found: %s (%s)" % (d["name"], sid))
            continue
        info = get_deck(cid, fname)
        start, end = info["body"], len(info["text"])
        if d["a"]:
            p = search(info["text"], d["a"], info["body"], len(info["text"]))
            if p is None:
                p = search(info["text"], d["a"], 0, len(info["text"]))
            if p is not None:
                start = p
            else:
                warnings.append("range start not found %s %s" % (sid, d["a"]))
        elif d["b"] is None and se["decks"].index(d) > 0:
            start = 0 if not info["body"] else info["body"]
        if d["b"]:
            p = search(info["text"], d["b"], start + 1, len(info["text"]))
            if p is not None:
                end = p
            else:
                warnings.append("range end not found %s %s" % (sid, d["b"]))
        decks.append(dict(name=fname, info=info, start=start, end=end, ptr=start,
                          pages=info["pages"], exact=info["exact"], cid=cid))
        snode["decks"].append(dict(name=fname, href=file_href(cid, fname), pages=info["pages"],
                                   page_from=page_of(info, start), page_to=page_of(info, max(start, end - 1)),
                                   activity_url=file_activity_url.get((cid, fname))))
    cur = {"i": 0}
    flat: list[dict] = []  # created topic nodes in document order with found flag

    def anchor_for(t: T):
        if not decks:
            return None
        q = t.anchor if t.anchor is not None else t.title
        if q == "":
            return None
        queries = [q]
        if t.anchor is None:
            w = re.findall(r"[A-Za-z][A-Za-z\-']+", t.title)
            if len(w) >= 3:
                queries.append(r"\W+".join(re.escape(x) for x in w[:3]))
            if len(w) >= 2:
                queries.append(r"\W+".join(re.escape(x) for x in w[:2]))
        order = list(range(cur["i"], len(decks))) + list(range(0, cur["i"]))
        for qq in queries:
            for di in order:
                dk = decks[di]
                # forward from pointer first, then whole range
                for lo in (dk["ptr"] if di == cur["i"] else dk["start"], dk["start"]):
                    p = search(dk["info"]["text"], qq, lo, dk["end"])
                    if p is not None:
                        return di, p
        return None

    def make_topic(t: T, parent_id: str, parent_node: dict, level: int):
        kind = "topic" if level == 0 else ("subtopic" if level == 1 else "concept")
        nid = t.tid or (parent_id + "/" + slug(t.title))
        base = nid
        k = 2
        while nid in by_id:
            nid = f"{base}-{k}"
            k += 1
        node = dict(id=nid, kind=kind, title=t.title, order=len(nodes), source="slides" if decks else "title")
        add(node, parent_id)
        if kind == "concept":
            stats["concepts"] += 1
        else:
            stats["topics"] += 1
        topic_nodes.append(node)
        res = anchor_for(t) if decks else None
        if res:
            di, p = res
            dk = decks[di]
            cur["i"] = di
            dk["ptr"] = max(dk["ptr"], p)
            node["_pos"] = (di, p)
            node["deck"] = dk["name"]
            node["deck_href"] = file_href(cid, dk["name"])
            node["page_from"] = page_of(dk["info"], p)
            node["excerpt"] = make_excerpt(dk["info"], p)
            node["page_exact"] = dk["exact"]
            node["source"] = "slides"
        elif decks:
            node["source"] = "outline"
        flat.append(node)
        if t.prereq:
            pending_prereq.append((nid, t.prereq))
        node["_children"] = []
        for c in t.children:
            child = make_topic(c, nid, node, level + 1)
            node["_children"].append(child)
        return node

    if se["roots"]:
        roots = [make_topic(t, sid, snode, 0) for t in se["roots"]]
    else:
        roots = []

    # ------- page ranges: end = page before next anchored node (document order)
    anchored = [n for n in flat if "_pos" in n]
    for i, n in enumerate(anchored):
        di, p = n["_pos"]
        dk = decks[di]
        pf = n["page_from"]
        nxt = None
        for m2 in anchored[i + 1:]:
            if m2["_pos"][0] == di:
                nxt = m2
                break
        if nxt:
            pe = nxt["page_from"] or pf
            n["page_to"] = max(pf or 1, (pe - 1) if (pe and pf and pe > pf) else (pf or 1))
            if n["kind"] != "topic" and pf and not n.get("_children"):
                n["page_to"] = min(n["page_to"], pf + (3 if n["kind"] == "concept" else 5))
        else:
            n["page_to"] = page_of(dk["info"], max(p, dk["end"] - 1)) or pf
    # parents: union of subtree
    def span(n):
        lo = n.get("page_from")
        hi = n.get("page_to")
        for c in n.get("_children", []):
            clo, chi = span(c)
            if clo and (not lo or (n.get("deck") == c.get("deck") or not n.get("deck")) and clo < lo):
                if not n.get("deck"):
                    n["deck"] = c.get("deck")
                    n["deck_href"] = c.get("deck_href")
                    n["page_exact"] = c.get("page_exact")
                lo = min(lo, clo) if lo else clo
            if chi and (not hi or chi > hi) and (n.get("deck") == c.get("deck")):
                hi = chi
        if lo:
            n["page_from"] = lo
            n["page_to"] = max(hi or lo, lo)
        return n.get("page_from"), n.get("page_to")

    for r in roots:
        span(r)
        # inherit excerpt from first child if parent has none
    def inherit(n):
        for c in n.get("_children", []):
            inherit(c)
        if "excerpt" not in n:
            for c in n.get("_children", []):
                if "excerpt" in c:
                    n["excerpt"] = c["excerpt"]
                    break
        # unanchored leaf: inherit parent's page span (flag)
    def inherit_down(n, parent=None):
        if parent is not None and not n.get("page_from") and parent.get("page_from"):
            n["page_from"], n["page_to"] = parent["page_from"], parent["page_to"]
            n["deck"], n["deck_href"], n["page_exact"] = parent.get("deck"), parent.get("deck_href"), parent.get("page_exact")
            n["page_inherited"] = True
            if "excerpt" not in n and parent.get("excerpt"):
                n["excerpt"] = parent["excerpt"]
        for c in n.get("_children", []):
            inherit_down(c, n)
    for r in roots:
        inherit(r)
        inherit_down(r)
    for n in flat:
        n.pop("_pos", None)
        n.pop("_children", None)
    # session summary span
    if decks:
        snode["slide_pages"] = None

    # ------- UE activities
    if se["section"]:
        sec = None
        for s in cdata["sections"]:
            if s["name"] == se["section"]:
                sec = s
                break
        if sec is None:
            for s in cdata["sections"]:
                if s["name"].startswith(se["section"]):
                    sec = s
                    break
        if sec is None:
            warnings.append("section not found: %s (%s)" % (se["section"], sid))
        else:
            build_activities(se, sec, snode, cid, cdata, stats, pending_needs, decks, spec)
    # date for UE sessions = earliest due of children
    if not snode["date"]:
        dues = [n["due"] for n in nodes if n.get("parent") == sid and n.get("due")]
        if dues:
            snode["date"] = min(dues)[:10]
    if se["tasks"] and not any(n.get("parent") == sid and n["kind"] in ("assign",) for n in nodes):
        # synthetic assignment (e.g. AI&Vis lab group project described in labels)
        sec_labels = [a for s in cdata["sections"] if s["name"] in ("Lab Assignment",) for a in s["activities"] if a["type"] == "label"]
        desc = " ".join(norm_ws(a.get("description", "")) for a in sec_labels)
        dels = [x for x in spec["deliverables"] if x["session"] == sid]
        due = max((parse_simple(x["due"]) for x in dels), default=None)
        a = add(dict(id=sid + ".assign", kind="assign", title="Group project: VIS4AI + AI4VIS", description=desc,
                     due=due, url=cdata["url"], order=len(nodes), files=[
                         file_entry(cid, "AI  Visualization — Final Presentation Content.pdf")] if find_file(cid, "Final Presentation Content") else [],
                     status=dict(code="unknown", label="no status data on Moodle (deliverables are registered in Moodle forms/GitHub)", detail="")), sid)
        stats["assignments"] += 1
        attach_tasks(se, a, sid, stats, pending_needs)
        for x in dels:
            dd = add(dict(id=sid + ".d-" + slug(x["title"]), kind="deliverable", title=x["title"], due=parse_simple(x["due"]),
                          description=x["note"], order=len(nodes),
                          status=dict(code="past" if parse_simple(x["due"]) < TODAY.isoformat() else "open",
                                      label="deadline passed (no submission data)" if parse_simple(x["due"]) < TODAY.isoformat() else "upcoming", detail="")), a["id"])
            pending_needs.append((dd["id"], list(se["needs"]) if "Final" in x["title"] else []))
        pending_needs.append((a["id"], list(se["needs"]) + [n for t in se["tasks"] for n in t["needs"]]))


def parse_simple(s: str) -> str:
    m2 = re.match(r"(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2})", s)
    if m2:
        return f"{m2.group(1)}-{m2.group(2)}-{m2.group(3)}T{m2.group(4)}:{m2.group(5)}"
    m = re.match(r"(\d{2})\.(\d{2})\.(\d{4}) (\d{2}):(\d{2})", s)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}T{m.group(4)}:{m.group(5)}"


def attach_tasks(se, anode, sid, stats, pending_needs):
    for i, t in enumerate(se["tasks"], 1):
        pts = t["points"]
        title = t["title"]
        tn = add(dict(id="%s.t%d" % (anode["id"], i), kind="task", title=title, points=None if pts in ("-", "") else pts,
                      order=len(nodes), description=title), anode["id"])
        pending_needs.append((tn["id"], t["needs"]))
        stats["tasks"] += 1


def build_activities(se, sec, snode, cid, cdata, stats, pending_needs, decks, spec):
    sid = snode["id"]
    res_files: list[dict] = []
    for a in sec["activities"]:
        if a["type"] == "resource":
            d = details_by_url.get(a["url"], {})
            for f in d.get("files") or []:
                res_files.append(file_entry(cid, f["name"]))
    assign_nodes = []
    sec_title = sec["name"]
    for a in sec["activities"]:
        if a["type"] not in ("assign", "quiz", "checkmark"):
            continue
        name = a["name"]
        if "(ungraded)" in name and "Introduction" not in name:
            continue
        d = details_by_url.get(a["url"], {})
        dates = d.get("dates") or {}
        opens = closes = due = None
        for k, v in dates.items():
            kl = k.lower()
            txt = (k + " " + str(v))
            if kl.startswith("opened") or "ffnet" in kl and "geschl" not in kl and "close" not in kl:
                opens = parse_dt(txt)
            elif kl.startswith("due") or "llig" in kl:
                due = parse_dt(txt)
            elif "close" in kl or "geschlossen" in kl:
                closes = parse_dt(txt)
        # German key with embedded date: "Geöffnet\nDienstag, 6. Oktober 2026, 00": "00"
        due_eff = due or closes
        kind = {"assign": "assign", "quiz": "quiz", "checkmark": "check"}[a["type"]]
        title = name
        suffix = ": " + sec_title
        if name.endswith(suffix):
            title = name[: -len(suffix)]
        elif sec_title in name:
            title = name.replace(sec_title, "").strip(" :")
        if kind == "assign" and title.lower().startswith("tasks"):
            title = "Tasks (assignment)"
        desc = norm_ws(d.get("intro") or a.get("description") or "")
        files = [file_entry(cid, f["name"]) for f in (d.get("files") or [])]
        for rf in res_files:
            if not any(x["name"] == rf["name"] for x in files):
                files.append(rf)
        # description from the sheet's PDF / notebook
        extra = ""
        for dk in decks:
            if dk["name"].lower().endswith(".pdf") and kind == "assign":
                extra = norm_ws(dk["info"]["text"])[:1100]
        if not extra and kind == "assign":
            for f in files:
                if f["name"].endswith(".ipynb"):
                    extra = notebook_intro(cid, f["name"])
                    break
        node = add(dict(id="%s.%s%d" % (sid, kind, len([n for n in nodes if n.get("parent") == sid]) + 1), kind=kind, title=title,
                        full_title=name, url=a["url"], opens=opens, due=due_eff, closes=closes if due else None,
                        description=desc, material_text=extra, files=files if kind == "assign" else [],
                        status=status_from(d, due_eff, kind), order=len(nodes)), sid)
        if kind == "assign":
            stats["assignments"] += 1
            assign_nodes.append(node)
        elif kind == "quiz":
            stats["quizzes"] += 1
        else:
            stats["checks"] += 1
        pending_needs.append((node["id"], list(se["needs"])))
    if assign_nodes and se["tasks"]:
        first = assign_nodes[0]
        attach_tasks(se, first, sid, stats, pending_needs)
        # assignment needs = sheet needs + task needs
        for i, (nid, lst) in enumerate(pending_needs):
            if nid == first["id"]:
                pending_needs[i] = (nid, lst + [n for t in se["tasks"] for n in t["needs"]])
        pts = [float(re.sub(r"[^0-9.]", "", t["points"]) or 0) for t in se["tasks"] if t["points"] not in ("-", "")]
        if pts:
            first["points"] = sum(pts)
    elif se["tasks"]:
        warnings.append("tasks but no assignment in %s" % sid)


def main():
    if not TOPICS.exists():
        print("missing", TOPICS, "(hand-authored topic decomposition, gitignored)")
        sys.exit(1)
    stats = build()
    # finalize: remove helper keys, order children sensibly
    for n in nodes:
        for k in [k for k in n if k.startswith("_")]:
            n.pop(k)
    ids = set(by_id)
    prereq_edges = sum(len(n.get("prereq", [])) for n in nodes)
    needs_edges = sum(len(n.get("needs", [])) for n in nodes)
    stats.update(nodes=len(nodes), prereq_edges=prereq_edges, needs_edges=needs_edges,
                 fine_topics=stats["topics"] + stats["concepts"])
    anchored = sum(1 for n in nodes if n["kind"] in ("topic", "subtopic", "concept") and n.get("page_from") and not n.get("page_inherited"))
    total_topics = sum(1 for n in nodes if n["kind"] in ("topic", "subtopic", "concept"))
    stats["topics_with_own_page_anchor"] = anchored
    stats["topic_total"] = total_topics
    data = dict(meta=dict(generated=datetime.now().isoformat(timespec="seconds"), today=TODAY.isoformat(timespec="minutes"),
                          stats=stats, warnings=warnings[:200]), nodes=nodes)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "v1_tree.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf8")
    (OUT / "v1_tree.js").write_text("window.VARIANT_DATA_V1_TREE = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf8")
    print(json.dumps(stats, indent=1))
    print("warnings:", len(warnings))
    for w in warnings[:80]:
        print("  -", w)


if __name__ == "__main__":
    main()
