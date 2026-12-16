"""END-TO-END TEST SERVER: the real API and PostgreSQL with MOCKED auth, questions and scoring.

Used only by the Playwright journey in frontend/e2e. Models are replaced by deterministic,
clearly labelled stand-ins so the browser test checks the product flow, not model quality.
Real model paths are covered by the opt-in integration tests and scripts/benchmark.

Guards: refuses to import unless ROUNDZERO_E2E_MODE=1, and refuses a non-local database.
Auth: `Authorization: Bearer e2e-<uuid>` is accepted as user <uuid>.
"""

import os
from uuid import UUID

from fastapi import Header, HTTPException
from sqlalchemy.engine import make_url

from app.core.config import get_settings

LOCAL_DB_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}
MOCK_MODEL = "mock-e2e-only"


def _guard() -> None:
    if os.getenv("ROUNDZERO_E2E_MODE") != "1":
        raise SystemExit("e2e_app is for end-to-end tests only; set ROUNDZERO_E2E_MODE=1")
    host = make_url(get_settings().database_url).host or "localhost"
    if host not in LOCAL_DB_HOSTS:
        raise SystemExit(f"Refusing to run end-to-end tests against non-local database host {host!r}")


_guard()

from app.core.auth import current_user_id  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas.question import Question, QuestionRequest  # noqa: E402
from app.schemas.report import EvaluationOutput  # noqa: E402
from app.services import interviews as interview_service  # noqa: E402
from app.services import reports as report_service  # noqa: E402
from app.services.evaluation import EvaluatedAnswer, coding_score  # noqa: E402
from app.services.questions import QuestionResult  # noqa: E402

QUESTIONS = [
    ("Your resume mentions PostgreSQL. How would you find why a query became slow?", ["query plan", "indexes"]),
    ("Which index would you add for that query, and what does it cost on writes?", ["composite index", "write overhead"]),
    ("How would you prove the change helped in production?", ["baseline", "metrics"]),
]


def e2e_user(authorization: str | None = Header(default=None)) -> UUID:
    if not authorization or not authorization.startswith("Bearer e2e-"):
        raise HTTPException(status_code=401, detail="Invalid session")
    try:
        return UUID(authorization.removeprefix("Bearer e2e-"))
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid session") from exc


def mock_generate(request: QuestionRequest, settings: object) -> QuestionResult:
    text, concepts = QUESTIONS[min(len(request.previous_questions), len(QUESTIONS) - 1)]
    question = Question(question_text=text, topic="SQL", difficulty=request.difficulty, expected_concepts=concepts)
    return QuestionResult(question, MOCK_MODEL, None, None)


def mock_evaluate(mode: str, question: str, answer: str, expected_concepts: list[str], sources: list, allow_cloud: bool) -> EvaluatedAnswer:
    quote = answer.split(".")[0][:80]
    output = EvaluationOutput(
        accuracy=None, relevance=4, completeness=3, clarity=4, star=None, specificity=None,
        evidence_quotes=[quote], strengths=["Starts from evidence"], missing_concepts=["write overhead"],
        feedback="Good use of evidence; also explain the cost of the change.",
        suggested_answer="Compare EXPLAIN ANALYZE before and after, then weigh the index's write cost.",
        source_ids=[], uncertainty="Mocked evaluator for end-to-end tests.",
    )
    return EvaluatedAnswer(output, MOCK_MODEL, 76.7, {"accuracy": None, "relevance": 4, "completeness": 3, "clarity": 4})


def mock_evaluate_coding(problem, submission: dict, answer: str, allow_cloud: bool) -> EvaluatedAnswer:
    results = submission["results"]
    scores: dict[str, int | None] = {"correctness": round(results["passed"] / results["total"] * 5), "efficiency": 4, "code_quality": 4, "communication": 4}
    output = EvaluationOutput(
        accuracy=None, relevance=None, completeness=None, clarity=None, star=None, specificity=None,
        feedback=f"{results['passed']} of {results['total']} tests passed. Mocked code review for end-to-end tests.",
        suggested_answer=f"Aim for {problem.complexity.time} time.", uncertainty="Mocked code reviewer for end-to-end tests.",
    )
    return EvaluatedAnswer(output, MOCK_MODEL, coding_score(scores, results["passed"] / results["total"], submission.get("hints_used", 0)), scores)


app.dependency_overrides[current_user_id] = e2e_user
interview_service.generate_question = mock_generate  # type: ignore[assignment]
report_service.evaluate_answer = mock_evaluate  # type: ignore[assignment]
report_service.evaluate_coding = mock_evaluate_coding  # type: ignore[assignment]
report_service.retrieve = lambda *args, **kwargs: []  # type: ignore[assignment]
