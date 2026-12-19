"""Scrape every course page of the JKU Studienhandbuch (AI BSc + MSc) into structured, source-cited JSON.

This is the knowledge baseline: concepts and course content come from what the university publishes,
not from an LLM's memory. Every record keeps its source URL.

Reads  fixtures/jku/curriculum.json            (course tree from scripts/jku_parse.py; gives every page URL)
Caches data/jku_pages/<page_id>.html           (gitignored raw HTML; re-runs only fetch what's missing)
Writes fixtures/jku/course_pages.json          one record per course part (VL/UE/KV/...):
       {page_id, url, code, type, title, ects, level, responsible, competences, skills[{title,k,text}],
        knowledge, criteria, methods, language, subject, objectives, literature, earlier_variants}

Polite: one request per second, English pages, identifies itself. Run from the repo root:
    python scripts/jku_scrape.py            # fetch missing pages + rebuild the JSON
    python scripts/jku_scrape.py --offline  # rebuild the JSON from the cache only
"""
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "jku_pages"
OUT = ROOT / "fixtures" / "jku" / "course_pages.json"
UA = "Mozilla/5.0 (compatible; EinsteinML-study-tool; course catalogue reader)"
DELAY_S = 1.0


def page_urls() -> dict[str, dict]:
    """page_id -> {url, type, course_id, course_name, program} for every course part in the curriculum."""
    cur = json.loads((ROOT / "fixtures/jku/curriculum.json").read_text())
    out: dict[str, dict] = {}

    def walk(node, program):
        if node.get("kind") == "course":
            for part in node.get("parts") or [{"type": None, "url": node.get("url")}]:
                pid = part["url"].rstrip("/").rsplit("/", 1)[-1]
                out.setdefault(pid, {"url": part["url"], "type": part.get("type"), "course_id": node["id"],
                                     "course_name": node["name"], "program": program})
        for ch in node.get("children", []):
            walk(ch, program)

    for p in cur["programs"]:
        walk(p, p["id"])
    return out


def fetch(pid: str, url: str) -> str:
    f = CACHE / f"{pid}.html"
    if f.exists():
        return f.read_text(encoding="utf-8", errors="replace")
    req = urllib.request.Request(url + ("&" if "?" in url else "?") + "lang=en", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read().decode("utf-8", errors="replace")
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_text(body, encoding="utf-8")
    time.sleep(DELAY_S)
    return body


def _text(fragment: str) -> str:
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", fragment, flags=re.S)
    t = re.sub(r'data-info="[^"]*"', "", t)
    t = re.sub(r"<br\s*/?>|</p>|</tr>|</li>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"[ \t\r]+", " ", t)
    return re.sub(r"\n\s*", "\n", t).strip()


# Label cell -> value cell, for rows whose value is not a nested table.
ROW = re.compile(r"<strong><small>([^<]+)</small></strong></td>\s*<td[^>]*>(.*?)</td>\s*</tr>", re.S)
SKILL = re.compile(r"^(.{3,160}?)\s*\((k[1-6])\)\s*(.*)$", re.S)


def parse_skills(text: str) -> list[dict]:
    """Skills cell -> [{title, k, text}]. Three formats occur on the site:
    "Title (k4)" + text on the next line; "Title (k4) text" on one line; a plain list of titles (no level, no text)."""
    skills: list[dict] = []
    for line in (l.strip() for l in text.split("\n")):
        if not line:
            continue
        m = SKILL.match(line)
        if m:
            skills.append({"title": m.group(1).strip(" :-"), "k": m.group(2), "text": m.group(3).strip()})
            continue
        prev = skills[-1] if skills else None
        sentence = line.startswith(("Students", "They ", "The ", "This ")) or len(line) > 140 or line.endswith(".")
        if prev and sentence and (prev["k"] or prev["text"]):
            prev["text"] = (prev["text"] + " " + line).strip()
        else:
            skills.append({"title": line.strip(" :-•*"), "k": None, "text": ""})
    return skills


def parse(pid: str, meta: dict, raw: str) -> dict:
    rec: dict = {"page_id": pid, "url": meta["url"], "type": meta["type"], "course_id": meta["course_id"],
                 "course_name": meta["course_name"], "program": meta["program"]}
    head = re.search(r"\[\s*([0-9A-Z]{6,})\s*\]\s*([A-Z]{2,3})\s+([^<\n]+)", _text(raw))
    if head:
        rec["code"], rec["type"], rec["title"] = head.group(1), head.group(2), head.group(3).strip()
    fields = {}
    for label, value in ROW.findall(raw):
        if "<table" in value:
            continue
        fields.setdefault(label.strip(), _text(value))
    # The header block is a two-row table: labels in one row, values in the next.
    t = _text(raw)
    m = re.search(r"Workload\s*\n.*?Coordinating university\s*\n(.*?)\nDetailed information", t, re.S)
    if m:
        vals = [v.strip() for v in m.group(1).split("\n") if v.strip()]
        keys = ["workload", "level", "study_areas", "responsible", "hours", "university"]
        rec.update({k: v for k, v in zip(keys, vals)})
    ects = re.match(r"([0-9.,]+)\s*ECTS", rec.get("workload", ""))
    rec["ects"] = float(ects.group(1).replace(",", ".")) if ects else None

    lo = re.search(r"<small>Competences</small>(.*?)<small>Criteria for evaluation</small>", raw, re.S)
    if lo:
        block = lo.group(1)
        comp = re.search(r"</tr>\s*<tr>\s*<td colspan=\"2\">(.*?)</td>", block, re.S)
        rec["competences"] = _text(comp.group(1)) if comp else ""
        cells = re.findall(r"<td valign=\"top\">(.*?)</td>", block, re.S)
        skills_html = cells[0] if cells else ""
        rec["knowledge"] = _text(cells[1]) if len(cells) > 1 else ""
        rec["skills"] = parse_skills(_text(skills_html))
    for key, label in [("criteria", "Criteria for evaluation"), ("methods", "Methods"), ("language", "Language"),
                       ("subject", "Subject"), ("objectives", "Objectives"), ("literature", "Literature"),
                       ("prerequisites", "Prerequisites")]:
        if label in fields:
            rec[key] = fields[label]
    ev = re.search(r"Earlier variants\s*\n.*?\(from - to\)\s*\n(.*?)\n(?:On-site|Online|Hybrid|Maximum)", t, re.S)
    rec["earlier_variants"] = [v.strip() for v in ev.group(1).split("\n") if v.strip()] if ev else []
    return rec


def main(offline: bool) -> None:
    pages = page_urls()
    recs, missing = [], 0
    for n, (pid, meta) in enumerate(sorted(pages.items()), 1):
        if offline and not (CACHE / f"{pid}.html").exists():
            missing += 1
            continue
        try:
            raw = fetch(pid, meta["url"])
        except Exception as e:  # keep going; a re-run fetches what failed
            print(f"[{n}/{len(pages)}] {pid} FAILED: {e}", flush=True)
            continue
        recs.append(parse(pid, meta, raw))
        if n % 25 == 0:
            print(f"[{n}/{len(pages)}] {meta['course_name']}", flush=True)
    OUT.write_text(json.dumps(recs, indent=1, ensure_ascii=False))
    with_skills = sum(1 for r in recs if r.get("skills"))
    print(f"wrote {OUT.relative_to(ROOT)}: {len(recs)} pages, {with_skills} with skills,"
          f" {sum(len(r.get('skills', [])) for r in recs)} skills total, {missing} not cached")


if __name__ == "__main__":
    main(offline="--offline" in sys.argv)
