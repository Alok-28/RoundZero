from datetime import UTC, datetime
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.voice import STT_GATE
from app.core.auth import current_user_id
from app.main import app
from app.schemas.interview import InterviewView, TurnView


def test_busy_speech_gate_returns_retryable_503(monkeypatch) -> None:
    now = datetime.now(UTC)
    session_id, question_id = uuid4(), uuid4()
    session = InterviewView(
        id=session_id, role="Backend developer", mode="technical", difficulty="medium", duration_seconds=300,
        status="active", version=1, created_at=now, started_at=now, ended_at=None,
        turns=[TurnView(id=question_id, sequence=1, question="Explain SQL indexes", answer=None, topic="SQL",
                        difficulty="medium", asked_at=now, answered_at=None)],
    )
    app.dependency_overrides[current_user_id] = lambda: uuid4()
    monkeypatch.setattr("app.api.voice.get_interview", lambda session_id, user_id: session)
    assert STT_GATE.acquire(blocking=False)
    try:
        response = TestClient(app).post(
            f"/api/v1/interviews/{session_id}/audio/transcribe",
            data={"consent": "true"},
            files={"file": ("answer.wav", b"audio", "audio/wav")},
        )
    finally:
        STT_GATE.release()
        app.dependency_overrides.clear()
    assert response.status_code == 503
    assert response.headers["Retry-After"] == "2"


def test_cors_exposes_retry_after_to_the_browser() -> None:
    response = TestClient(app).get("/api/v1/health/live", headers={"Origin": "http://localhost:5173"})
    exposed = response.headers.get("access-control-expose-headers", "")
    assert "Retry-After" in exposed
