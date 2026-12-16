from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.auth import current_user_id
from app.schemas.progress import ProgressView, StudyPlanView
from app.services.progress import get_coach_plan, get_progress

router = APIRouter(tags=["progress"])


@router.get("/progress", response_model=ProgressView)
def progress(user_id: UUID = Depends(current_user_id)) -> ProgressView:
    return get_progress(user_id)


@router.get("/coach/plan", response_model=StudyPlanView)
def coach_plan(user_id: UUID = Depends(current_user_id)) -> StudyPlanView:
    return get_coach_plan(user_id)
