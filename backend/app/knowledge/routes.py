"""Owner: A."""
import logging

import httpx
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pypdf.errors import PdfReadError

from app.knowledge import graph, ingest
from app.shared import llm, store
from app.shared.schemas import Assignment, Course, Graph, GraphView

router = APIRouter(tags=["knowledge"])
log = logging.getLogger(__name__)


@router.get("/courses", response_model=list[Course])
def list_courses():
    return graph.get_courses()


@router.get("/assignments/{assignment_id}", response_model=Assignment)
def get_assignment(assignment_id: str):
    for c in graph.get_courses():
        for a in c.assignments:
            if a.id == assignment_id:
                return a
    raise HTTPException(404, "assignment not found")


@router.get("/graph", response_model=Graph)
def get_graph():
    return graph.get_graph()


@router.get("/graph/view", response_model=GraphView)
def graph_view():
    return graph.view()


@router.post("/ingest", response_model=Course)
async def ingest_course(semester: str = Form(...), url: str | None = Form(None),
                        file: UploadFile | None = File(None)):
    if not url and not file:
        raise HTTPException(400, "give url or file")
    text = ingest.text_from_url(url) if url else (
        ingest.text_from_pdf(await file.read()) if file.filename.endswith(".pdf") else (await file.read()).decode()
    )
    try:
        course = ingest.extract_course(text, semester, url)
    except llm.LLMUnavailable as e:
        raise HTTPException(503, str(e))
    courses = [c for c in graph.get_courses() if c.id != course.id] + [course]
    store.save("courses", courses)
    return course


@router.post("/ingest/preview", response_model=Course)
async def preview_course(semester: str = Form(...), url: str | None = Form(None),
                         file: UploadFile | None = File(None)):
    """Extract a reviewable course draft without saving it."""
    if not url and not file:
        raise HTTPException(400, "upload a syllabus/course file or provide a public course URL")
    try:
        if url:
            text = ingest.text_from_url(url)
        else:
            data = await file.read()
            if len(data) > 25_000_000:
                raise ValueError("File is too large (25 MB maximum).")
            text = ingest.text_from_upload(file.filename or "course.txt", data)
    except (httpx.HTTPError, PdfReadError, ValueError, OSError) as e:
        raise HTTPException(400, str(e)) from e
    if not text.strip():
        raise HTTPException(400, "No readable course text was found in that file.")
    try:
        course = ingest.extract_course(text, semester, url)
    except Exception as e:
        log.info("LLM course extraction unavailable; creating an editable offline draft (%s)", e)
        course = ingest.extract_course_offline(text, semester, url)
    existing = graph.get_courses()
    used_course_ids = {item.id for item in existing}
    base_id = course.id.strip() or "imported-course"
    course.id = base_id
    suffix = 2
    while course.id in used_course_ids:
        course.id = f"{base_id}-{suffix}"
        suffix += 1
    used_assignment_ids = {assignment.id for item in existing for assignment in item.assignments}
    for index, assignment in enumerate(course.assignments, start=1):
        assignment.course_id = course.id
        if not assignment.id or assignment.id in used_assignment_ids:
            assignment.id = f"{course.id}-assignment-{index}"
        used_assignment_ids.add(assignment.id)
    return course


@router.post("/ingest/confirm", response_model=Course)
def confirm_course(course: Course):
    """Save the user's reviewed course draft and its confirmed concept mappings."""
    if not course.title.strip() or not course.semester.strip():
        raise HTTPException(422, "course title and semester are required")
    known = {c.id for c in graph.get_graph().concepts}
    course.concept_ids = list(dict.fromkeys(cid for cid in course.concept_ids if cid in known))
    for assignment in course.assignments:
        assignment.course_id = course.id
        assignment.concept_ids = list(dict.fromkeys(cid for cid in assignment.concept_ids if cid in known))
    courses = [c for c in graph.get_courses() if c.id != course.id] + [course]
    store.save("courses", courses)
    return course
