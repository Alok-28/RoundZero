from datetime import UTC, datetime
from uuid import uuid4

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.core.auth import current_user_id
from app.main import app
from app.schemas.interview import InterviewView, TurnView
from app.voice.stt import Transcript


@pytest.mark.parametrize(
    ("mime", "headers", "status"),
    [
        ("text/plain", {}, 415),
        ("audio/wav", {"Content-Length": "invalid"}, 422),
        ("audio/wav", {"Content-Length": str(11 * 1024 * 1024)}, 413),
    ],
)
def test_invalid_upload_rejected_before_session_lookup(
    monkeypatch: pytest.MonkeyPatch, mime: str, headers: dict[str, str], status: int,
) -> None:
    def unexpected_lookup(*args: object) -> None:
        pytest.fail("Invalid upload reached session lookup")

    monkeypatch.setitem(app.dependency_overrides, current_user_id, lambda: uuid4())
    monkeypatch.setattr("app.api.voice.get_interview", unexpected_lookup)
    response = TestClient(app).post(
        f"/api/v1/interviews/{uuid4()}/audio/transcribe",
        data={"consent": "true"},
        files={"file": ("sample.wav", b"synthetic", mime)},
        headers=headers,
    )
    assert response.status_code == status


def test_transcription_requires_consent_and_returns_editable_text(monkeypatch) -> None:
    session_id = uuid4()
    question_id = uuid4()
    now = datetime.now(UTC)
    session = InterviewView(
        id=session_id,
        role="Backend developer",
        mode="technical",
        difficulty="medium",
        duration_seconds=300,
        status="active",
        version=1,
        created_at=now,
        started_at=now,
        ended_at=None,
        turns=[TurnView(id=question_id, sequence=1, question="Explain SQL indexes", answer=None, topic="SQL", difficulty="medium", asked_at=now, answered_at=None)],
    )
    app.dependency_overrides[current_user_id] = lambda: uuid4()
    monkeypatch.setattr("app.api.voice.get_interview", lambda session_id, user_id: session)
    monkeypatch.setattr("app.api.voice.decode_audio_bounded", lambda content: np.zeros(16_000, dtype=np.float32))
    monkeypatch.setattr("app.api.voice.transcribe_pcm", lambda audio: Transcript("I would add an index", "en", 1.0, "mock-test-only"))
    client = TestClient(app)
    try:
        missing_consent = client.post(
            f"/api/v1/interviews/{session_id}/audio/transcribe",
            data={"consent": "false"},
            files={"file": ("answer.wav", b"audio", "audio/wav")},
        )
        assert missing_consent.status_code == 403
        unsupported = client.post(
            f"/api/v1/interviews/{session_id}/audio/transcribe",
            data={"consent": "true"},
            files={"file": ("answer.txt", b"audio", "text/plain")},
        )
        assert unsupported.status_code == 415
        response = client.post(
            f"/api/v1/interviews/{session_id}/audio/transcribe",
            data={"consent": "true"},
            files={"file": ("answer.wav", b"audio", "audio/wav")},
        )
        assert response.status_code == 200, response.text
        assert response.json()["text"] == "I would add an index"
        assert response.json()["question_id"] == str(question_id)
        assert response.json()["session_version"] == 1
        assert session.turns[0].answer is None
    finally:
        app.dependency_overrides.clear()


def test_transcription_requires_authentication() -> None:
    app.dependency_overrides.clear()
    client = TestClient(app)
    response = client.post(
        f"/api/v1/interviews/{uuid4()}/audio/transcribe",
        data={"consent": "true"},
        files={"file": ("answer.wav", b"audio", "audio/wav")},
    )

    assert response.status_code == 401
