"""BENCHMARK-ONLY ASGI app: the real API and real PostgreSQL with MOCKED auth and MOCKED questions.

It isolates API, database and workflow overhead from model inference, as section 12 of the spec
requires ("separate mocked API load from real inference load"). Never deploy or expose it.

Guards:
- refuses to import unless ROUNDZERO_BENCHMARK_MODE=1;
- refuses a non-local DATABASE_URL unless ROUNDZERO_BENCHMARK_ALLOW_REMOTE_DB=1, so load data
  is not written into a hosted Supabase project by accident.

Auth: `Authorization: Bearer bench-<uuid>` is accepted as user <uuid>. Each simulated session
uses a fresh random user, and the harness deletes every session it creates.
"""

import os
import time
from uuid import UUID

from fastapi import Header, HTTPException
from sqlalchemy.engine import make_url

from app.core.config import get_settings

LOCAL_DB_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}
MOCK_MODEL = "mock-benchmark-only"


def _guard() -> None:
    if os.getenv("ROUNDZERO_BENCHMARK_MODE") != "1":
        raise SystemExit("bench_app is benchmark-only; set ROUNDZERO_BENCHMARK_MODE=1 to use it")
    host = make_url(get_settings().database_url).host or "localhost"
    if host not in LOCAL_DB_HOSTS and os.getenv("ROUNDZERO_BENCHMARK_ALLOW_REMOTE_DB") != "1":
        raise SystemExit(f"Refusing to load-test non-local database host {host!r}")


_guard()

from app.core.auth import current_user_id  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas.question import Question, QuestionRequest  # noqa: E402
from app.services import interviews as interview_service  # noqa: E402
from app.services.questions import QuestionResult  # noqa: E402

MOCK_DELAY_SECONDS = max(0.0, float(os.getenv("BENCH_MOCK_LLM_DELAY_MS", "0")) / 1000)


def bench_user(authorization: str | None = Header(default=None)) -> UUID:
    if not authorization or not authorization.startswith("Bearer bench-"):
        raise HTTPException(status_code=401, detail="Benchmark token required")
    try:
        return UUID(authorization.removeprefix("Bearer bench-"))
    except ValueError as exc:
        raise HTTPException(status_code=401, detail="Invalid benchmark token") from exc


def mock_generate(request: QuestionRequest, settings: object) -> QuestionResult:
    """Deterministic question; optional sleep simulates inference time while holding the gate."""
    if MOCK_DELAY_SECONDS:
        time.sleep(MOCK_DELAY_SECONDS)
    number = len(request.previous_questions) + 1
    question = Question(
        question_text=f"Benchmark question {number}: how would you diagnose a slow SQL query?",
        topic="SQL",
        difficulty=request.difficulty,
        expected_concepts=["indexes", "query plan"],
    )
    return QuestionResult(question, MOCK_MODEL, None, None)


app.dependency_overrides[current_user_id] = bench_user
interview_service.generate_question = mock_generate  # type: ignore[assignment]
