"""Opt-in real local-model interview journey, using disposable database records.

Authentication is replaced with a test identity. Question generation, speech
recognition, speech synthesis, and persistence use their real local services.
"""

import io
import os
import wave
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.auth import current_user_id
from app.core.db import get_engine
from app.main import app

pytestmark = pytest.mark.skipif(
    os.getenv("ROUNDZERO_RUN_DAY7_DEMO") != "1",
    reason="Requires local Ollama, local voice models, and the configured database",
)


def test_core_interview_journey() -> None:
    fixture = Path(__file__).resolve().parents[1] / ".tmp" / "speech-sample.wav"
    assert fixture.is_file(), "Run the existing STT sample preparation before this demo"
    owner_id, other_id = uuid4(), uuid4()
    identity = {"id": owner_id}
    app.dependency_overrides[current_user_id] = lambda: identity["id"]
    client = TestClient(app)
    try:
        created = client.post(
            "/api/v1/interviews",
            json={"role": "Python backend developer", "mode": "technical", "difficulty": "medium", "duration_seconds": 300},
        )
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]

        first = client.post(f"/api/v1/interviews/{session_id}/start")
        assert first.status_code == 200, first.text
        assert first.json()["status"] == "active"
        question = first.json()["turns"][0]
        assert question["question"]
        assert first.json()["version"] == 1

        identity["id"] = other_id
        assert client.get(f"/api/v1/interviews/{session_id}").status_code == 404
        assert client.post(f"/api/v1/interviews/{session_id}/audio/speak", json={"question_id": question["id"]}).status_code == 404
        identity["id"] = owner_id

        audio = client.post(f"/api/v1/interviews/{session_id}/audio/speak", json={"question_id": question["id"]})
        assert audio.status_code == 200, audio.text
        with wave.open(io.BytesIO(audio.content), "rb") as reader:
            assert reader.getnframes() > 0

        transcript = client.post(
            f"/api/v1/interviews/{session_id}/audio/transcribe",
            data={"consent": "true"},
            files={"file": ("answer.wav", fixture.read_bytes(), "audio/wav")},
        )
        assert transcript.status_code == 200, transcript.text
        assert transcript.json()["question_id"] == question["id"]
        assert client.get(f"/api/v1/interviews/{session_id}").json()["turns"][0]["answer"] is None

        corrected_answer = "I would reproduce the issue, inspect logs and metrics, test a focused fix, and explain its trade-offs."
        submitted = client.post(
            f"/api/v1/interviews/{session_id}/turns",
            json={"client_turn_id": str(uuid4()), "expected_version": 1, "answer": corrected_answer},
        )
        assert submitted.status_code == 200, submitted.text
        assert submitted.json()["turns"][0]["answer"] == corrected_answer
        assert submitted.json()["version"] == 2
        assert len(submitted.json()["turns"]) == 2

        resumed = client.get(f"/api/v1/interviews/{session_id}")
        assert resumed.status_code == 200
        assert resumed.json()["turns"] == submitted.json()["turns"]
        assert any(item["id"] == session_id for item in client.get("/api/v1/interviews").json()["items"])
        finished = client.post(f"/api/v1/interviews/{session_id}/finish")
        assert finished.status_code == 200
        assert finished.json()["status"] == "completed"
    finally:
        app.dependency_overrides.clear()
        with get_engine().begin() as db:
            db.execute(text("DELETE FROM profiles WHERE id=:id"), {"id": owner_id})
