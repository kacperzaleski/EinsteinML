"""Turn a syllabus / course page / PDF into a Course mapped onto the ontology. Owner: A.

Public pages: prefer Olostep (OLOSTEP_API_KEY) for JS-rendered handbooks.
SSO portals: fall back to PDF/text upload.
"""
import io
import re
import zipfile
from datetime import date, datetime
from pathlib import PurePosixPath
from xml.etree import ElementTree

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

from app.knowledge import olostep
from app.knowledge.graph import get_courses, get_graph
from app.shared import llm
from app.shared.schemas import Assignment, Course


def text_from_url(url: str) -> str:
    if olostep.available():
        try:
            return olostep.scrape_text(url, wait_ms=1500)
        except olostep.OlostepError:
            pass  # fall through to plain HTTP
    r = httpx.get(url, follow_redirects=True, timeout=20)
    r.raise_for_status()
    if "pdf" in r.headers.get("content-type", ""):
        return text_from_pdf(r.content)
    return BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)


def text_from_pdf(data: bytes) -> str:
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


def text_from_upload(filename: str, data: bytes) -> str:
    """Extract text from a syllabus file or a Moodle .mbz backup, without saving it."""
    suffix = PurePosixPath(filename.lower()).suffix
    if suffix == ".pdf":
        return text_from_pdf(data)
    if suffix in (".mbz", ".zip"):
        parts: list[str] = []
        total = 0
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                for info in archive.infolist():
                    path = PurePosixPath(info.filename.lower())
                    path_parts = set(path.parts)
                    allowed = path.name == "moodle_backup.xml" or bool(path_parts & {"course", "sections", "activities"})
                    private = bool(path_parts & {"user", "users", "grades", "logs", "submissions", "groups", "roles", "files"})
                    if not path.name.endswith(".xml") or not allowed or private:
                        continue
                    total += info.file_size
                    if total > 10_000_000:
                        raise ValueError("Moodle export is too large to inspect (10 MB of course XML maximum).")
                    raw = archive.read(info)
                    try:
                        root = ElementTree.fromstring(raw)
                        text = "\n".join(
                            f"{node.tag.rsplit('}', 1)[-1]}: {node.text.strip()}"
                            for node in root.iter()
                            if len(node) == 0 and node.text and node.text.strip()
                        )
                    except ElementTree.ParseError:
                        text = BeautifulSoup(raw, "html.parser").get_text("\n", strip=True)
                    if text:
                        parts.append(f"[{info.filename}]\n{text}")
        except zipfile.BadZipFile as e:
            raise ValueError("That Moodle export is not a valid .mbz/zip file.") from e
        if not parts:
            raise ValueError("No course XML was found in that Moodle export.")
        return "\n".join(parts)
    raw_text = data.decode("utf-8-sig", errors="replace")
    if suffix in (".html", ".htm"):
        return BeautifulSoup(raw_text, "html.parser").get_text("\n", strip=True)
    return raw_text


_DUE_DATE = re.compile(r"(?<!\d)(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[./]\d{1,2}[./]\d{2,4})(?!\d)")
_ASSIGNMENT_WORD = re.compile(r"\b(assignment|homework|exercise|project|exam|quiz|submission|abgabe|übung)\b", re.I)


def _due_date(line: str) -> date | None:
    match = _DUE_DATE.search(line)
    if match:
        raw = match.group(1)
        formats = ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y", "%d/%m/%Y", "%d/%m/%y")
        for fmt in formats:
            try:
                return datetime.strptime(raw, fmt).date()
            except ValueError:
                continue
    if re.search(r"due|deadline", line, re.I):
        timestamp = re.search(r"(?<!\d)(\d{9,11})(?!\d)", line)
        if timestamp:
            try:
                candidate = datetime.fromtimestamp(int(timestamp.group(1))).date()
                if 2020 <= candidate.year <= 2100:
                    return candidate
            except (OverflowError, OSError, ValueError):
                pass
    return None


def _matched_concepts(text: str) -> list[str]:
    lowered = text.lower()
    matches = []
    for concept in get_graph().concepts:
        terms = {concept.id.replace("-", " ").lower(), concept.name.lower()}
        if any(term and re.search(rf"(?<!\w){re.escape(term)}(?!\w)", lowered) for term in terms):
            matches.append(concept.id)
    return matches


def extract_course_offline(text: str, semester: str, source_url: str | None = None) -> Course:
    """Heuristic draft for preview when no LLM key is configured; the user reviews it before import."""
    lines = [line.strip(" \t-*•") for line in text.splitlines()
             if line.strip() and not (line.strip().startswith("[") and line.strip().endswith("]"))]
    title = next((re.sub(r"^[A-Za-z_]+:\s*", "", line)[:120] for line in lines
                  if 3 <= len(line) <= 140 and not _ASSIGNMENT_WORD.search(line)),
                 "Imported course")
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:48] or "imported-course"
    course_id = slug
    existing_ids = {c.id for c in get_courses()}
    suffix = 2
    while course_id in existing_ids:
        course_id = f"{slug}-{suffix}"
        suffix += 1
    course_concepts = _matched_concepts(text)
    assignments: list[Assignment] = []
    seen: set[str] = set()
    for line in lines:
        if not _ASSIGNMENT_WORD.search(line):
            continue
        assignment_title = re.sub(r"^[A-Za-z_]+:\s*", "", _DUE_DATE.sub("", line)).strip(" :–—-")[:140]
        if not assignment_title or assignment_title.lower() in seen:
            continue
        seen.add(assignment_title.lower())
        assignments.append(Assignment(
            id=f"{course_id}-a{len(assignments) + 1}", course_id=course_id,
            title=assignment_title, description=line[:1000], concept_ids=_matched_concepts(line),
            due=_due_date(line),
        ))
    description = " ".join(lines[:4])[:1200]
    return Course(id=course_id, title=title, semester=semester, description=description,
                  concept_ids=course_concepts, assignments=assignments, source_url=source_url)


def extract_course(text: str, semester: str, source_url: str | None = None) -> Course:
    graph = get_graph()
    ids = ", ".join(c.id for c in graph.concepts)
    course = llm.structured(
        system=(
            "You turn university course material into structured data. "
            "Map topics ONLY onto these existing concept ids, never invent new ones: " + ids
        ),
        prompt=f"Semester: {semester}\n\nCourse material:\n{text[:150_000]}",
        schema=Course,
    )
    known = {c.id for c in graph.concepts}
    course.concept_ids = [c for c in course.concept_ids if c in known]
    for a in course.assignments:
        a.course_id = course.id
        a.concept_ids = [c for c in a.concept_ids if c in known]
    course.source_url = source_url
    return course
