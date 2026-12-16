import json
import re
from datetime import datetime
from uuid import UUID, uuid4

import pymupdf as fitz
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text

from app.core.auth import current_user_id
from app.core.config import get_settings

router = APIRouter(prefix="/resumes", tags=["resumes"])
SKILLS = ("python", "javascript", "typescript", "react", "sql", "postgresql", "java", "docker", "fastapi", "machine learning")


class Analysis(BaseModel):
    resume_id: UUID
    skills: list[str]
    projects: list[str]
    experience: list[str]
    model_version: str = "rules-v1"


class AnalysisEdit(BaseModel):
    skills: list[str] = Field(max_length=100)
    projects: list[str] = Field(max_length=50)
    experience: list[str] = Field(max_length=50)


class ResumeItem(BaseModel):
    id: UUID
    filename: str
    status: str
    created_at: datetime


class ResumeList(BaseModel):
    items: list[ResumeItem]


@router.get("", response_model=ResumeList)
def list_resumes(user_id: UUID = Depends(current_user_id)) -> ResumeList:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as db:
            rows = db.execute(
                text("SELECT id,filename,status,created_at FROM resumes WHERE user_id=:user_id ORDER BY created_at DESC LIMIT 100"),
                {"user_id": user_id},
            ).mappings().all()
    finally:
        engine.dispose()
    return ResumeList(items=[ResumeItem.model_validate(dict(row)) for row in rows])


def extract_pdf(content: bytes) -> tuple[list[str], list[str], list[str]]:
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="Invalid PDF")
    try:
        with fitz.open(stream=content, filetype="pdf") as doc:
            if doc.is_encrypted or doc.page_count > 30:
                raise HTTPException(status_code=422, detail="Encrypted or oversized PDF")
            body = "\n".join(page.get_text() for page in doc)
    except (fitz.FileDataError, fitz.EmptyFileError) as exc:
        raise HTTPException(status_code=422, detail="Unreadable PDF") from exc
    if len(body.strip()) < 20:
        raise HTTPException(status_code=422, detail="No selectable text found")
    lines = [line.strip()[:300] for line in body.splitlines() if line.strip()]
    skills = [skill for skill in SKILLS if re.search(rf"\b{re.escape(skill)}\b", body, re.I)]
    projects = [line for line in lines if "project" in line.lower()][:10]
    experience = [line for line in lines if "experience" in line.lower() or "intern" in line.lower()][:10]
    return skills, projects, experience


def fetch_owned(resume_id: UUID, user_id: UUID) -> Analysis:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as db:
            row = db.execute(text("SELECT a.resume_id, a.skills, a.projects, a.experience, a.model_version FROM resume_analysis a JOIN resumes r ON r.id=a.resume_id WHERE r.id=:id AND r.user_id=:user_id"), {"id": resume_id, "user_id": user_id}).mappings().first()
    finally:
        engine.dispose()
    if row is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    return Analysis.model_validate(dict(row))


@router.post("", response_model=Analysis, status_code=201)
async def upload(file: UploadFile = File(), user_id: UUID = Depends(current_user_id)) -> Analysis:
    if file.content_type != "application/pdf" or not file.filename or len(file.filename) > 255:
        raise HTTPException(status_code=422, detail="PDF required")
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="PDF exceeds 5 MB")
    skills, projects, experience = extract_pdf(content)
    resume_id = uuid4()
    engine = create_engine(get_settings().database_url)
    try:
        with engine.begin() as db:
            db.execute(text("INSERT INTO profiles (id) VALUES (:id) ON CONFLICT DO NOTHING"), {"id": user_id})
            db.execute(text("INSERT INTO resumes (id,user_id,filename,status) VALUES (:id,:user_id,:filename,'ready')"), {"id": resume_id, "user_id": user_id, "filename": file.filename})
            db.execute(text("INSERT INTO resume_analysis (resume_id,skills,projects,experience,model_version) VALUES (:id,CAST(:skills AS JSONB),CAST(:projects AS JSONB),CAST(:experience AS JSONB),'rules-v1')"), {"id": resume_id, "skills": json.dumps(skills), "projects": json.dumps(projects), "experience": json.dumps(experience)})
    finally:
        engine.dispose()
    return Analysis(resume_id=resume_id, skills=skills, projects=projects, experience=experience)


@router.get("/{resume_id}/analysis", response_model=Analysis)
def get_analysis(resume_id: UUID, user_id: UUID = Depends(current_user_id)) -> Analysis:
    return fetch_owned(resume_id, user_id)


@router.patch("/{resume_id}/analysis", response_model=Analysis)
def edit_analysis(resume_id: UUID, payload: AnalysisEdit, user_id: UUID = Depends(current_user_id)) -> Analysis:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.begin() as db:
            result = db.execute(text("UPDATE resume_analysis SET skills=CAST(:skills AS JSONB), projects=CAST(:projects AS JSONB), experience=CAST(:experience AS JSONB) WHERE resume_id IN (SELECT id FROM resumes WHERE id=:id AND user_id=:user_id)"), {"id": resume_id, "user_id": user_id, "skills": json.dumps(payload.skills), "projects": json.dumps(payload.projects), "experience": json.dumps(payload.experience)})
            if result.rowcount == 0:
                raise HTTPException(status_code=404, detail="Resume not found")
    finally:
        engine.dispose()
    return fetch_owned(resume_id, user_id)


@router.delete("/{resume_id}", status_code=204)
def delete_resume(resume_id: UUID, delete_linked_interviews: bool = False,
                  user_id: UUID = Depends(current_user_id)) -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.begin() as db:
            owned = db.execute(
                text("SELECT id FROM resumes WHERE id=:id AND user_id=:user_id FOR UPDATE"),
                {"id": resume_id, "user_id": user_id},
            ).first()
            if owned is None:
                raise HTTPException(status_code=404, detail="Resume not found")
            if delete_linked_interviews:
                db.execute(
                    text("DELETE FROM interview_sessions WHERE resume_id=:id AND user_id=:user_id"),
                    {"id": resume_id, "user_id": user_id},
                )
            else:
                db.execute(
                    text("""UPDATE interview_sessions SET
                        status=CASE WHEN started_at IS NULL THEN 'created' ELSE 'active' END,
                        processing_token=NULL,processing_started_at=NULL
                        WHERE resume_id=:id AND user_id=:user_id AND status='processing'"""),
                    {"id": resume_id, "user_id": user_id},
                )
            db.execute(
                text("""UPDATE workflow_checkpoints SET
                    state=jsonb_set(state,'{candidate_context}',to_jsonb(CAST('' AS text)),true),
                    updated_at=now()
                    WHERE session_id IN (
                        SELECT id FROM interview_sessions WHERE resume_id=:id AND user_id=:user_id
                    )"""),
                {"id": resume_id, "user_id": user_id},
            )
            result = db.execute(text("DELETE FROM resumes WHERE id=:id AND user_id=:user_id"), {"id": resume_id, "user_id": user_id})
            if result.rowcount == 0:
                raise HTTPException(status_code=409, detail="Resume changed during deletion")
    finally:
        engine.dispose()
