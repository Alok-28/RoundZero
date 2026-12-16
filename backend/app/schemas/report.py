from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class EvaluationOutput(BaseModel):
    accuracy: int | None = Field(ge=0, le=5)
    relevance: int | None = Field(ge=0, le=5)
    completeness: int | None = Field(ge=0, le=5)
    clarity: int | None = Field(ge=0, le=5)
    star: int | None = Field(ge=0, le=5)
    specificity: int | None = Field(ge=0, le=5)
    evidence_quotes: list[str] = Field(default_factory=list, max_length=3)
    missing_concepts: list[str] = Field(default_factory=list, max_length=6)
    strengths: list[str] = Field(default_factory=list, max_length=6)
    feedback: str = Field(min_length=10, max_length=1600)
    suggested_answer: str = Field(min_length=10, max_length=1600)
    source_ids: list[UUID] = Field(default_factory=list, max_length=6)
    uncertainty: str | None = Field(default=None, max_length=500)


class SourceView(BaseModel):
    id: UUID
    title: str
    url: str


class CodingSummary(BaseModel):
    problem_title: str
    language: str
    code: str
    passed: int
    total: int
    hints_used: int
    optimal_time: str | None
    optimal_space: str | None


class QuestionReport(BaseModel):
    turn_id: UUID
    sequence: int
    question: str
    topic: str
    score: float | None
    scores: dict[str, int | None]
    evidence_quotes: list[str]
    strengths: list[str]
    missing_concepts: list[str]
    feedback: str
    suggested_answer: str
    sources: list[SourceView]
    uncertainty: str | None
    coding: CodingSummary | None = None


class ReportView(BaseModel):
    session_id: UUID
    status: Literal["pending", "ready", "failed"]
    overall_score: float | None
    sample_count: int
    summary: str
    questions: list[QuestionReport]
