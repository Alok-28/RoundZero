"""Generate one local-only interview question and report observed latency."""

import time

from app.core.config import get_settings
from app.schemas.question import QuestionRequest
from app.services.questions import generate_question


def main() -> None:
    settings = get_settings()
    if settings.llm_provider != "ollama":
        raise SystemExit("Smoke script requires LLM_PROVIDER=ollama")
    request = QuestionRequest(
        role="Python backend developer",
        mode="technical",
        difficulty="medium",
        candidate_context="Candidate lists Python and SQL as skills.",
    )
    started = time.perf_counter()
    result = generate_question(request, settings)
    print(f"Model: {result.model}")
    print(f"Question: {result.question.question_text}")
    print(f"Elapsed seconds: {time.perf_counter() - started:.2f}")


if __name__ == "__main__":
    main()
