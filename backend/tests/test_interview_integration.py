"""Opt-in API test against a database using deterministic model output."""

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
    os.getenv("ROUNDZERO_RUN_DB_TESTS") != "1",
    reason="Set ROUNDZERO_RUN_DB_TESTS=1 with a test database",
)


def test_interview_reconnect_idempotency_and_ownership(monkeypatch) -> None:
    owner = uuid4()
    other = uuid4()
    identity = {"id": owner}
    app.dependency_overrides[current_user_id] = lambda: identity["id"]
    questions = iter(
        [
            Question(question_text="How do you investigate a slow SQL query?", topic="SQL", difficulty="medium", expected_concepts=["indexes"]),
            Question(question_text="What would an index change in that SQL query?", topic="SQL", difficulty="easy", expected_concepts=["indexes"]),
        ]
    )

    def fake_generate(request, settings):
        return QuestionResult(next(questions), "mock-test-only", None, None)

    monkeypatch.setattr("app.services.interviews.generate_question", fake_generate)
    client = TestClient(app)
    try:
        created = client.post(
            "/api/v1/interviews",
            json={"role": "Backend developer", "mode": "technical", "difficulty": "adaptive", "duration_seconds": 300},
        )
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]
        assert created.json()["version"] == 0

        started = client.post(f"/api/v1/interviews/{session_id}/start")
        assert started.status_code == 200, started.text
        assert started.json()["version"] == 1
        assert len(started.json()["turns"]) == 1
        assert client.get(f"/api/v1/interviews/{session_id}").json()["turns"][0]["question"] == started.json()["turns"][0]["question"]

        turn_id = str(uuid4())
        answer = {"client_turn_id": turn_id, "expected_version": 1, "answer": "I would inspect the plan."}
        submitted = client.post(f"/api/v1/interviews/{session_id}/turns", json=answer)
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["version"] == 2
        assert len(submitted.json()["turns"]) == 2
        assert submitted.json()["turns"][0]["answer"] == answer["answer"]

        retry = client.post(f"/api/v1/interviews/{session_id}/turns", json=answer)
        assert retry.status_code == 200
        assert retry.json()["version"] == 2
        assert client.post(f"/api/v1/interviews/{session_id}/turns", json={**answer, "client_turn_id": str(uuid4())}).status_code == 409
        assert client.get("/api/v1/interviews").json()["total"] >= 1

        with get_engine().begin() as db:
            db.execute(
                text("""UPDATE interview_sessions SET status='processing',
                    processing_token=:token,processing_started_at=now()-interval '5 minutes'
                    WHERE id=:id"""),
                {"token": uuid4(), "id": session_id},
            )
        recovered = client.get(f"/api/v1/interviews/{session_id}")
        assert recovered.status_code == 200
        assert recovered.json()["status"] == "active"
        with get_engine().begin() as db:
            db.execute(
                text("""UPDATE interview_sessions SET status='processing',processing_token=:token,
                    processing_started_at=NULL WHERE id=:id"""),
                {"token": uuid4(), "id": session_id},
            )
        assert client.get(f"/api/v1/interviews/{session_id}").json()["status"] == "active"

        identity["id"] = other
        assert client.get(f"/api/v1/interviews/{session_id}").status_code == 404
        assert client.post(f"/api/v1/interviews/{session_id}/finish").status_code == 404
        identity["id"] = owner
        assert client.post(f"/api/v1/interviews/{session_id}/finish").json()["status"] == "completed"
        assert client.post(f"/api/v1/interviews/{session_id}/finish").json()["version"] == 3
        assert client.delete(f"/api/v1/interviews/{session_id}").status_code == 204
    finally:
        app.dependency_overrides.clear()
        with get_engine().begin() as db:
            db.execute(text("DELETE FROM profiles WHERE id=:id"), {"id": owner})
