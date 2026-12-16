import json
import re
from datetime import datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

from app.core.auth import current_user_id
from app.core.config import get_settings

router = APIRouter(prefix="/jobs", tags=["jobs"])


class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=20, max_length=20000)


class JobResult(BaseModel):
    id: UUID
    title: str
    requirements: list[str]


class JobItem(BaseModel):
    id: UUID
    title: str
    created_at: datetime


class JobList(BaseModel):
    items: list[JobItem]


@router.get("", response_model=JobList)
def list_jobs(user_id: UUID = Depends(current_user_id)) -> JobList:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as db:
            rows = db.execute(
                text("SELECT id,title,created_at FROM job_descriptions WHERE user_id=:user_id ORDER BY created_at DESC LIMIT 100"),
                {"user_id": user_id},
            ).mappings().all()
    finally:
        engine.dispose()
    return JobList(items=[JobItem.model_validate(dict(row)) for row in rows])


@router.post("", response_model=JobResult, status_code=201)
def create_job(payload: JobCreate, user_id: UUID = Depends(current_user_id)) -> JobResult:
    requirements = [line.strip(" -•\t")[:300] for line in payload.text.splitlines() if re.search(r"\b(required|experience|knowledge|skill|proficient)\b", line, re.I)][:20]
    job_id = uuid4()
    engine = create_engine(get_settings().database_url)
    try:
        with engine.begin() as db:
            db.execute(text("INSERT INTO profiles (id) VALUES (:id) ON CONFLICT DO NOTHING"), {"id": user_id})
            db.execute(text("INSERT INTO job_descriptions (id,user_id,title,text,requirements) VALUES (:id,:user_id,:title,:text,CAST(:requirements AS JSONB))"), {"id": job_id, "user_id": user_id, "title": payload.title, "text": payload.text, "requirements": json.dumps(requirements)})
    finally:
        engine.dispose()
    return JobResult(id=job_id, title=payload.title, requirements=requirements)


@router.delete("/{job_id}", status_code=204)
def delete_job(job_id: UUID, delete_linked_interviews: bool = False,
               user_id: UUID = Depends(current_user_id)) -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.begin() as db:
            owned = db.execute(
                text("SELECT id FROM job_descriptions WHERE id=:id AND user_id=:user_id FOR UPDATE"),
                {"id": job_id, "user_id": user_id},
            ).first()
            if owned is None:
                raise HTTPException(status_code=404, detail="Job description not found")
            if delete_linked_interviews:
                db.execute(
                    text("DELETE FROM interview_sessions WHERE jd_id=:id AND user_id=:user_id"),
                    {"id": job_id, "user_id": user_id},
                )
            else:
                db.execute(
                    text("""UPDATE interview_sessions SET
                        status=CASE WHEN started_at IS NULL THEN 'created' ELSE 'active' END,
                        processing_token=NULL,processing_started_at=NULL
                        WHERE jd_id=:id AND user_id=:user_id AND status='processing'"""),
                    {"id": job_id, "user_id": user_id},
                )
                db.execute(
                    text("""UPDATE workflow_checkpoints SET
                        state=jsonb_set(state,'{candidate_context}',to_jsonb(CAST('' AS text)),true),
                        updated_at=now() WHERE session_id IN
                        (SELECT id FROM interview_sessions WHERE jd_id=:id AND user_id=:user_id)"""),
                    {"id": job_id, "user_id": user_id},
                )
            db.execute(
                text("DELETE FROM job_descriptions WHERE id=:id AND user_id=:user_id"),
                {"id": job_id, "user_id": user_id},
            )
    finally:
        engine.dispose()
