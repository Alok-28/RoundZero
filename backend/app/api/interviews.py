from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.auth import current_user_id
from app.schemas.coding import CodingSubmit
from app.schemas.interview import InterviewCreate, InterviewList, InterviewView, TurnSubmit
from app.services.coding import submit_coding
from app.services.interviews import (
    create_interview,
    delete_interview,
    finish_interview,
    get_interview,
    list_interviews,
    start_interview,
    submit_turn,
)

router = APIRouter(prefix="/interviews", tags=["interviews"])


@router.post("", response_model=InterviewView, status_code=201)
def create(payload: InterviewCreate, user_id: UUID = Depends(current_user_id)) -> InterviewView:
    return create_interview(payload, user_id)


@router.get("", response_model=InterviewList)
def list_own(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user_id: UUID = Depends(current_user_id),
) -> InterviewList:
    return list_interviews(user_id, limit, offset)


@router.get("/{session_id}", response_model=InterviewView)
def get_one(session_id: UUID, user_id: UUID = Depends(current_user_id)) -> InterviewView:
    return get_interview(session_id, user_id)


@router.post("/{session_id}/start", response_model=InterviewView)
def start(session_id: UUID, user_id: UUID = Depends(current_user_id)) -> InterviewView:
    return start_interview(session_id, user_id)


@router.post("/{session_id}/turns", response_model=InterviewView)
def answer(session_id: UUID, payload: TurnSubmit, user_id: UUID = Depends(current_user_id)) -> InterviewView:
    return submit_turn(session_id, user_id, payload)


@router.post("/{session_id}/finish", response_model=InterviewView)
def finish(session_id: UUID, user_id: UUID = Depends(current_user_id)) -> InterviewView:
    return finish_interview(session_id, user_id)


@router.delete("/{session_id}", status_code=204)
def delete(session_id: UUID, user_id: UUID = Depends(current_user_id)) -> None:
    delete_interview(session_id, user_id)


@router.post("/{session_id}/coding-submissions", response_model=InterviewView)
def submit_code(session_id: UUID, payload: CodingSubmit, user_id: UUID = Depends(current_user_id)) -> InterviewView:
    return submit_coding(session_id, user_id, payload)
