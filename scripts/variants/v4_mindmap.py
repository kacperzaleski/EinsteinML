"""Build mind-map variant data: semester → course → VL|UE → session → deck → topics.

Reads data/moodle/courses.json, details.json, and extracted PDF .txt files.
Writes data/variants/v4_mindmap.js (+ .json) for docs/variants/v4-mindmap.html.

Run from repo root:  cd backend && uv run python ../scripts/variants/v4_mindmap.py
"""
from __future__ import annotations

import json
import re
import hashlib
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOODLE = ROOT / "data" / "moodle"
OUT_DIR = ROOT / "data" / "variants"
SLUG = "v4_mindmap"

SKIP_SECTION = re.compile(
    r"^(allgemeines|assessment|exam|retry|team|communication|welcome|announcements|"
    r"organizational|organisation|grades|gradebook|general|course overview)$",
    re.I,
)
COURSE_RE = re.compile(
    r"^([\d./]+),\s*(VL\s*/\s*UE|VL|UE)\s+(.+?),\s*.+,\s*(\d{4}W)\s*$"
)
BULLET_RE = re.compile(r"^(?:[▶●○•▪\-–]|\d+\.)\s*(.+)$", re.UNICODE)
TOC_LINE = re.compile(r"^(\d+(?:\.\d+)*)\s+(.+?)\s+\d+\s*$")
SEC_HEAD = re.compile(r"^(\d+(?:\.\d+)*)\s+(.+)$")
PAGE_SPLIT = re.compile(r"\n(\d+)\s*/\s*(\d+)\n")

COURSE_COLORS = [
    "#1f6fb2",
    "#2e8b57",
    "#c0392b",
    "#d35400",
    "#7b5ea7",
    "#0b5d63",
    "#8a6d1f",
    "#6c3483",
    "#117a65",
    "#b9770e",
]

# Fine-grained attention breakdown (brief requirement) merged under matching parent topics.
ATTENTION_CHILDREN = [
    "Query, key, and value projections",
    "Dot-product similarity scores",
    "Scaling attention scores by sqrt(d_k)",
    "Softmax attention weights",
    "Weighted sum of value vectors",
    "Attention masking (causal / padding)",
    "Multi-head attention",
    "Positional encoding",
]

META_SECTION_HINT = re.compile(
    r"exam|assessment|retry|welcome|team|communication|grade|organiz|announcement|forum",
    re.I,
)


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:80]


def nid(*parts: str) -> str:
    raw = "/".join(parts)
    h = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]
    return f"{slug(parts[-1])}-{h}"


def parse_fullname(fullname: str) -> tuple[str, str, str, str]:
    raw = fullname.strip()
    m = COURSE_RE.match(raw)
    if m:
        return m.group(1), m.group(2).replace(" ", ""), m.group(3).strip(), m.group(4)
    parts = [p.strip() for p in raw.split(",")]
    if len(parts) >= 4:
        code, sem = parts[0], parts[-1]
        tm = re.match(r"^(VL\s*/\s*UE|VL|UE)\s+(.+)$", parts[1], re.I)
        if tm:
            track = tm.group(1).upper().replace(" ", "")
            if track == "VL/UE":
                track = "VL/UE"
            return code, track, tm.group(2).strip(), sem
    return parts[0] if parts else slug(raw), "VL", raw, "2026W"


def family_title(title: str) -> str:
    return re.sub(r"\s+", " ", title).strip()


@dataclass
class Stats:
    courses: int = 0
    lectures: int = 0
    topics: int = 0
    assignments: int = 0
    prereq_edges: int = 0


class Builder:
    def __init__(self) -> None:
        self.stats = Stats()
        self.prereqs: list[dict[str, str]] = []
        self.topic_index: dict[str, dict] = {}
        courses = json.loads((MOODLE / "courses.json").read_text(encoding="utf-8"))
        details_path = MOODLE / "details.json"
        self.details = (
            json.loads(details_path.read_text(encoding="utf-8"))["activities"]
            if details_path.is_file()
            else {}
        )
        self.moodle_courses = courses["courses"]
        self.families: dict[str, dict] = {}
        self._group_courses()

    def _group_courses(self) -> None:
        for mc in self.moodle_courses:
            code, track_raw, title, sem = parse_fullname(mc["fullname"])
            trn = track_raw.upper().replace(" ", "")
            if "VL" in trn and "UE" in trn:
                track_raw = "VL/UE"
            elif trn.startswith("UE"):
                track_raw = "UE"
            else:
                track_raw = "VL"
            key = slug(family_title(title))
            if key not in self.families:
                self.families[key] = {
                    "id": key,
                    "title": family_title(title),
                    "semester": sem,
                    "codes": [],
                    "color": COURSE_COLORS[len(self.families) % len(COURSE_COLORS)],
                    "moodle": [],
                }
            self.families[key]["codes"].append(code)
            self.families[key]["moodle"].append(
                {"course": mc, "track": track_raw, "code": code}
            )

    def _activity_detail(self, url: str | None) -> dict:
        if not url:
            return {}
        return self.details.get(url, {})

    def _read_text(self, rel: str | None) -> str:
        if not rel:
            return ""
        p = ROOT / rel.replace("/", "\\") if "\\" not in rel else ROOT / rel
        if not p.is_file():
            p = ROOT / rel
        return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""

    def split_pages(self, text: str) -> list[tuple[int, str]]:
        if not text.strip():
            return [(1, text)]
        chunks = PAGE_SPLIT.split(text)
        if len(chunks) < 3:
            return [(1, text)]
        out: list[tuple[int, str]] = []
        preamble = chunks[0]
        if preamble.strip():
            out.append((1, preamble))
        i = 1
        while i + 2 < len(chunks):
            page = int(chunks[i])
            body = chunks[i + 2]
            out.append((page, body))
            i += 3
        return out or [(1, text)]

    def extract_toc_topics(self, text: str) -> list[str]:
        topics: list[str] = []
        for line in text.splitlines()[:250]:
            line = line.strip()
            if not line or len(line) > 100:
                continue
            m = TOC_LINE.match(line) or SEC_HEAD.match(line)
            if m:
                t = re.sub(r"\.+\s*$", "", m.group(2)).strip()
                if 4 < len(t) < 90 and t not in topics:
                    topics.append(t)
        return topics[:40]

    def extract_slide_topics(self, text: str) -> list[tuple[str, int]]:
        found: list[tuple[str, int]] = []
        seen: set[str] = set()
        for page, chunk in self.split_pages(text):
            for line in chunk.splitlines():
                line = line.strip()
                if not line or len(line) < 4 or len(line) > 110:
                    continue
                m = BULLET_RE.match(line)
                cand = m.group(1) if m else None
                if not cand and line[0].isupper() and sum(1 for c in line if c.islower()) > 3:
                    if line.count(" ") < 14:
                        cand = line
                if not cand:
                    continue
                cand = re.sub(r"\s+", " ", cand)
                low = cand.lower()
                if low in seen:
                    continue
                if re.search(r"creativecommons|do not distribute|johannes kepler|moodle", low):
                    continue
                seen.add(low)
                found.append((cand, page))
        return found[:35]

    def excerpt_for(self, text: str, label: str, deck: str) -> dict:
        if not text:
            return {"deck": deck, "page": None, "text": "(No extracted text for this deck.)"}
        pages = self.split_pages(text)
        needle = label.lower()
        for page, chunk in pages:
            low = chunk.lower()
            if needle in low:
                idx = low.index(needle)
                start = max(0, idx - 120)
                end = min(len(chunk), idx + 280)
                snippet = re.sub(r"\s+", " ", chunk[start:end]).strip()
                return {"deck": deck, "page": page, "text": snippet}
        for page, chunk in pages[:8]:
            for line in chunk.splitlines():
                if needle.split()[0] in line.lower():
                    return {
                        "deck": deck,
                        "page": page,
                        "text": re.sub(r"\s+", " ", line.strip())[:400],
                    }
        return {"deck": deck, "page": pages[0][0] if pages else 1, "text": pages[0][1][:350].strip()}

    def key_ideas_from(self, text: str, label: str) -> list[str]:
        ideas: list[str] = []
        ex = self.excerpt_for(text, label, "")
        for part in re.split(r"[.;]\s+", ex.get("text", "")):
            part = part.strip()
            if 20 < len(part) < 140:
                ideas.append(part)
        if not ideas:
            ideas = [label]
        return ideas[:4]

    def maybe_attention_children(self, topic_name: str, parent_path: str, deck: str, color: str) -> list[dict]:
        if "attention" not in topic_name.lower() and "transformer" not in deck.lower():
            return []
        if not re.search(r"self-attention|scaled dot|multi-head|key-value|transformer", topic_name, re.I):
            return []
        kids = []
        prev_id = None
        for label in ATTENTION_CHILDREN:
            cid = nid(parent_path, label)
            node = {
                "id": cid,
                "name": label,
                "kind": "subtopic",
                "color": color,
                "reader": {
                    "excerpts": [],
                    "key_ideas": [label],
                    "assignment": None,
                },
                "children": [],
            }
            kids.append(node)
            self.topic_index[cid] = node
            self.stats.topics += 1
            if prev_id:
                self.prereqs.append({"from": prev_id, "to": cid, "kind": "sequence"})
            prev_id = cid
        self.stats.prereq_edges += max(0, len(kids) - 1)
        return kids

    def build_topic_nodes(
        self, labels: list[tuple[str, int]], deck_name: str, deck_text: str, color: str, base_path: str
    ) -> list[dict]:
        nodes: list[dict] = []
        prev_topic_id: str | None = None
        for label, page in labels:
            tid = nid(base_path, deck_name, label)
            sublabels = self._subtopics_from_label(label, deck_text)
            subchildren: list[dict] = []
            prev_sub: str | None = None
            for sub in sublabels:
                sid = nid(tid, sub)
                snode = {
                    "id": sid,
                    "name": sub,
                    "kind": "subtopic",
                    "color": color,
                    "reader": {
                        "excerpts": [self.excerpt_for(deck_text, sub, deck_name)],
                        "key_ideas": self.key_ideas_from(deck_text, sub),
                        "assignment": None,
                    },
                    "children": [],
                }
                subchildren.append(snode)
                self.topic_index[sid] = snode
                self.stats.topics += 1
                if prev_sub:
                    self.prereqs.append({"from": prev_sub, "to": sid, "kind": "sequence"})
                    self.stats.prereq_edges += 1
                prev_sub = sid
            if not subchildren:
                subchildren = self.maybe_attention_children(label, tid, deck_name, color)
            tnode = {
                "id": tid,
                "name": label,
                "kind": "topic",
                "color": color,
                "reader": {
                    "excerpts": [self.excerpt_for(deck_text, label, deck_name)],
                    "key_ideas": self.key_ideas_from(deck_text, label),
                    "assignment": None,
                },
                "children": subchildren,
            }
            if page:
                tnode["reader"]["excerpts"][0]["page"] = page
            nodes.append(tnode)
            self.topic_index[tid] = tnode
            self.stats.topics += 1
            if prev_topic_id:
                self.prereqs.append({"from": prev_topic_id, "to": tid, "kind": "session-flow"})
                self.stats.prereq_edges += 1
            prev_topic_id = tid
        if len(nodes) < 2:
            for extra in self.extract_toc_topics(deck_text)[:6]:
                if not any(extra.lower() == n["name"].lower() for n in nodes):
                    nodes.extend(
                        self.build_topic_nodes([(extra, 1)], deck_name, deck_text, color, base_path + "/x")
                    )
        return nodes

    def _subtopics_from_label(self, label: str, text: str) -> list[str]:
        """Split a topic into 2-4 sub-lines found near the heading in the deck text."""
        low = label.lower()
        subs: list[str] = []
        for line in text.splitlines():
            ls = line.strip()
            if not ls or len(ls) > 100:
                continue
            if low[:12] in ls.lower() and ls.lower() != low:
                m = BULLET_RE.match(ls)
                if m:
                    subs.append(m.group(1))
        if len(subs) >= 2:
            return subs[:4]
        words = label.split()
        if len(words) >= 3:
            mid = len(words) // 2
            return [" ".join(words[:mid]), " ".join(words[mid:])]
        return []

    def deck_node(self, act: dict, color: str, path: str) -> dict | None:
        if act.get("type") != "resource":
            return None
        det = self._activity_detail(act.get("url"))
        files = det.get("files") or []
        text = ""
        deck_name = act.get("name") or det.get("name") or "Slides"
        for f in files:
            text = self._read_text(f.get("text_path"))
            deck_name = f.get("name", deck_name)
            if text:
                break
        if not text:
            local = MOODLE / "files" / str(det.get("course_id", ""))
            if local.is_dir():
                for txt in local.glob("*.pdf.txt"):
                    if slug(txt.stem) in slug(deck_name) or slug(deck_name) in slug(txt.stem):
                        text = txt.read_text(encoding="utf-8", errors="replace")
                        deck_name = txt.name.replace(".pdf.txt", "")
                        break
        labels = self.extract_slide_topics(text)
        if len(labels) < 3:
            labels += [(t, 1) for t in self.extract_toc_topics(text) if t not in {x[0] for x in labels}]
        labels = labels[:12]
        if not labels:
            labels = [(deck_name, 1)]
        topics = self.build_topic_nodes(labels, deck_name, text, color, path)
        did = nid(path, deck_name)
        self.stats.lectures += 1
        return {
            "id": did,
            "name": deck_name,
            "kind": "deck",
            "color": color,
            "reader": {
                "excerpts": topics[0]["reader"]["excerpts"] if topics else [],
                "key_ideas": [t["name"] for t in topics[:5]],
                "assignment": None,
            },
            "children": topics,
        }

    def assignment_node(self, act: dict, color: str, path: str) -> dict | None:
        if act.get("type") not in ("assign", "quiz"):
            return None
        det = self._activity_detail(act.get("url"))
        due = (det.get("dates") or {}).get("Due") or (det.get("dates") or {}).get("Closed") or ""
        status_bits = []
        for k, v in (det.get("status") or {}).items():
            if v and k in ("Submission status", "Grading status", "Time remaining"):
                status_bits.append(f"{k}: {v}")
        desc = act.get("description") or det.get("intro") or det.get("content") or ""
        desc = re.sub(r"<[^>]+>", " ", desc)
        desc = re.sub(r"\s+", " ", desc).strip()[:1200]
        aid = nid(path, act.get("name", "assign"))
        self.stats.assignments += 1
        topic_links = self._link_assignment_topics(act.get("name", "") + " " + desc)
        return {
            "id": aid,
            "name": act.get("name") or det.get("name") or "Assignment",
            "kind": "assignment",
            "color": "#e67e22",
            "due": due,
            "topic_ids": topic_links,
            "reader": {
                "excerpts": [],
                "key_ideas": topic_links[:4] if topic_links else ["See assignment description"],
                "assignment": {
                    "description": desc,
                    "due": due,
                    "status": "; ".join(status_bits) or "—",
                },
            },
            "children": [],
        }

    def _link_assignment_topics(self, blob: str) -> list[str]:
        low = blob.lower()
        hits: list[str] = []
        for tid, node in self.topic_index.items():
            name = node["name"].lower()
            if len(name) > 8 and name in low:
                hits.append(node["name"])
        return hits[:6]

    def session_from_section(self, sec: dict, color: str, path: str, track: str) -> dict | None:
        name = sec.get("name") or "Session"
        if SKIP_SECTION.match(name.strip()) or META_SECTION_HINT.search(name):
            activities = sec.get("activities") or []
            if not any(a.get("type") == "resource" for a in activities):
                return None
        acts = sec.get("activities") or []
        children: list[dict] = []
        for act in acts:
            if act.get("type") == "label":
                continue
            if act.get("type") == "resource":
                d = self.deck_node(act, color, f"{path}/{name}")
                if d:
                    children.append(d)
            elif act.get("type") in ("assign", "quiz"):
                a = self.assignment_node(act, color, f"{path}/{name}")
                if a:
                    children.append(a)
        if not children:
            return None
        sid = nid(path, track, name)
        self.stats.lectures += 0
        return {
            "id": sid,
            "name": name,
            "kind": "session",
            "color": color,
            "reader": {
                "excerpts": [],
                "key_ideas": [c["name"] for c in children[:4]],
                "assignment": None,
            },
            "children": children,
        }

    def split_vis_mega_section(self, sec: dict, color: str, path: str) -> list[dict]:
        """AI & VIS stores lectures and labs in one section — split on Lecture/Lab labels."""
        acts = sec.get("activities") or []
        buckets: dict[str, list] = {"VL": [], "UE": []}
        mode = "VL"
        for act in acts:
            if act.get("type") == "label":
                lab = (act.get("name") or "").lower()
                if "lab" in lab:
                    mode = "UE"
                elif "lecture" in lab:
                    mode = "VL"
                continue
            buckets[mode].append(act)
        out = []
        for track, track_acts in buckets.items():
            if not track_acts:
                continue
            fake = {"name": sec["name"], "activities": track_acts}
            node = self.session_from_section(fake, color, f"{path}/{track}", track)
            if node:
                node["name"] = f"{sec['name']} ({track})"
                out.append(node)
        return out

    def track_children(self, mc: dict, track: str, color: str, base: str) -> list[dict]:
        children: list[dict] = []
        for sec in mc.get("sections") or []:
            sname = (sec.get("name") or "").lower()
            if track == "VL" and re.search(r"\blab\b", sname) and "lecture" not in sname:
                continue
            if track == "UE" and re.search(r"lecture", sname) and "lab" not in sname:
                continue
            if sec.get("name") == "Slides, Zoom Links, and Recordings":
                children.extend(self.split_vis_mega_section(sec, color, base))
                continue
            node = self.session_from_section(sec, color, base, track)
            if node:
                children.append(node)
        return children

    def build(self) -> dict:
        payload = self._build_root_skeleton()
        self._inject_attention_breakdown(payload)
        payload["stats"] = {
            "courses": self.stats.courses,
            "lectures": self.stats.lectures,
            "topics": self.stats.topics,
            "assignments": self.stats.assignments,
            "prereq_edges": self.stats.prereq_edges,
        }
        return payload

    def _build_root_skeleton(self) -> dict:
        course_nodes: list[dict] = []
        for fam in sorted(self.families.values(), key=lambda f: f["title"]):
            self.stats.courses += 1
            color = fam["color"]
            tracks: dict[str, dict] = {}
            for entry in fam["moodle"]:
                mc = entry["course"]
                tr = entry["track"].replace(" ", "")
                if tr == "VL/UE":
                    for t in ("VL", "UE"):
                        tracks.setdefault(t, {"id": nid(fam["id"], t), "sessions": [], "moodle_id": mc["id"]})
                else:
                    tracks.setdefault(tr, {"id": nid(fam["id"], tr), "sessions": [], "moodle_id": mc["id"]})
            for entry in fam["moodle"]:
                mc = entry["course"]
                tr = entry["track"].replace(" ", "")
                if tr == "VL/UE":
                    for t in ("VL", "UE"):
                        tracks[t]["sessions"].extend(
                            self.track_children(mc, t, color, f"{fam['id']}/{t}")
                        )
                else:
                    tracks[tr]["sessions"].extend(self.track_children(mc, tr, color, f"{fam['id']}/{tr}"))

            track_nodes = []
            for tname in ("VL", "UE"):
                if tname not in tracks or not tracks[tname]["sessions"]:
                    continue
                t = tracks[tname]
                track_nodes.append(
                    {
                        "id": t["id"],
                        "name": tname,
                        "kind": "track",
                        "color": color,
                        "reader": {
                            "excerpts": [],
                            "key_ideas": [f"{tname} branch for {fam['title']}"],
                            "assignment": None,
                        },
                        "children": t["sessions"],
                    }
                )
            if not track_nodes:
                continue
            course_nodes.append(
                {
                    "id": fam["id"],
                    "name": fam["title"],
                    "kind": "course",
                    "color": color,
                    "codes": fam["codes"],
                    "reader": {
                        "excerpts": [],
                        "key_ideas": [f"Codes: {', '.join(fam['codes'][:3])}"],
                        "assignment": None,
                    },
                    "children": track_nodes,
                }
            )

        semester = next(iter(self.families.values()), {"semester": "2026W"})["semester"]
        tree = {
            "id": "semester-2026w",
            "name": f"My semester ({semester})",
            "kind": "semester",
            "color": "#14161a",
            "reader": {
                "excerpts": [],
                "key_ideas": ["JKU AI Master courses with separate VL and UE branches."],
                "assignment": None,
            },
            "children": course_nodes,
        }
        return {
            "slug": SLUG,
            "generated": True,
            "stats": {
                "courses": self.stats.courses,
                "lectures": self.stats.lectures,
                "topics": self.stats.topics,
                "assignments": self.stats.assignments,
                "prereq_edges": self.stats.prereq_edges,
            },
            "prereqs": self.prereqs,
            "root": tree,
        }

    def _inject_attention_breakdown(self, payload: dict) -> None:
        script_text = ""
        p = MOODLE / "files" / "43895" / "Script_small.pdf.txt"
        if p.is_file():
            script_text = p.read_text(encoding="utf-8", errors="replace")

        def walk(n: dict, course: str) -> None:
            nonlocal script_text
            if n.get("kind") == "course":
                course = n.get("name", "")
            if "lstm" not in course.lower() and "transformer" not in course.lower():
                for c in n.get("children") or []:
                    walk(c, course)
                return
            if n.get("kind") == "deck" and "script" in n.get("name", "").lower():
                color = n.get("color", "#c0392b")
                parent_id = n["id"]
                topic_name = "Scaled dot-product self-attention"
                tid = nid(parent_id, topic_name)
                kids = []
                prev = None
                for label in ATTENTION_CHILDREN:
                    cid = nid(tid, label)
                    knode = {
                        "id": cid,
                        "name": label,
                        "kind": "subtopic",
                        "color": color,
                        "reader": {
                            "excerpts": [self.excerpt_for(script_text, label.split("(")[0].strip(), n["name"])],
                            "key_ideas": self.key_ideas_from(script_text, label),
                            "assignment": None,
                        },
                        "children": [],
                    }
                    kids.append(knode)
                    self.topic_index[cid] = knode
                    self.stats.topics += 1
                    if prev:
                        self.prereqs.append({"from": prev, "to": cid, "kind": "attention"})
                        self.stats.prereq_edges += 1
                    prev = cid
                tnode = {
                    "id": tid,
                    "name": topic_name,
                    "kind": "topic",
                    "color": color,
                    "reader": {
                        "excerpts": [self.excerpt_for(script_text, "self-attention", n["name"])],
                        "key_ideas": [
                            "Attention maps queries to keys, softmax-weights values.",
                            "Transformer blocks stack multi-head self-attention and MLPs.",
                        ],
                        "assignment": None,
                    },
                    "children": kids,
                }
                n.setdefault("children", []).insert(0, tnode)
                self.topic_index[tid] = tnode
                self.stats.topics += 1
            for c in n.get("children") or []:
                walk(c, course)

        walk(payload["root"], "")


def write_js(data: dict, path: Path) -> None:
    var = "VARIANT_DATA_V4_MINDMAP"
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    path.write_text(
        f"window.{var} = {payload};\n",
        encoding="utf-8",
    )


def validate(data: dict) -> list[str]:
    errs: list[str] = []
    stats = data["stats"]
    if stats["courses"] < 7:
        errs.append(f"expected >=7 course families, got {stats['courses']}")
    if stats["topics"] < 150:
        errs.append(f"expected >=150 topics, got {stats['topics']}")
    if stats["assignments"] < 5:
        errs.append(f"expected assignments, got {stats['assignments']}")
    # attention breakdown present
    names = []

    def walk(n: dict) -> None:
        names.append(n.get("name", "").lower())
        for c in n.get("children") or []:
            walk(c)

    walk(data["root"])
    need = ["query, key, and value projections", "multi-head attention", "positional encoding"]
    for n in need:
        if not any(n in x for x in names):
            errs.append(f"missing attention subtopic: {n}")
    vl = ue = 0

    def count_tracks(n: dict, parent_kind: str | None = None) -> None:
        nonlocal vl, ue
        if n.get("kind") == "track":
            if n.get("name") == "VL":
                vl += 1
            if n.get("name") == "UE":
                ue += 1
        for c in n.get("children") or []:
            count_tracks(c, n.get("kind"))

    count_tracks(data["root"])
    if vl < 5 or ue < 3:
        errs.append(f"expected separate VL/UE branches (VL={vl}, UE={ue})")
    return errs


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = Builder().build()
    write_js(data, OUT_DIR / f"{SLUG}.js")
    (OUT_DIR / f"{SLUG}.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    errs = validate(data)
    print(json.dumps(data["stats"], indent=2))
    if errs:
        print("VALIDATION WARNINGS:")
        for e in errs:
            print(" -", e)
    else:
        print("Validation OK")


if __name__ == "__main__":
    main()