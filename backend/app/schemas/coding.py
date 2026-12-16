from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["value", "tree", "linked_list", "linked_lists"]


class Param(BaseModel):
    name: str
    type: str
    kind: Kind = "value"


class CodingTest(BaseModel):
    args: list[Any]
    expected: Any
    hidden: bool


class Complexity(BaseModel):
    time: str
    space: str


class Problem(BaseModel):
    """A bank problem as served to the coding room. Tests are included because code runs in the
    candidate's browser; hidden tests are only hidden in the interface (this is practice, not proctoring)."""

    id: str
    title: str
    topic: str
    difficulty: Literal["easy", "medium", "hard"]
    function: str
    params: list[Param]
    returns: Param
    compare: Literal["exact", "sorted", "sorted_nested", "float"]
    tags: list[str]
    statement: str
    constraints: list[str]
    hints: list[str]
    complexity: Complexity
    tests: list[CodingTest]


class CaseResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    index: int = Field(ge=0, le=100)
    passed: bool
    error: str | None = Field(default=None, max_length=500)


class RunResults(BaseModel):
    model_config = ConfigDict(extra="forbid")

    passed: int = Field(ge=0, le=100)
    total: int = Field(ge=1, le=100)
    cases: list[CaseResult] = Field(max_length=100)


class CodingSubmit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_turn_id: UUID
    expected_version: int = Field(ge=0)
    language: Literal["python", "javascript"]
    code: str = Field(min_length=1, max_length=20000)
    approach: str = Field(default="", max_length=2000)
    complexity_answer: str = Field(default="", max_length=1000)
    hints_used: int = Field(default=0, ge=0, le=3)
    results: RunResults


class CodingReviewOutput(BaseModel):
    """What the model returns when reviewing a coding answer."""

    efficiency: int | None = Field(default=None, ge=0, le=5)
    code_quality: int | None = Field(default=None, ge=0, le=5)
    communication: int | None = Field(default=None, ge=0, le=5)
    evidence_quotes: list[str] = Field(default_factory=list, max_length=3)
    strengths: list[str] = Field(default_factory=list, max_length=6)
    missing_concepts: list[str] = Field(default_factory=list, max_length=6)
    feedback: str = Field(min_length=10, max_length=1600)
    suggested_answer: str = Field(min_length=10, max_length=1600)
    uncertainty: str | None = Field(default=None, max_length=500)
