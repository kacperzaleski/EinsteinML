"""Owner: A."""
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.knowledge import graph, ingest
from app.shared import llm, store
from app.shared.schemas import Assignment, Course, Graph, GraphView

router = APIRouter(tags=["knowledge"])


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
