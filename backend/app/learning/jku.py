"""Read-only access to the JKU Studienhandbuch knowledge baseline (fixtures/jku/knowledge.json). Owner: B.

Built by scripts/jku_scrape.py + scripts/jku_knowledge.py from the published course pages: every course,
skill and track here comes from studienhandbuch.jku.at, nothing from an LLM's memory.
"""
import json
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).resolve().parents[3] / "fixtures" / "jku" / "knowledge.json"


@lru_cache(maxsize=1)
def knowledge() -> dict:
    if not PATH.exists():
        return {"modules": [], "tracks": [], "courses": [], "edges": [], "source": {}}
    return json.loads(PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def courses() -> dict[str, dict]:
    return {c["id"]: c for c in knowledge()["courses"]}


@lru_cache(maxsize=1)
def modules() -> dict[str, dict]:
    return {m["id"]: m for m in knowledge()["modules"]}


def course(course_id: str) -> dict | None:
    return courses().get(course_id)


def module_courses(module_id: str) -> list[dict]:
    """Courses directly in a module or in any of its sub-modules."""
    return [c for c in knowledge()["courses"] if c["module_id"] == module_id or c["module_id"].startswith(module_id + "/")]


def year(course_id: str) -> int:
    """Curriculum year 1..3 (B) / 4..5 (M), from the course page's level; 0 if unknown."""
    lv = (course(course_id) or {}).get("level") or ""
    if len(lv) == 2 and lv[1].isdigit():
        return int(lv[1]) + (3 if lv[0] == "M" else 0)
    return 4 if lv == "M" else 0  # "M" without a year: master level


def brief(course_id: str) -> str:
    """The published description of a course, for grounding prompts: competences plus learning outcomes."""
    c = course(course_id)
    if not c:
        return ""
    skills = "\n".join(f"- {s['title']}{' (' + s['k'] + ')' if s['k'] else ''}: {s['text']}" for s in c["skills"][:12])
    return f"Course: {c['name']}\nCompetences: {c['competences']}\nLearning outcomes:\n{skills}"[:6000]


def related(course_id: str) -> list[str]:
    """Course ids a judge may name as missing: same module, plus the same program's compulsory modules."""
    c = course(course_id)
    if not c:
        return []
    electives = ("/area-of-specialization/", "/elective-tracks/")
    return [x["id"] for x in knowledge()["courses"] if x["module_id"] == c["module_id"]
            or (x["program"] == c["program"] and not any(e in x["module_id"] for e in electives))]
