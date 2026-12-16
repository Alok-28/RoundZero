from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_text: str = Field(min_length=10, max_length=1000)
    topic: str = Field(min_length=1, max_length=100)
    difficulty: Literal["easy", "medium", "hard"]
    expected_concepts: list[str] = Field(min_length=1, max_length=12)
    follow_up_reason: str | None = Field(default=None, max_length=300)


class QuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str = Field(min_length=1, max_length=120)
    mode: Literal["technical", "hr", "resume"]
    difficulty: Literal["easy", "medium", "hard"]
    candidate_context: str = Field(default="", max_length=8000)
    previous_questions: list[str] = Field(default_factory=list, max_length=30)
    last_answer: str | None = Field(default=None, max_length=4000)
    topic_hint: str | None = Field(default=None, max_length=100)
    follow_up_instruction: str | None = Field(default=None, max_length=300)
    allow_cloud_processing: bool = False
