from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class SkillPoint(BaseModel):
    session_id: UUID
    score: float
    sample_count: int
    created_at: datetime


class SkillSummary(BaseModel):
    skill: str
    average_score: float
    sample_count: int
    history: list[SkillPoint]


class RecurringGap(BaseModel):
    concept: str
    session_count: int


class ProgressView(BaseModel):
    overall_average: float | None
    assessed_answers: int
    skills: list[SkillSummary]
    recurring_gaps: list[RecurringGap]


class StudyTask(BaseModel):
    skill: str
    concept: str
    action: str
    source_title: str | None = None
    source_url: str | None = None


class StudyPlanView(BaseModel):
    status: Literal["empty", "ready"]
    session_id: UUID | None = None
    created_at: datetime | None = None
    assessed_answers: int = 0
    recommendation: str
    tasks: list[StudyTask]
