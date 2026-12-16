"""Opt-in report smoke with real retrieval and Ollama evaluation, synthetic answer."""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.auth import current_user_id
from app.core.db import get_engine
from app.main import app
from app.schemas.question import Question
from app.services.questions import QuestionResult

pytestmark = pytest.mark.skipif(
    os.getenv("ROUNDZERO_RUN_REAL_REPORT_MODEL_TEST") != "1",
    reason="Requires configured database, local embeddings, and Ollama",
)


def test_real_report_generation(monkeypatch) -> None:
    user_id = uuid4()
    app.dependency_overrides[current_user_id] = lambda: user_id
    questions = iter([
        Question(question_text="How would you investigate a slow SQL query?", topic="SQL", difficulty="medium", expected_concepts=["query plan", "indexes", "benchmark"]),
        Question(question_text="How would you validate an index change?", topic="SQL", difficulty="medium", expected_concepts=["timing"]),
    ])
    monkeypatch.setattr("app.services.interviews.generate_question", lambda request, settings: QuestionResult(next(questions), "mock-question-test-only", None, None))
    client = TestClient(app)
    try:
        created = client.post("/api/v1/interviews", json={"role": "Backend developer", "mode": "technical", "difficulty": "medium", "duration_seconds": 300})
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]
        assert client.post(f"/api/v1/interviews/{session_id}/start").status_code == 200
        answer = "I would inspect the query plan with EXPLAIN ANALYZE, compare estimated and actual rows, check indexes and selectivity, then benchmark the change on representative data."
        submitted = client.post(f"/api/v1/interviews/{session_id}/turns", json={"client_turn_id": str(uuid4()), "expected_version": 1, "answer": answer})
        assert submitted.status_code == 200, submitted.text
        assert client.post(f"/api/v1/interviews/{session_id}/finish").status_code == 200
        report = client.get(f"/api/v1/interviews/{session_id}/report")
        assert report.status_code == 200, report.text
        assert report.json()["status"] == "ready", report.json()
        assert len(report.json()["questions"]) == 1
        assert report.json()["questions"][0]["feedback"]
        assert client.get(f"/api/v1/interviews/{session_id}/report.pdf").content.startswith(b"%PDF-")
    finally:
        app.dependency_overrides.clear()
        with get_engine().begin() as db:
            db.execute(text("DELETE FROM profiles WHERE id=:id"), {"id": user_id})
