"""Cloud mode: capability endpoint, consent, Groq speech-to-text, keyword retrieval, slim image deps."""

import os
import subprocess
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.auth import current_user_id
from app.core.config import get_settings
from app.main import app
from app.rag.knowledge import keyword_terms
from app.schemas.interview import InterviewView, TurnView
from app.voice import stt

BACKEND = Path(__file__).resolve().parents[1]
CLOUD_ENV = {"LLM_PROVIDER": "groq", "STT_BACKEND": "groq", "TTS_BACKEND": "browser",
             "RETRIEVAL_BACKEND": "keyword", "GROQ_API_KEY": "test-key-not-real", "GROQ_MODEL": "test-model"}


@pytest.fixture
def cloud(monkeypatch):
    for key, value in CLOUD_ENV.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def reset_overrides():
    yield
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def test_config_reports_local_capabilities_by_default(monkeypatch) -> None:
    for key in CLOUD_ENV:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(BACKEND.parent)  # avoid reading a developer's backend/.env
    get_settings.cache_clear()
    body = TestClient(app).get("/api/v1/config").json()
    assert body == {"cloud_model": False, "model_provider": "local", "speech_to_text": "local",
                    "server_voice": True, "retrieval": "embeddings"}


def test_config_reports_cloud_capabilities_without_secrets(cloud) -> None:
    response = TestClient(app).get("/api/v1/config")
    assert response.json() == {"cloud_model": True, "model_provider": "groq", "speech_to_text": "cloud",
                               "server_voice": False, "retrieval": "keyword"}
    assert "test-key-not-real" not in response.text


def test_cloud_interview_requires_consent(cloud) -> None:
    app.dependency_overrides[current_user_id] = lambda: uuid4()
    response = TestClient(app).post("/api/v1/interviews", json={
        "role": "Backend developer", "mode": "technical", "difficulty": "medium", "duration_seconds": 300,
    })
    assert response.status_code == 422
    assert "cloud processing" in response.json()["detail"]


def test_cloud_transcription_requires_session_consent(cloud, monkeypatch) -> None:
    now = datetime.now(UTC)
    session = InterviewView(
        id=uuid4(), role="Backend developer", mode="technical", difficulty="medium", duration_seconds=300,
        status="active", version=1, created_at=now, started_at=now, ended_at=None, allow_cloud_processing=False,
        turns=[TurnView(id=uuid4(), sequence=1, question="Explain SQL indexes", answer=None, topic="SQL",
                        difficulty="medium", asked_at=now, answered_at=None)],
    )
    app.dependency_overrides[current_user_id] = lambda: uuid4()
    monkeypatch.setattr("app.api.voice.get_interview", lambda session_id, user_id: session)
    response = TestClient(app).post(f"/api/v1/interviews/{session.id}/audio/transcribe",
                                    data={"consent": "true"}, files={"file": ("a.wav", b"audio", "audio/wav")})
    assert response.status_code == 403


def test_groq_transcription_sends_wav_and_returns_text(cloud, monkeypatch) -> None:
    sent = {}

    def fake_post(url, headers, data, files, timeout):
        sent.update(url=url, auth=headers["Authorization"], model=data["model"], name=files["file"][0], head=files["file"][1][:4])
        return httpx.Response(200, json={"text": " I would add an index. "})

    monkeypatch.setattr(stt.httpx, "post", fake_post)
    result = stt.transcribe_pcm(np.zeros(16_000, dtype=np.float32))
    assert result.text == "I would add an index."
    assert result.duration_seconds == 1.0
    assert sent == {"url": stt.GROQ_TRANSCRIBE_URL, "auth": "Bearer test-key-not-real",
                    "model": "whisper-large-v3-turbo", "name": "answer.wav", "head": b"RIFF"}


def test_groq_rate_limit_is_reported_plainly(cloud, monkeypatch) -> None:
    monkeypatch.setattr(stt.httpx, "post", lambda *a, **k: httpx.Response(429, json={}))
    with pytest.raises(stt.SpeechUnavailable, match="limit reached"):
        stt.transcribe_pcm(np.zeros(1600, dtype=np.float32))


def test_keyword_terms_are_safe_and_deduplicated() -> None:
    assert keyword_terms("How would you EXPLAIN a slow SQL query? query plan & indexes!") == ["slow", "sql", "query", "plan", "indexes"]
    assert keyword_terms("a | b & ! :*") == []


def test_cloud_requirements_match_pinned_project_dependencies() -> None:
    project = tomllib.loads((BACKEND / "pyproject.toml").read_text())["project"]["dependencies"]
    pins = {line.split("==")[0].split("[")[0]: line for line in project}
    cloud = [line.strip() for line in (BACKEND / "requirements-cloud.txt").read_text().splitlines()
             if line.strip() and not line.startswith("#")]
    for line in cloud:
        name = line.split("==")[0].split("[")[0]
        assert pins.get(name) == line, f"{line} differs from pyproject.toml"
    assert not {"faster-whisper", "kokoro-onnx", "sentence-transformers"} & {line.split("==")[0] for line in cloud}


def test_api_starts_without_heavy_model_libraries() -> None:
    code = ("import sys, app.main; heavy = [m for m in ('faster_whisper', 'kokoro_onnx', 'sentence_transformers', 'torch') "
            "if m in sys.modules]; print(','.join(heavy))")
    out = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True, check=True,
                         env={**os.environ, "PYTHONPATH": str(BACKEND)})
    assert out.stdout.strip() == ""


@pytest.mark.skipif(os.getenv("ROUNDZERO_RUN_DB_TESTS") != "1", reason="Set ROUNDZERO_RUN_DB_TESTS=1 with a test database")
def test_keyword_retrieval_finds_matching_note(cloud) -> None:
    from app.core.db import get_engine
    from app.rag.knowledge import retrieve

    note_id = uuid4()
    with get_engine().begin() as db:
        db.execute(text("""INSERT INTO knowledge_chunks (id,source_url,title,license,topic,content,content_hash,model_id,embedding)
            VALUES (:id,'https://www.postgresql.org/docs/current/indexes.html','PostgreSQL indexes','test','sql',
            'An index lets PostgreSQL find rows without a sequential scan; check the query plan with EXPLAIN.',
            :hash,'test',CAST(:vec AS vector(384)))"""),
            {"id": note_id, "hash": f"test-{note_id}", "vec": "[" + ",".join(["0"] * 383 + ["1"]) + "]"})
    try:
        found = retrieve("How would you speed up a slow query with an index?", "sql")
        assert note_id in [chunk.id for chunk in found]
        assert note_id not in [chunk.id for chunk in retrieve("Describe your favourite holiday destination", "sql")]
    finally:
        with get_engine().begin() as db:
            db.execute(text("DELETE FROM knowledge_chunks WHERE id=:id"), {"id": note_id})


def test_groq_answer_with_extra_keys_and_wrapper_is_accepted(cloud, monkeypatch) -> None:
    import json as jsonlib

    from app.schemas.question import QuestionRequest
    from app.services.questions import generate_question

    payload = {"question": {"question_text": "How would you design a feature store for an ML team?", "topic": "MLOps",
                            "difficulty": "hard", "expected_concepts": ["offline/online consistency"], "notes": "extra"}}
    captured = {}

    def fake_post(url, payload_body, headers, timeout):
        captured["system"] = payload_body["messages"][0]["content"]
        return {"choices": [{"message": {"content": jsonlib.dumps(payload)}}], "usage": {}}

    monkeypatch.setattr("app.providers.groq.post_json", fake_post)
    result = generate_question(QuestionRequest(role="AI engineer", mode="technical", difficulty="medium",
                                               allow_cloud_processing=True), get_settings())
    assert result.question.topic == "MLOps"
    assert result.question.difficulty == "medium"  # the workflow's requested level wins
    assert "instance, not a schema" in captured["system"] and "question_text" in captured["system"]


def test_rejected_output_is_logged_without_content(cloud, monkeypatch, caplog) -> None:
    from app.providers.base import ProviderError
    from app.schemas.question import QuestionRequest
    from app.services.questions import generate_question

    secret = "Asha's confidential project at Acme"
    monkeypatch.setattr("app.providers.groq.post_json", lambda *a, **k: {"choices": [{"message": {"content": '{"topic": "' + secret + '"}'}}]})
    with pytest.raises(ProviderError):
        generate_question(QuestionRequest(role="AI engineer", mode="technical", difficulty="medium", allow_cloud_processing=True), get_settings())
    assert "Question output rejected" in caplog.text
    assert "question_text: missing" in caplog.text
    assert secret not in caplog.text


def test_lenient_draft_normalises_model_quirks() -> None:
    from app.schemas.question import QuestionDraft

    draft = QuestionDraft.model_validate({"question_text": "  Walk me through how you would evaluate a RAG pipeline.  ",
                                          "difficulty": "Intermediate", "expected_concepts": "retrieval recall; groundedness, latency",
                                          "unexpected": True})
    question = draft.to_question("hard")
    assert question.difficulty == "hard"
    assert question.topic == "General"
    assert question.expected_concepts == ["retrieval recall", "groundedness", "latency"]
    assert question.question_text.startswith("Walk me through")
