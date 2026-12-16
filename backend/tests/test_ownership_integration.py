"""Opt-in database test for user-owned resume records."""

import os
from uuid import uuid4

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.auth import current_user_id
from app.core.config import get_settings
from app.main import app

pytestmark = pytest.mark.skipif(
    os.getenv("ROUNDZERO_RUN_DB_TESTS") != "1",
    reason="Set ROUNDZERO_RUN_DB_TESTS=1 with a test database to run integration checks",
)


def test_resume_cannot_be_read_or_deleted_by_another_user() -> None:
    owner_id = uuid4()
    other_id = uuid4()
    identity = {"id": owner_id}
    app.dependency_overrides[current_user_id] = lambda: identity["id"]
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Python and SQL project experience with a web application")
    pdf = document.tobytes()
    document.close()
    client = TestClient(app)
    engine = create_engine(get_settings().database_url)
    try:
        created = client.post(
            "/api/v1/resumes",
            files={"file": ("resume.pdf", pdf, "application/pdf")},
        )
        assert created.status_code == 201, created.text
        resume_id = created.json()["resume_id"]
        assert any(item["id"] == resume_id for item in client.get("/api/v1/resumes").json()["items"])
        identity["id"] = other_id
        assert all(item["id"] != resume_id for item in client.get("/api/v1/resumes").json()["items"])
        assert client.get(f"/api/v1/resumes/{resume_id}/analysis").status_code == 404
        assert client.delete(f"/api/v1/resumes/{resume_id}").status_code == 404
        identity["id"] = owner_id
        assert client.get(f"/api/v1/resumes/{resume_id}/analysis").status_code == 200
        session = client.post(
            "/api/v1/interviews",
            json={"role": "Backend developer", "mode": "resume", "difficulty": "medium", "duration_seconds": 300, "resume_id": resume_id},
        )
        assert session.status_code == 201, session.text
        with engine.begin() as connection:
            connection.execute(text("""UPDATE interview_sessions SET status='processing',processing_token=:token,
                processing_started_at=now() WHERE id=:id"""), {"id": session.json()["id"], "token": uuid4()})
        assert client.delete(f"/api/v1/resumes/{resume_id}").status_code == 204
        with engine.connect() as connection:
            state = connection.execute(
                text("SELECT state FROM workflow_checkpoints WHERE session_id=:id"),
                {"id": session.json()["id"]},
            ).scalar_one()
            status = connection.execute(text("SELECT status,processing_token FROM interview_sessions WHERE id=:id"), {"id": session.json()["id"]}).one()
        assert state["candidate_context"] == ""
        assert status == ("created", None)
        created_again = client.post("/api/v1/resumes", files={"file": ("resume.pdf", pdf, "application/pdf")})
        assert created_again.status_code == 201, created_again.text
        second_resume = created_again.json()["resume_id"]
        linked = client.post("/api/v1/interviews", json={"role": "Backend developer", "mode": "resume", "difficulty": "medium", "duration_seconds": 300, "resume_id": second_resume})
        assert linked.status_code == 201, linked.text
        identity["id"] = other_id
        assert client.delete(f"/api/v1/resumes/{second_resume}?delete_linked_interviews=true").status_code == 404
        identity["id"] = owner_id
        assert client.delete(f"/api/v1/resumes/{second_resume}?delete_linked_interviews=true").status_code == 204
        assert client.get(f"/api/v1/interviews/{linked.json()['id']}").status_code == 404
        job = client.post("/api/v1/jobs", json={"title": "Backend developer", "text": "Required experience with Python, SQL and reliable services."})
        assert job.status_code == 201, job.text
        job_id = job.json()["id"]
        assert any(item["id"] == job_id for item in client.get("/api/v1/jobs").json()["items"])
        linked_job = client.post("/api/v1/interviews", json={"role": "Backend developer", "mode": "technical", "difficulty": "medium", "duration_seconds": 300, "jd_id": job_id})
        assert linked_job.status_code == 201, linked_job.text
        identity["id"] = other_id
        assert all(item["id"] != job_id for item in client.get("/api/v1/jobs").json()["items"])
        assert client.delete(f"/api/v1/jobs/{job_id}?delete_linked_interviews=true").status_code == 404
        identity["id"] = owner_id
        assert client.delete(f"/api/v1/jobs/{job_id}?delete_linked_interviews=true").status_code == 204
        assert client.get(f"/api/v1/interviews/{linked_job.json()['id']}").status_code == 404
        job_kept = client.post("/api/v1/jobs", json={"title": "Python engineer", "text": "Required experience with Python and SQL services."})
        assert job_kept.status_code == 201, job_kept.text
        kept_id = job_kept.json()["id"]
        kept_session = client.post("/api/v1/interviews", json={"role": "Python engineer", "mode": "technical", "difficulty": "medium", "duration_seconds": 300, "jd_id": kept_id})
        assert kept_session.status_code == 201, kept_session.text
        with engine.begin() as connection:
            connection.execute(text("""UPDATE interview_sessions SET status='processing',processing_token=:token,
                processing_started_at=now() WHERE id=:id"""), {"id": kept_session.json()["id"], "token": uuid4()})
        assert client.delete(f"/api/v1/jobs/{kept_id}").status_code == 204
        with engine.connect() as connection:
            kept_state = connection.execute(text("SELECT state FROM workflow_checkpoints WHERE session_id=:id"), {"id": kept_session.json()["id"]}).scalar_one()
            kept_status = connection.execute(text("SELECT status,processing_token FROM interview_sessions WHERE id=:id"), {"id": kept_session.json()["id"]}).one()
        assert kept_state["candidate_context"] == ""
        assert kept_status == ("created", None)
    finally:
        app.dependency_overrides.clear()
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM profiles WHERE id = :id"), {"id": owner_id})
        engine.dispose()
