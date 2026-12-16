"""Opt-in full text-interview smoke test using the configured local model."""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.auth import current_user_id
from app.core.db import get_engine
from app.main import app

pytestmark = pytest.mark.skipif(
    os.getenv("ROUNDZERO_RUN_REAL_MODEL_TESTS") != "1",
    reason="Requires a reachable database and configured local Ollama model",
)


def test_real_local_text_interview() -> None:
    user_id = uuid4()
    app.dependency_overrides[current_user_id] = lambda: user_id
    client = TestClient(app)
    try:
        created = client.post(
            "/api/v1/interviews",
            json={"role": "Python backend developer", "mode": "technical", "difficulty": "medium", "duration_seconds": 300},
        )
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]
        started = client.post(f"/api/v1/interviews/{session_id}/start")
        assert started.status_code == 200, started.text
        assert started.json()["turns"][0]["question"]
        answered = client.post(
            f"/api/v1/interviews/{session_id}/turns",
            json={
                "client_turn_id": str(uuid4()),
                "expected_version": 1,
                "answer": "I would inspect the relevant code path, reproduce the issue, collect logs and metrics, test one hypothesis at a time, and explain the trade-offs of the fix.",
            },
        )
        assert answered.status_code == 200, answered.text
        assert answered.json()["turns"][0]["answer"]
        assert len(answered.json()["turns"]) == 2
        assert client.post(f"/api/v1/interviews/{session_id}/finish").json()["status"] == "completed"
    finally:
        app.dependency_overrides.clear()
        with get_engine().begin() as db:
            db.execute(text("DELETE FROM profiles WHERE id=:id"), {"id": user_id})
