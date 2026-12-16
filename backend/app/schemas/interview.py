from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.coding import Problem


class InterviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str = Field(min_length=2, max_length=120)
    mode: Literal["technical", "hr", "resume", "coding"]
    difficulty: Literal["easy", "medium", "hard", "adaptive"]
    duration_seconds: Literal[300, 900, 1800]
    resume_id: UUID | None = None
    jd_id: UUID | None = None
    allow_cloud_processing: bool = False


class TurnSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_turn_id: UUID
    expected_version: int = Field(ge=0)
    answer: str = Field(min_length=1, max_length=4000)


class TurnView(BaseModel):
    id: UUID
    sequence: int
    question: str
    answer: str | None
    topic: str
    difficulty: str
    asked_at: datetime
    answered_at: datetime | None
    problem: Problem | None = None
    submission: dict | None = None


class InterviewView(BaseModel):
    id: UUID
    role: str
    mode: str
    difficulty: str
    duration_seconds: int
    question_budget: int = 1
    status: str
    version: int
    created_at: datetime
    started_at: datetime | None
    ended_at: datetime | None
    allow_cloud_processing: bool = False
    turns: list[TurnView]


class InterviewList(BaseModel):
    items: list[InterviewView]
    total: int
    limit: int
    offset: int
