"""Turn a syllabus / course page / PDF into a Course mapped onto the ontology. Owner: A.

TODO(A): real scraping of the uni portal (likely behind SSO; keep PDF/text upload as the fallback).
"""
import io

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

from app.knowledge.graph import get_graph
from app.shared import llm
from app.shared.schemas import Course


def text_from_url(url: str) -> str:
    r = httpx.get(url, follow_redirects=True, timeout=20)
    r.raise_for_status()
    if "pdf" in r.headers.get("content-type", ""):
        return text_from_pdf(r.content)
    return BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)


def text_from_pdf(data: bytes) -> str:
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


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
