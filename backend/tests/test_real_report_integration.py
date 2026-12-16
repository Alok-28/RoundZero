"""Opt-in report API test with a clearly labeled test-only evaluator."""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.auth import current_user_id
from app.core.db import get_engine
from app.main import app
from app.schemas.question import Question
from app.schemas.report import EvaluationOutput
from app.services.evaluation import EvaluatedAnswer
from app.services.questions import QuestionResult

pytestmark = pytest.mark.skipif(
    os.getenv("ROUNDZERO_RUN_REAL_REPORT_TESTS") != "1",
    reason="Requires migrated Supabase database",
)


def test_report_pdf_and_cross_user_access(monkeypatch) -> None:
    owner, other = uuid4(), uuid4()
    identity = {"id": owner}
    app.dependency_overrides[current_user_id] = lambda: identity["id"]
    questions = iter([
        Question(question_text="How would you inspect a slow SQL query?", topic="SQL", difficulty="medium", expected_concepts=["query plan"]),
        Question(question_text="How would you test the index change?", topic="SQL", difficulty="medium", expected_concepts=["timing"]),
        Question(question_text="How do you compare SQL query plans?", topic="SQL", difficulty="medium", expected_concepts=["query plan"]),
        Question(question_text="Which metrics show the query improved?", topic="SQL", difficulty="medium", expected_concepts=["timing"]),
    ])
    monkeypatch.setattr("app.services.interviews.generate_question", lambda request, settings: QuestionResult(next(questions), "mock-test-only", None, None))
    monkeypatch.setattr("app.services.reports.retrieve", lambda *args, **kwargs: [])

    def fake_evaluate(*args) -> EvaluatedAnswer:
        output = EvaluationOutput(
            accuracy=None, relevance=4, completeness=3, clarity=4, star=None, specificity=None,
            evidence_quotes=["query plan"], strengths=["Uses evidence"],
            missing_concepts=["Compare baselines"], feedback="Check the plan and compare a baseline.",
            suggested_answer="Inspect EXPLAIN ANALYZE and compare the timing before and after.",
            source_ids=[], uncertainty="No matching curated source was found.",
        )
        return EvaluatedAnswer(output, "mock-test-only", 76.7,
                               {"accuracy": None, "relevance": 4, "completeness": 3, "clarity": 4})

    monkeypatch.setattr("app.services.reports.evaluate_answer", fake_evaluate)
    client = TestClient(app)
    try:
        created = client.post("/api/v1/interviews", json={"role": "Backend developer", "mode": "technical", "difficulty": "medium", "duration_seconds": 300})
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]
        assert client.post(f"/api/v1/interviews/{session_id}/start").status_code == 200
        assert client.get(f"/api/v1/interviews/{session_id}/report").status_code == 409
        answered = client.post(f"/api/v1/interviews/{session_id}/turns", json={"client_turn_id": str(uuid4()), "expected_version": 1, "answer": "I would inspect the query plan and compare timing."})
        assert answered.status_code == 200, answered.text
        assert client.post(f"/api/v1/interviews/{session_id}/finish").status_code == 200

        identity["id"] = other
        assert client.get(f"/api/v1/interviews/{session_id}/report").status_code == 404
        assert client.get(f"/api/v1/interviews/{session_id}/report.pdf").status_code == 404
        identity["id"] = owner

        report = client.get(f"/api/v1/interviews/{session_id}/report")
        assert report.status_code == 200, report.text
        assert report.json()["status"] == "ready"
        assert report.json()["overall_score"] == 76.7
        assert report.json()["sample_count"] == 1
        assert report.json()["questions"][0]["evidence_quotes"] == ["query plan"]
        assert client.get(f"/api/v1/interviews/{session_id}/report").json() == report.json()
        progress = client.get("/api/v1/progress")
        assert progress.status_code == 200, progress.text
        assert progress.json()["assessed_answers"] == 1
        assert progress.json()["skills"][0]["skill"] == "SQL"
        assert progress.json()["skills"][0]["average_score"] == 76.7
        plan = client.get("/api/v1/coach/plan")
        assert plan.status_code == 200, plan.text
        assert plan.json()["assessed_answers"] == 1
        assert plan.json()["tasks"][0]["concept"] == "Compare baselines"
        second = client.post("/api/v1/interviews", json={"role": "Backend developer", "mode": "technical", "difficulty": "medium", "duration_seconds": 300})
        assert second.status_code == 201, second.text
        second_id = second.json()["id"]
        assert client.post(f"/api/v1/interviews/{second_id}/start").status_code == 200
        second_answer = client.post(f"/api/v1/interviews/{second_id}/turns", json={"client_turn_id": str(uuid4()), "expected_version": 1, "answer": "I would compare the query plan and timing with a baseline."})
        assert second_answer.status_code == 200, second_answer.text
        assert client.post(f"/api/v1/interviews/{second_id}/finish").status_code == 200
        assert client.get(f"/api/v1/interviews/{second_id}/report").json()["status"] == "ready"
        history = client.get("/api/v1/progress").json()
        assert history["assessed_answers"] == 2
        assert len(history["skills"][0]["history"]) == 2
        assert history["recurring_gaps"][0] == {"concept": "Compare baselines", "session_count": 2}
        identity["id"] = other
        assert client.get("/api/v1/progress").json()["skills"] == []
        assert client.get("/api/v1/coach/plan").json()["status"] == "empty"
        identity["id"] = owner
        pdf = client.get(f"/api/v1/interviews/{session_id}/report.pdf")
        assert pdf.status_code == 200
        assert pdf.content.startswith(b"%PDF-")
        assert pdf.headers["cache-control"] == "no-store"
        assert client.delete(f"/api/v1/interviews/{session_id}").status_code == 204
        assert client.get(f"/api/v1/interviews/{session_id}/report").status_code == 404
        remaining = client.get("/api/v1/progress").json()
        assert remaining["assessed_answers"] == 1
        assert remaining["recurring_gaps"] == []
        assert client.delete(f"/api/v1/interviews/{second_id}").status_code == 204
        assert client.get("/api/v1/progress").json()["skills"] == []
        assert client.get("/api/v1/coach/plan").json()["status"] == "empty"
        with get_engine().connect() as db:
            for table in ("interview_reports", "skill_progress", "study_plans"):
                assert db.execute(text(f"SELECT count(*) FROM {table} WHERE session_id=:id"), {"id": session_id}).scalar_one() == 0
    finally:
        app.dependency_overrides.clear()
        with get_engine().begin() as db:
            db.execute(text("DELETE FROM profiles WHERE id=:id"), {"id": owner})
