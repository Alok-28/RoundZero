"""Coding rounds: pick problems from the candidate's profile and record in-browser test results.

Code runs in the candidate's browser (Pyodide for Python, a Web Worker for JavaScript), so the server
never executes untrusted code. Results are therefore self-reported; the server checks that they are
consistent with the problem, and the report labels them as browser-run practice results.
"""

import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.coding.bank import Difficulty, get_problem, next_difficulty, select_problem
from app.core.db import get_engine
from app.schemas.coding import CodingSubmit, Problem
from app.schemas.interview import InterviewView
from app.services.interviews import (
    _checkpoint,
    _owned_session,
    _recover_stale,
    _save_checkpoint,
    _view,
)

WEAK_SCORE = 70.0


def _profile_signals(db: Connection, user_id: UUID) -> tuple[set[str], set[str], set[str]]:
    """Problems already seen, topics scoring below WEAK_SCORE, and topics practised at all."""
    seen: set[str] = set(db.execute(
        text("""SELECT DISTINCT t.problem_id FROM interview_turns t JOIN interview_sessions s ON s.id=t.session_id
            WHERE s.user_id=:user_id AND t.problem_id IS NOT NULL"""),
        {"user_id": user_id},
    ).scalars())
    averages = db.execute(
        text("SELECT skill, avg(score) AS score FROM skill_progress WHERE user_id=:user_id GROUP BY skill"),
        {"user_id": user_id},
    ).mappings().all()
    weak = {row["skill"] for row in averages if row["score"] < WEAK_SCORE}
    practised = {row["skill"] for row in averages}
    return seen, weak, practised


def _pick(db: Connection, row, user_id: UUID, context: str, difficulty: Difficulty, sequence: int) -> Problem:
    seen, weak, practised = _profile_signals(db, user_id)
    in_session = db.execute(
        text("SELECT problem_id, topic FROM interview_turns WHERE session_id=:id AND problem_id IS NOT NULL"),
        {"id": row["id"]},
    ).mappings().all()
    return select_problem(
        role=row["role"], context=context, difficulty=difficulty,
        exclude=seen | {item["problem_id"] for item in in_session},
        weak_topics=weak, practised_topics=practised,
        avoid_topics={item["topic"] for item in in_session},
        seed=(row["id"].int + sequence) % (2**32),
    )


def _insert_problem_turn(db: Connection, session_id: UUID, sequence: int, problem: Problem) -> None:
    db.execute(
        text("""INSERT INTO interview_turns (id,session_id,sequence,question,topic,difficulty,expected_concepts,problem_id)
            VALUES (:id,:session_id,:sequence,:question,:topic,:difficulty,CAST(:concepts AS JSONB),:problem_id)"""),
        {"id": uuid4(), "session_id": session_id, "sequence": sequence,
         "question": f"{problem.title}: {problem.statement}"[:1000], "topic": problem.topic,
         "difficulty": problem.difficulty, "problem_id": problem.id,
         "concepts": json.dumps([f"time {problem.complexity.time}", f"space {problem.complexity.space}", *problem.tags[:6]])},
    )


def start_coding(db: Connection, row, user_id: UUID, checkpoint: dict) -> InterviewView:
    """Called by start_interview inside its transaction, with the session row locked."""
    difficulty: Difficulty = "medium" if row["difficulty"] == "adaptive" else row["difficulty"]
    problem = _pick(db, row, user_id, checkpoint.get("candidate_context", ""), difficulty, 1)
    _insert_problem_turn(db, row["id"], 1, problem)
    db.execute(
        text("UPDATE interview_sessions SET status='active',version=1,started_at=now(),processing_token=NULL,processing_started_at=NULL WHERE id=:id"),
        {"id": row["id"]},
    )
    _save_checkpoint(db, row["id"], checkpoint, 1)
    return _view(db, row["id"], user_id)


def _check_results(payload: CodingSubmit, problem: Problem) -> None:
    results = payload.results
    indices = [case.index for case in results.cases]
    if results.total != len(problem.tests):
        raise HTTPException(status_code=422, detail="Results do not match this problem's tests")
    if len(set(indices)) != len(indices) or any(index >= results.total for index in indices) or len(indices) != results.total:
        raise HTTPException(status_code=422, detail="Results must list every test exactly once")
    if results.passed != sum(case.passed for case in results.cases):
        raise HTTPException(status_code=422, detail="Passed count does not match the test results")


def answer_text(payload: CodingSubmit) -> str:
    """The text the reviewer quotes from: explanation first, then the code."""
    parts = []
    if payload.approach.strip():
        parts.append(f"Approach: {payload.approach.strip()}")
    if payload.complexity_answer.strip():
        parts.append(f"Complexity: {payload.complexity_answer.strip()}")
    parts.append(f"Code ({payload.language}):\n{payload.code}")
    return "\n\n".join(parts)


def submit_coding(session_id: UUID, user_id: UUID, payload: CodingSubmit) -> InterviewView:
    with get_engine().begin() as db:
        row = _owned_session(db, session_id, user_id, lock=True)
        _recover_stale(db, row)
        row = _owned_session(db, session_id, user_id, lock=True)
        duplicate = db.execute(
            text("SELECT submission FROM interview_turns WHERE session_id=:id AND client_turn_id=:client_id"),
            {"id": session_id, "client_id": payload.client_turn_id},
        ).mappings().first()
        if duplicate is not None:
            if (duplicate["submission"] or {}).get("code") != payload.code:
                raise HTTPException(status_code=409, detail="Turn ID was already used for another submission")
            return _view(db, session_id, user_id)
        if row["mode"] != "coding":
            raise HTTPException(status_code=409, detail="This interview is not a coding round")
        if row["status"] != "active":
            raise HTTPException(status_code=409, detail="Interview is not ready for a submission")
        if row["version"] != payload.expected_version:
            raise HTTPException(status_code=409, detail="Stale interview version; reload session")
        turn = db.execute(
            text("SELECT * FROM interview_turns WHERE session_id=:id ORDER BY sequence DESC LIMIT 1 FOR UPDATE"),
            {"id": session_id},
        ).mappings().first()
        if turn is None or turn["answer"] is not None or not turn["problem_id"]:
            raise HTTPException(status_code=409, detail="No open problem")
        problem = get_problem(turn["problem_id"])
        if problem is None:
            raise HTTPException(status_code=409, detail="This problem is no longer available")
        _check_results(payload, problem)
        submission = payload.model_dump(mode="json", exclude={"client_turn_id", "expected_version"})
        db.execute(
            text("""UPDATE interview_turns SET answer=:answer,submission=CAST(:submission AS JSONB),
                client_turn_id=:client_id,answered_at=now() WHERE id=:turn_id AND answer IS NULL"""),
            {"answer": answer_text(payload), "submission": json.dumps(submission),
             "client_id": payload.client_turn_id, "turn_id": turn["id"]},
        )
        elapsed = (datetime.now(UTC) - row["started_at"]).total_seconds() if row["started_at"] else 0
        finish = turn["sequence"] >= row["question_budget"] or elapsed >= row["duration_seconds"]
        if not finish:
            current: Difficulty = turn["difficulty"]
            difficulty = (
                next_difficulty(current, payload.results.passed, payload.results.total, payload.hints_used)
                if row["difficulty"] == "adaptive" else row["difficulty"]
            )
            context = _checkpoint(db, session_id).get("candidate_context", "")
            _insert_problem_turn(db, session_id, turn["sequence"] + 1, _pick(db, row, user_id, context, difficulty, turn["sequence"] + 1))
        db.execute(
            text("""UPDATE interview_sessions SET status=:status,version=version+1,
                ended_at=CASE WHEN :finish THEN now() ELSE ended_at END WHERE id=:id"""),
            {"status": "completed" if finish else "active", "finish": finish, "id": session_id},
        )
        _save_checkpoint(db, session_id, _checkpoint(db, session_id), row["version"] + 1)
        return _view(db, session_id, user_id)
