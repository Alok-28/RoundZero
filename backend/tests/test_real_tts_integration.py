"""Opt-in local Kokoro API test with temporary interview records."""

import io
import os
import wave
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
    os.getenv("ROUNDZERO_RUN_REAL_TTS_TESTS") != "1",
    reason="Requires Supabase database and local Kokoro model files",
)


def test_owned_question_produces_wav(monkeypatch) -> None:
    owner_id = uuid4()
    other_id = uuid4()
    identity = {"id": owner_id}
    app.dependency_overrides[current_user_id] = lambda: identity["id"]
    monkeypatch.setattr(
        "app.services.interviews.generate_question",
        lambda request, settings: QuestionResult(
            Question(
                question_text="How would you investigate a slow SQL query?",
                topic="SQL",
                difficulty="medium",
                expected_concepts=["query plan"],
            ),
            "mock-test-only",
            None,
            None,
        ),
    )
    client = TestClient(app)
    try:
        created = client.post(
            "/api/v1/interviews",
            json={"role": "Backend developer", "mode": "technical", "difficulty": "medium", "duration_seconds": 300},
        )
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]
        started = client.post(f"/api/v1/interviews/{session_id}/start")
        assert started.status_code == 200, started.text
        question_id = started.json()["turns"][0]["id"]

        identity["id"] = other_id
        denied = client.post(
            f"/api/v1/interviews/{session_id}/audio/speak", json={"question_id": question_id}
        )
        assert denied.status_code == 404
        identity["id"] = owner_id
        spoken = client.post(
            f"/api/v1/interviews/{session_id}/audio/speak", json={"question_id": question_id}
        )
        assert spoken.status_code == 200, spoken.text
        assert spoken.headers["content-type"].startswith("audio/wav")
        assert spoken.headers["cache-control"] == "no-store"
        with wave.open(io.BytesIO(spoken.content), "rb") as reader:
            assert reader.getnframes() > 0
    finally:
        app.dependency_overrides.clear()
        with get_engine().begin() as db:
            db.execute(text("DELETE FROM profiles WHERE id=:id"), {"id": owner_id})
