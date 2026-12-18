"""Study profile endpoints (bachelor | master). Owner: B (second agent)."""
from fastapi import APIRouter

from app.shared import study
from app.shared.schemas import StudyProfile

router = APIRouter(tags=["study"])


@router.get("/study-profile", response_model=StudyProfile)
def get_profile():
    return study.get()


@router.put("/study-profile", response_model=StudyProfile)
def put_profile(p: StudyProfile):
    return study.save(p)
