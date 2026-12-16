from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_text: str = Field(min_length=10, max_length=1000)
    topic: str = Field(min_length=1, max_length=100)
    difficulty: Literal["easy", "medium", "hard"]
    expected_concepts: list[str] = Field(min_length=1, max_length=12)
    follow_up_reason: str | None = Field(default=None, max_length=300)


class QuestionDraft(BaseModel):
    """What a model is asked to return. Deliberately lenient: small cloud and local models vary
    casing, send concepts as one string or omit optional fields. `to_question` makes it strict."""

    model_config = ConfigDict(extra="ignore")

    question_text: str = Field(min_length=10)
    topic: str | None = None
    difficulty: str | None = None
    expected_concepts: list[str] | str | None = None
    follow_up_reason: str | None = None

    def to_question(self, difficulty: Literal["easy", "medium", "hard"]) -> "Question":
        """The workflow decides difficulty; topic and concepts get safe fallbacks; lengths are capped."""
        topic = (self.topic or "").strip()[:100] or "General"
        concepts = self.expected_concepts or []
        if isinstance(concepts, str):
            concepts = [part for part in (item.strip() for item in concepts.replace(";", ",").split(",")) if part]
        concepts = [str(item).strip()[:120] for item in concepts if str(item).strip()][:12] or [topic]
        reason = (self.follow_up_reason or "").strip()[:300] or None
        return Question(question_text=self.question_text.strip()[:1000], topic=topic, difficulty=difficulty,
                        expected_concepts=concepts, follow_up_reason=reason)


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
