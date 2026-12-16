"""Opt-in real STT upload test using a local synthetic speech sample."""

import os
from pathlib import Path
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
    os.getenv("ROUNDZERO_RUN_REAL_VOICE_TESTS") != "1",
    reason="Requires Supabase database, local speech model, and synthetic audio fixture",
)


def test_real_audio_upload_does_not_submit_answer(monkeypatch) -> None:
    fixture = Path(__file__).resolve().parents[1] / ".tmp" / "speech-sample.wav"
    assert fixture.exists(), "Generate the synthetic speech sample before running this test"
    user_id = uuid4()
    app.dependency_overrides[current_user_id] = lambda: user_id
    questions = iter(
        [
            Question(question_text="Which tools do you use for backend work?", topic="Backend", difficulty="medium", expected_concepts=["Python"]),
            Question(question_text="How do you use SQL in those backend projects?", topic="SQL", difficulty="medium", expected_concepts=["SQL"]),
        ]
    )
    monkeypatch.setattr(
        "app.services.interviews.generate_question",
        lambda request, settings: QuestionResult(next(questions), "mock-test-only", None, None),
    )
    client = TestClient(app)
    try:
        created = client.post(
            "/api/v1/interviews",
            json={"role": "Backend developer", "mode": "technical", "difficulty": "medium", "duration_seconds": 300},
        )
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]
        assert client.post(f"/api/v1/interviews/{session_id}/start").status_code == 200
        transcribed = client.post(
            f"/api/v1/interviews/{session_id}/audio/transcribe",
            data={"consent": "true"},
            files={"file": ("answer.wav", fixture.read_bytes(), "audio/wav")},
        )
        assert transcribed.status_code == 200, transcribed.text
        assert "Python" in transcribed.json()["text"]
        assert "SQL" in transcribed.json()["text"]
        assert client.get(f"/api/v1/interviews/{session_id}").json()["turns"][0]["answer"] is None

        corrected = "I use Python and SQL to build reliable backend applications."
        submitted = client.post(
            f"/api/v1/interviews/{session_id}/turns",
            json={"client_turn_id": str(uuid4()), "expected_version": 1, "answer": corrected},
        )
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["turns"][0]["answer"] == corrected
    finally:
        app.dependency_overrides.clear()
        with get_engine().begin() as db:
            db.execute(text("DELETE FROM profiles WHERE id=:id"), {"id": user_id})
