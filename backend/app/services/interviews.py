import json
import threading
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.coding.bank import get_problem
from app.core.config import get_settings
from app.core.db import get_engine
from app.schemas.interview import InterviewCreate, InterviewList, InterviewView, TurnSubmit
from app.services.questions import generate_question
from app.workflows.interview import InterviewState, build_interview_graph, route_answer

INFERENCE_GATE = threading.BoundedSemaphore(max(1, get_settings().max_concurrent_inference))
PROCESSING_TIMEOUT = timedelta(minutes=3)
# Marks a 503 as capacity backpressure that clients may retry; other 503s are real failures.
BUSY_HEADERS = {"Retry-After": "2"}
BUDGETS = {300: 3, 900: 8, 1800: 15}
CODING_BUDGETS = {300: 1, 900: 1, 1800: 2}


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Interview not found")


def _owned_session(db: Connection, session_id: UUID, user_id: UUID, lock: bool = False):
    suffix = " FOR UPDATE" if lock else ""
    row = db.execute(
        text(f"SELECT * FROM interview_sessions WHERE id=:id AND user_id=:user_id{suffix}"),
        {"id": session_id, "user_id": user_id},
    ).mappings().first()
    if row is None:
        raise _not_found()
    return row


def _recover_stale(db: Connection, row) -> None:
    if row["status"] != "processing":
        return
    if row["processing_started_at"] and datetime.now(UTC) - row["processing_started_at"] < PROCESSING_TIMEOUT:
        return
    restored = "active" if row["started_at"] else "created"
    db.execute(
        text("UPDATE interview_sessions SET status=:status, processing_token=NULL, processing_started_at=NULL WHERE id=:id"),
        {"status": restored, "id": row["id"]},
    )


def _view(db: Connection, session_id: UUID, user_id: UUID) -> InterviewView:
    row = _owned_session(db, session_id, user_id)
    turns = db.execute(
        text("""SELECT id,sequence,question,answer,topic,difficulty,asked_at,answered_at,problem_id,submission
            FROM interview_turns WHERE session_id=:id ORDER BY sequence"""),
        {"id": session_id},
    ).mappings().all()
    views = []
    for turn in turns:
        item = {key: value for key, value in dict(turn).items() if key != "problem_id"}
        item["problem"] = get_problem(turn["problem_id"]) if turn["problem_id"] else None
        views.append(item)
    return InterviewView.model_validate({**dict(row), "turns": views})


def get_interview(session_id: UUID, user_id: UUID) -> InterviewView:
    with get_engine().begin() as db:
        row = _owned_session(db, session_id, user_id, lock=True)
        _recover_stale(db, row)
        return _view(db, session_id, user_id)


def list_interviews(user_id: UUID, limit: int, offset: int) -> InterviewList:
    with get_engine().connect() as db:
        ids: Sequence[UUID] = db.execute(
            text("SELECT id FROM interview_sessions WHERE user_id=:user_id ORDER BY created_at DESC,id DESC LIMIT :limit OFFSET :offset"),
            {"user_id": user_id, "limit": limit, "offset": offset},
        ).scalars().all()
        total: int = db.execute(
            text("SELECT count(*) FROM interview_sessions WHERE user_id=:user_id"),
            {"user_id": user_id},
        ).scalar_one()
        return InterviewList(
            items=[_view(db, session_id, user_id) for session_id in ids],
            total=total,
            limit=limit,
            offset=offset,
        )


def _candidate_context(db: Connection, payload: InterviewCreate, user_id: UUID) -> str:
    parts: list[str] = []
    if payload.resume_id:
        row = db.execute(
            text("SELECT a.skills,a.projects,a.experience FROM resume_analysis a JOIN resumes r ON r.id=a.resume_id WHERE r.id=:id AND r.user_id=:user_id"),
            {"id": payload.resume_id, "user_id": user_id},
        ).mappings().first()
        if row is None:
            raise HTTPException(status_code=404, detail="Resume not found")
        parts.append(f"Resume skills: {row['skills']}; projects: {row['projects']}; experience: {row['experience']}")
    if payload.jd_id:
        row = db.execute(
            text("SELECT title,requirements FROM job_descriptions WHERE id=:id AND user_id=:user_id"),
            {"id": payload.jd_id, "user_id": user_id},
        ).mappings().first()
        if row is None:
            raise HTTPException(status_code=404, detail="Job description not found")
        parts.append(f"Job title: {row['title']}; requirements: {row['requirements']}")
    return "\n".join(parts)[:8000]


def create_interview(payload: InterviewCreate, user_id: UUID) -> InterviewView:
    if get_settings().uses_cloud_llm and not payload.allow_cloud_processing:
        raise HTTPException(
            status_code=422,
            detail="This server uses a cloud AI model. Agree to cloud processing to start an interview.",
        )
    session_id = uuid4()
    with get_engine().begin() as db:
        db.execute(text("INSERT INTO profiles (id) VALUES (:id) ON CONFLICT DO NOTHING"), {"id": user_id})
        context = _candidate_context(db, payload, user_id)
        db.execute(
            text("""INSERT INTO interview_sessions
                (id,user_id,resume_id,jd_id,mode,role,difficulty,duration_seconds,question_budget,allow_cloud_processing)
                VALUES (:id,:user_id,:resume_id,:jd_id,:mode,:role,:difficulty,:duration_seconds,:question_budget,:allow_cloud_processing)"""),
            {"id": session_id, "user_id": user_id, **payload.model_dump(),
             "question_budget": (CODING_BUDGETS if payload.mode == "coding" else BUDGETS)[payload.duration_seconds]},
        )
        db.execute(
            text("INSERT INTO workflow_checkpoints (session_id,state,version) VALUES (:id,CAST(:state AS JSONB),0)"),
            {"id": session_id, "state": json.dumps({"candidate_context": context, "followups": 0})},
        )
        return _view(db, session_id, user_id)


def _checkpoint(db: Connection, session_id: UUID) -> dict:
    state: dict = db.execute(
        text("SELECT state FROM workflow_checkpoints WHERE session_id=:id"), {"id": session_id}
    ).scalar_one()
    return dict(state)


def _save_checkpoint(db: Connection, session_id: UUID, state: dict, version: int) -> None:
    db.execute(
        text("UPDATE workflow_checkpoints SET state=CAST(:state AS JSONB),version=:version,updated_at=now() WHERE session_id=:id"),
        {"id": session_id, "state": json.dumps(state), "version": version},
    )


def _generate(state: InterviewState) -> InterviewState:
    settings = get_settings()
    graph = build_interview_graph(lambda request: generate_question(request, settings))
    if route_answer(state)["finish"]:
        return graph.invoke(state)
    if not INFERENCE_GATE.acquire(blocking=False):
        raise HTTPException(status_code=503, detail="Inference is busy; retry shortly", headers=BUSY_HEADERS)
    try:
        return graph.invoke(state)
    finally:
        INFERENCE_GATE.release()


def _release_processing(session_id: UUID, user_id: UUID, token: UUID, fallback_status: str) -> None:
    with get_engine().begin() as db:
        db.execute(
            text("UPDATE interview_sessions SET status=:status,processing_token=NULL,processing_started_at=NULL WHERE id=:id AND user_id=:user_id AND processing_token=:token"),
            {"status": fallback_status, "id": session_id, "user_id": user_id, "token": token},
        )


def start_interview(session_id: UUID, user_id: UUID) -> InterviewView:
    token = uuid4()
    with get_engine().begin() as db:
        row = _owned_session(db, session_id, user_id, lock=True)
        _recover_stale(db, row)
        row = _owned_session(db, session_id, user_id, lock=True)
        if row["status"] in ("active", "completed"):
            return _view(db, session_id, user_id)
        if row["status"] == "processing":
            raise HTTPException(status_code=409, detail="Interview is processing")
        checkpoint = _checkpoint(db, session_id)
        if row["mode"] == "coding":
            from app.services.coding import start_coding  # local import: coding imports this module

            return start_coding(db, row, user_id, checkpoint)
        db.execute(
            text("UPDATE interview_sessions SET status='processing',processing_token=:token,processing_started_at=now() WHERE id=:id"),
            {"id": session_id, "token": token},
        )
        state: InterviewState = {
            "role": row["role"], "mode": row["mode"], "difficulty": row["difficulty"],
            "candidate_context": checkpoint.get("candidate_context", ""),
            "previous_questions": [], "last_answer": None,
            "answered_count": 0, "question_budget": row["question_budget"],
            "elapsed_seconds": 0, "duration_seconds": row["duration_seconds"],
            "allow_cloud_processing": row["allow_cloud_processing"],
            "adaptive_enabled": row["difficulty"] == "adaptive",
        }
    try:
        result = _generate(state)
    except Exception as exc:
        _release_processing(session_id, user_id, token, "created")
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status_code=503, detail="Could not generate a question") from exc
    question = result["next_question"]
    with get_engine().begin() as db:
        row = _owned_session(db, session_id, user_id, lock=True)
        if row["processing_token"] != token:
            raise HTTPException(status_code=409, detail="Interview state changed")
        db.execute(
            text("""INSERT INTO interview_turns (id,session_id,sequence,question,topic,difficulty,expected_concepts)
                VALUES (:id,:session_id,1,:question,:topic,:difficulty,CAST(:concepts AS JSONB))"""),
            {"id": uuid4(), "session_id": session_id, "question": question["question_text"],
             "topic": question["topic"], "difficulty": question["difficulty"],
             "concepts": json.dumps(question["expected_concepts"])},
        )
        db.execute(
            text("UPDATE interview_sessions SET status='active',version=1,started_at=now(),processing_token=NULL,processing_started_at=NULL WHERE id=:id"),
            {"id": session_id},
        )
        _save_checkpoint(db, session_id, _checkpoint(db, session_id), 1)
        return _view(db, session_id, user_id)


def submit_turn(session_id: UUID, user_id: UUID, payload: TurnSubmit) -> InterviewView:
    token = uuid4()
    with get_engine().begin() as db:
        row = _owned_session(db, session_id, user_id, lock=True)
        _recover_stale(db, row)
        row = _owned_session(db, session_id, user_id, lock=True)
        duplicate = db.execute(
            text("SELECT answer FROM interview_turns WHERE session_id=:id AND client_turn_id=:client_id"),
            {"id": session_id, "client_id": payload.client_turn_id},
        ).mappings().first()
        if duplicate is not None:
            if duplicate["answer"] != payload.answer:
                raise HTTPException(status_code=409, detail="Turn ID was already used for another answer")
            return _view(db, session_id, user_id)
        if row["status"] != "active":
            raise HTTPException(status_code=409, detail="Interview is not ready for an answer")
        if row["mode"] == "coding":
            raise HTTPException(status_code=409, detail="Submit code to the coding submission endpoint")
        if row["version"] != payload.expected_version:
            raise HTTPException(status_code=409, detail="Stale interview version; reload session")
        turn = db.execute(
            text("SELECT * FROM interview_turns WHERE session_id=:id ORDER BY sequence DESC LIMIT 1 FOR UPDATE"),
            {"id": session_id},
        ).mappings().first()
        if turn is None or turn["answer"] is not None:
            raise HTTPException(status_code=409, detail="No unanswered question")
        checkpoint = _checkpoint(db, session_id)
        previous_questions: Sequence[str] = db.execute(
            text("SELECT question FROM interview_turns WHERE session_id=:id ORDER BY sequence"),
            {"id": session_id},
        ).scalars().all()
        elapsed = max(0, int((datetime.now(UTC) - row["started_at"]).total_seconds()))
        db.execute(
            text("UPDATE interview_sessions SET status='processing',processing_token=:token,processing_started_at=now() WHERE id=:id"),
            {"id": session_id, "token": token},
        )
        state: InterviewState = {
            "role": row["role"], "mode": row["mode"],
            "difficulty": turn["difficulty"] if row["difficulty"] == "adaptive" else row["difficulty"],
            "candidate_context": checkpoint.get("candidate_context", ""),
            "previous_questions": list(previous_questions),
            "last_answer": payload.answer,
            "expected_concepts": turn["expected_concepts"],
            "current_topic": turn["topic"],
            "followups": checkpoint.get("followups", 0),
            "answered_count": turn["sequence"],
            "question_budget": row["question_budget"],
            "elapsed_seconds": elapsed,
            "duration_seconds": row["duration_seconds"],
            "allow_cloud_processing": row["allow_cloud_processing"],
            "adaptive_enabled": row["difficulty"] == "adaptive",
        }
    try:
        result = _generate(state)
    except Exception as exc:
        _release_processing(session_id, user_id, token, "active")
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status_code=503, detail="Could not process answer; retry") from exc
    finish = result["decision"]["finish"]
    question = result.get("next_question")
    with get_engine().begin() as db:
        row = _owned_session(db, session_id, user_id, lock=True)
        if row["processing_token"] != token:
            raise HTTPException(status_code=409, detail="Interview state changed")
        checkpoint = _checkpoint(db, session_id)
        db.execute(
            text("UPDATE interview_turns SET answer=:answer,client_turn_id=:client_id,answered_at=now() WHERE id=:turn_id AND answer IS NULL"),
            {"answer": payload.answer, "client_id": payload.client_turn_id, "turn_id": turn["id"]},
        )
        if question is not None and not finish:
            db.execute(
                text("""INSERT INTO interview_turns (id,session_id,sequence,question,topic,difficulty,expected_concepts)
                    VALUES (:id,:session_id,:sequence,:question,:topic,:difficulty,CAST(:concepts AS JSONB))"""),
                {"id": uuid4(), "session_id": session_id, "sequence": turn["sequence"] + 1,
                 "question": question["question_text"], "topic": question["topic"],
                 "difficulty": question["difficulty"], "concepts": json.dumps(question["expected_concepts"])},
            )
            checkpoint["followups"] = (
                checkpoint.get("followups", 0) + 1
                if question["topic"].casefold() == turn["topic"].casefold()
                else 0
            )
        status = "completed" if finish else "active"
        db.execute(
            text("""UPDATE interview_sessions SET status=:status,version=version+1,
                ended_at=CASE WHEN :finish THEN now() ELSE ended_at END,
                processing_token=NULL,processing_started_at=NULL WHERE id=:id"""),
            {"status": status, "finish": finish, "id": session_id},
        )
        _save_checkpoint(db, session_id, checkpoint, row["version"] + 1)
        return _view(db, session_id, user_id)


def finish_interview(session_id: UUID, user_id: UUID) -> InterviewView:
    with get_engine().begin() as db:
        row = _owned_session(db, session_id, user_id, lock=True)
        _recover_stale(db, row)
        row = _owned_session(db, session_id, user_id, lock=True)
        if row["status"] == "completed":
            return _view(db, session_id, user_id)
        if row["status"] == "processing":
            raise HTTPException(status_code=409, detail="Interview is processing")
        db.execute(
            text("UPDATE interview_sessions SET status='completed',version=version+1,ended_at=now() WHERE id=:id"),
            {"id": session_id},
        )
        checkpoint = _checkpoint(db, session_id)
        _save_checkpoint(db, session_id, checkpoint, row["version"] + 1)
        return _view(db, session_id, user_id)


def delete_interview(session_id: UUID, user_id: UUID) -> None:
    with get_engine().begin() as db:
        result = db.execute(
            text("DELETE FROM interview_sessions WHERE id=:id AND user_id=:user_id"),
            {"id": session_id, "user_id": user_id},
        )
        if result.rowcount == 0:
            raise _not_found()
