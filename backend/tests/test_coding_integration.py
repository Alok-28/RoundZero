"""Opt-in API test for coding rounds against a real database."""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.auth import current_user_id
from app.core.db import get_engine
from app.main import app
from app.providers.base import Generation, Usage
from app.schemas.coding import CodingReviewOutput
from app.services import evaluation

pytestmark = pytest.mark.skipif(
    os.getenv("ROUNDZERO_RUN_DB_TESTS") != "1",
    reason="Set ROUNDZERO_RUN_DB_TESTS=1 with a test database",
)


def _results(problem: dict, passed_count: int) -> dict:
    total = len(problem["tests"])
    cases = [{"index": index, "passed": index < passed_count, "error": None if index < passed_count else "AssertionError"} for index in range(total)]
    return {"passed": passed_count, "total": total, "cases": cases}


def _submission(view: dict, passed_count: int, **extra) -> dict:
    problem = view["turns"][-1]["problem"]
    return {"client_turn_id": str(uuid4()), "expected_version": view["version"], "language": "python",
            "code": "def solve(*args):\n    return None\n", "approach": "Scan once and keep a hash map.",
            "complexity_answer": "O(n) time, O(n) space.", "hints_used": 0,
            "results": _results(problem, passed_count), **extra}


def test_coding_round_picks_problems_records_results_and_reports(monkeypatch) -> None:
    owner, other = uuid4(), uuid4()
    identity = {"id": owner}
    app.dependency_overrides[current_user_id] = lambda: identity["id"]

    class Reviewer:
        def generate(self, messages, schema, timeout):
            return Generation(CodingReviewOutput(efficiency=4, code_quality=4, communication=4, evidence_quotes=["hash map"],
                                                 missing_concepts=["edge cases"], feedback="Solid approach with clear reasoning.",
                                                 suggested_answer="A single pass with a hash map gives linear time."), Usage(), "review-test")

    monkeypatch.setattr(evaluation, "configured_provider", lambda *args: Reviewer())
    client = TestClient(app)
    try:
        created = client.post("/api/v1/interviews", json={"role": "Backend developer", "mode": "coding",
                                                           "difficulty": "adaptive", "duration_seconds": 1800})
        assert created.status_code == 201, created.text
        session_id = created.json()["id"]
        started = client.post(f"/api/v1/interviews/{session_id}/start").json()
        first = started["turns"][0]
        assert started["status"] == "active" and first["problem"]["difficulty"] == "medium"
        assert len(first["problem"]["tests"]) >= 4 and first["problem"]["hints"]

        text_answer = {"client_turn_id": str(uuid4()), "expected_version": 1, "answer": "Talking instead of coding."}
        assert client.post(f"/api/v1/interviews/{session_id}/turns", json=text_answer).status_code == 409

        bad = _submission(started, 2)
        bad["results"]["passed"] = 3
        assert client.post(f"/api/v1/interviews/{session_id}/coding-submissions", json=bad).status_code == 422
        short = _submission(started, 1)
        short["results"]["cases"] = short["results"]["cases"][:-1]
        assert client.post(f"/api/v1/interviews/{session_id}/coding-submissions", json=short).status_code == 422

        clean = _submission(started, len(first["problem"]["tests"]))
        after_first = client.post(f"/api/v1/interviews/{session_id}/coding-submissions", json=clean)
        assert after_first.status_code == 200, after_first.text
        body = after_first.json()
        assert body["status"] == "active" and len(body["turns"]) == 2
        second = body["turns"][1]["problem"]
        assert second["difficulty"] == "hard", "a clean solve should step adaptive difficulty up"
        assert second["id"] != first["problem"]["id"] and second["topic"] != first["problem"]["topic"]
        assert body["turns"][0]["submission"]["results"]["passed"] == len(first["problem"]["tests"])
        assert client.post(f"/api/v1/interviews/{session_id}/coding-submissions", json=clean).json()["version"] == body["version"]

        identity["id"] = other
        assert client.post(f"/api/v1/interviews/{session_id}/coding-submissions", json=_submission(body, 0)).status_code == 404
        identity["id"] = owner

        done = client.post(f"/api/v1/interviews/{session_id}/coding-submissions", json=_submission(body, 1, hints_used=2)).json()
        assert done["status"] == "completed"

        report = client.get(f"/api/v1/interviews/{session_id}/report")
        assert report.status_code == 200, report.text
        report_body = report.json()
        assert report_body["status"] == "ready"
        first_q, second_q = report_body["questions"]
        assert first_q["coding"]["passed"] == first_q["coding"]["total"] and first_q["coding"]["language"] == "python"
        assert first_q["scores"]["correctness"] == 5 and first_q["evidence_quotes"] == ["hash map"]
        assert second_q["score"] < first_q["score"]
        progress = client.get("/api/v1/progress").json()
        assert {skill["skill"] for skill in progress["skills"]} >= {first["problem"]["topic"]}

        replay = client.post("/api/v1/interviews", json={"role": "Backend developer", "mode": "coding",
                                                          "difficulty": "medium", "duration_seconds": 900}).json()
        replayed = client.post(f"/api/v1/interviews/{replay['id']}/start").json()
        assert replayed["turns"][0]["problem"]["id"] != first["problem"]["id"], "seen problems are not repeated"
    finally:
        app.dependency_overrides.clear()
        with get_engine().begin() as db:
            db.execute(text("DELETE FROM profiles WHERE id IN (:a,:b)"), {"a": owner, "b": other})
