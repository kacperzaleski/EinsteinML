"""Build the knowledge baseline from the scraped JKU Studienhandbuch. No LLM, no hand-written facts.

Reads  fixtures/jku/curriculum.json   (module tree; scripts/jku_parse.py)
       fixtures/jku/course_pages.json (every course page; scripts/jku_scrape.py)
Writes fixtures/jku/knowledge.json:
  source   where everything comes from
  modules  [{id, name, program, parent, url, ects}]            the curriculum's subjects/tracks = map regions
  tracks   [{id, name, module_id, focus[]}]                    MSc elective tracks (curriculum §5)
  courses  [{id, name, program, module_id, level, ects, parts[{type, url, code, ects}], responsible,
             competences, knowledge, criteria, skills[{id, title, k, text, url}]}]
  edges    [{prereq, course, basis}]                           only orderings the source supports:
           basis "sequence": numbered courses of one series (Mathematics for AI I -> II -> III)
           basis "curriculum year": same compulsory module/track, curriculum year N -> N+1 (recommended order,
                                    not a hard rule; elective pools get none)

Run from the repo root:  python scripts/jku_knowledge.py
"""
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CUR = json.loads((ROOT / "fixtures/jku/curriculum.json").read_text())
PAGES = {p["page_id"]: p for p in json.loads((ROOT / "fixtures/jku/course_pages.json").read_text())}
OUT = ROOT / "fixtures/jku/knowledge.json"

# Curriculum 2025 (MSc, studienhandbuch.jku.at/text/1283) §5: the four elective tracks; track 3 has two foci.
TRACKS = [
    ("ai-for-simulation", "AI for Simulation", []),
    ("embedded-intelligence-and-signal-processing", "Embedded Intelligence and Signal Processing", []),
    ("symbolic-ai-and-mathematical-foundations", "Symbolic AI and Mathematical Foundations",
     ["symbolic-ai", "mathematical-foundations"]),
    ("ai-and-life-sciences", "AI and Life Sciences", []),
]
PLACEHOLDER = re.compile(r"^(see |siehe |as in |wie (in )?der )", re.I)
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5}
SERIES = re.compile(r"^(.*?)\s+(I{1,3}|IV|V|[1-5])$")


def page_id(url: str) -> str:
    return url.rstrip("/").rsplit("/", 1)[-1]


def level_of(raw: str | None) -> str | None:
    m = re.match(r"\s*([BM]\d?)\b", raw or "")
    return m.group(1) if m else None


def build() -> dict:
    modules, courses = [], []

    def walk(node, program, parent):
        if node.get("kind") == "course":
            pages = [PAGES[page_id(p["url"])] for p in node.get("parts") or [] if page_id(p["url"]) in PAGES]
            pages.sort(key=lambda p: p.get("type") not in ("VL", "KV"))  # lecture text first
            skills, seen = [], set()
            for p in pages:
                for s in p.get("skills", []):
                    key = s["title"].lower()
                    if PLACEHOLDER.match(s["title"]) or key in seen:
                        continue
                    seen.add(key)
                    skills.append({"id": f"{node['id']}#{len(skills) + 1}", "title": s["title"], "k": s["k"],
                                   "text": s["text"], "url": p["url"]})
            first = lambda f: next((p.get(f) for p in pages if p.get(f) and not PLACEHOLDER.match(p.get(f))), "")
            courses.append({
                "id": node["id"], "name": node["name"], "program": program, "module_id": parent,
                "level": next((level_of(p.get("level")) for p in pages if level_of(p.get("level"))), None),
                "ects": node.get("ects"),
                "parts": [{"type": p.get("type"), "url": p["url"], "code": p.get("code"), "ects": p.get("ects")}
                          for p in pages],
                "responsible": sorted({p["responsible"] for p in pages if p.get("responsible")}),
                "competences": first("competences"), "knowledge": first("knowledge"), "criteria": first("criteria"),
                "skills": skills,
            })
            return
        nid = node["id"]
        if parent is not None:  # programs are not regions
            modules.append({"id": nid, "name": node["name"], "program": program, "parent": parent,
                            "url": node.get("url"), "ects": node.get("ects")})
        for ch in node.get("children", []):
            walk(ch, program, nid)

    for prog in CUR["programs"]:
        walk(prog, prog["id"], None)

    by_id = {c["id"]: c for c in courses}
    edges: set[tuple[str, str, str]] = set()
    # 1) numbered series within one program: X I -> X II, X 1 -> X 2
    series = defaultdict(list)
    for c in courses:
        m = SERIES.match(c["name"])
        if m:
            n = ROMAN.get(m.group(2)) or int(m.group(2)) if m.group(2).isdigit() or m.group(2) in ROMAN else None
            series[(c["program"], m.group(1).strip().lower())].append((n, c["id"]))
    for items in series.values():
        items.sort()
        for (n1, a), (n2, b) in zip(items, items[1:]):
            if n2 == n1 + 1:
                edges.add((a, b, "sequence"))
    # 2) same module, curriculum year N -> N+1 (only where the module has courses in both years)
    # B1..B3 = years 1..3, M1/M2 = years 4/5: an M1 course in a Bachelor module comes after B3, not next to B1
    year = lambda lv: int(lv[1]) + (3 if lv[0] == "M" else 0) if lv and len(lv) == 2 else None
    per_module = defaultdict(list)
    for c in courses:  # elective pools (Area of Specialization) have no recommended order between their courses
        if year(c["level"]) and "/area-of-specialization" not in c["module_id"]:
            per_module[c["module_id"]].append(c)
    for cs in per_module.values():
        for a in cs:
            for b in cs:
                if year(b["level"]) == year(a["level"]) + 1 and (a["id"], b["id"], "sequence") not in edges:
                    edges.add((a["id"], b["id"], "curriculum year"))
    mod_ids = {m["id"] for m in modules}
    tracks = []
    for tid, name, foci in TRACKS:
        mid = next((m for m in mod_ids if m.startswith("ai-msc/elective-tracks/") and m.endswith("/" + tid)), None)
        tracks.append({"id": tid, "name": name, "module_id": mid,
                       "focus": [f for f in (next((m for m in mod_ids if m.endswith("/" + fid)), None) for fid in foci) if f]})
    return {
        "source": {
            "site": "https://studienhandbuch.jku.at",
            "programs": [{"id": p["id"], "name": p["name"], "url": p["url"]} for p in CUR["programs"]],
            "curricula": ["https://studienhandbuch.jku.at/text/1280", "https://studienhandbuch.jku.at/text/1283"],
            "note": "Generated by scripts/jku_scrape.py + scripts/jku_knowledge.py from the published pages. "
                    "Edges are orderings the curriculum supports, not invented prerequisites.",
        },
        "modules": modules, "tracks": tracks,
        "courses": sorted(courses, key=lambda c: c["id"]),
        "edges": [{"prereq": a, "course": b, "basis": basis} for a, b, basis in sorted(edges) if a in by_id and b in by_id],
    }


if __name__ == "__main__":
    k = build()
    OUT.write_text(json.dumps(k, indent=1, ensure_ascii=False))
    n_sk = sum(len(c["skills"]) for c in k["courses"])
    basis = defaultdict(int)
    for e in k["edges"]:
        basis[e["basis"]] += 1
    print(f"wrote {OUT.relative_to(ROOT)}: {len(k['modules'])} modules, {len(k['courses'])} courses, "
          f"{n_sk} skills, {len(k['edges'])} edges {dict(basis)}, tracks {[t['module_id'] for t in k['tracks']]}")
