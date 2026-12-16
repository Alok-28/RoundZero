import json
import re
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import text

from app.coding.bank import get_problem
from app.core.db import get_engine
from app.rag.knowledge import retrieve
from app.schemas.report import CodingSummary, QuestionReport, ReportView, SourceView
from app.services.evaluation import RUBRIC_VERSION, evaluate_answer, evaluate_coding, source_ids
from app.services.interviews import _owned_session
from app.services.progress import sync_session_progress

STALE_AFTER = timedelta(minutes=10)


def _topic_for_retrieval(topic: str, question: str) -> str | None:
    value = f"{topic} {question}".casefold()
    if any(word in value for word in ("sql", "database", "postgres", "query", "index")):
        return "sql"
    if "python" in value:
        return "python"
    if any(word in value for word in ("algorithm", "sorting", "search", "data structure", "binary")):
        return "dsa"
    if any(word in value for word in ("machine learning", "model", "classification", "precision", "recall")) or re.search(r"\b(ai|ml)\b", value):
        return "ai_ml"
    return None


def _coding_summary(problem_id: str | None, submission: dict | None) -> CodingSummary | None:
    if not problem_id or not submission:
        return None
    problem = get_problem(problem_id)
    return CodingSummary(
        problem_title=problem.title if problem else problem_id, language=submission["language"], code=submission["code"],
        passed=submission["results"]["passed"], total=submission["results"]["total"],
        hints_used=submission.get("hints_used", 0),
        optimal_time=problem.complexity.time if problem else None, optimal_space=problem.complexity.space if problem else None,
    )


def _read_report(db, session_id: UUID) -> ReportView:
    row = db.execute(
        text("SELECT overall_score,summary,status FROM interview_reports WHERE session_id=:id"),
        {"id": session_id},
    ).mappings().one()
    summary = row["summary"]
    questions = []
    if row["status"] == "ready":
        evaluations = db.execute(
            text("""SELECT t.id AS turn_id,t.sequence,t.question,t.topic,t.problem_id,t.submission,e.scores,e.evidence,
                e.feedback,e.strengths,e.missing_concepts,e.suggested_answer,e.source_ids
                FROM evaluations e JOIN interview_turns t ON t.id=e.turn_id
                WHERE t.session_id=:id ORDER BY t.sequence"""),
            {"id": session_id},
        ).mappings().all()
        all_ids = {UUID(source_id) for item in evaluations for source_id in item["source_ids"]}
        source_rows = db.execute(
            text("SELECT id,title,source_url FROM knowledge_chunks WHERE id = ANY(:ids)"),
            {"ids": list(all_ids)},
        ).mappings().all() if all_ids else []
        sources = {source["id"]: SourceView(id=source["id"], title=source["title"], url=source["source_url"]) for source in source_rows}
        for item in evaluations:
            questions.append(QuestionReport(
                turn_id=item["turn_id"], sequence=item["sequence"], question=item["question"],
                topic=item["topic"], score=item["evidence"].get("score"), scores=item["scores"],
                evidence_quotes=item["evidence"].get("quotes", []), strengths=item["strengths"],
                missing_concepts=item["missing_concepts"], feedback=item["feedback"],
                suggested_answer=item["suggested_answer"],
                sources=[sources[UUID(source_id)] for source_id in item["source_ids"] if UUID(source_id) in sources],
                uncertainty=item["evidence"].get("uncertainty"),
                coding=_coding_summary(item["problem_id"], item["submission"]),
            ))
    return ReportView(session_id=session_id, status=row["status"], overall_score=row["overall_score"],
                      sample_count=summary.get("sample_count", 0), summary=summary.get("text", ""), questions=questions)


def get_report(session_id: UUID, user_id: UUID, retry: bool = False) -> ReportView:
    with get_engine().begin() as db:
        session = _owned_session(db, session_id, user_id, lock=True)
        if session["status"] != "completed":
            raise HTTPException(status_code=409, detail="Finish the interview before opening its report")
        existing: Mapping[Any, Any] | None = db.execute(
            text("SELECT status,processing_started_at FROM interview_reports WHERE session_id=:id FOR UPDATE"),
            {"id": session_id},
        ).mappings().first()
        if existing and existing["status"] == "ready":
            return _read_report(db, session_id)
        if existing and existing["status"] == "pending" and existing["processing_started_at"]:
            if datetime.now(UTC) - existing["processing_started_at"] < STALE_AFTER:
                return _read_report(db, session_id)
            db.execute(text("UPDATE interview_reports SET status='failed',processing_started_at=NULL WHERE session_id=:id"), {"id": session_id})
            existing = {"status": "failed"}
        if existing and existing["status"] == "failed" and not retry:
            return _read_report(db, session_id)
        if existing:
            db.execute(text("""UPDATE interview_reports SET status='pending',processing_started_at=now(),
                summary='{}'::jsonb,overall_score=NULL,updated_at=now() WHERE session_id=:id"""), {"id": session_id})
        else:
            db.execute(text("""INSERT INTO interview_reports(id,session_id,summary,status,processing_started_at)
                VALUES (:id,:session_id,'{}'::jsonb,'pending',now())"""), {"id": uuid4(), "session_id": session_id})
        turns = db.execute(
            text("""SELECT id,question,answer,topic,expected_concepts,problem_id,submission FROM interview_turns
                WHERE session_id=:id AND answer IS NOT NULL ORDER BY sequence"""),
            {"id": session_id},
        ).mappings().all()
        mode = session["mode"]
        allow_cloud = session["allow_cloud_processing"]

    try:
        results: list[tuple[Any, list, Any]] = []
        for turn in turns:
            problem = get_problem(turn["problem_id"]) if turn["problem_id"] else None
            if problem is not None and turn["submission"]:
                results.append((turn, [], evaluate_coding(problem, turn["submission"], turn["answer"], allow_cloud)))
                continue
            topic = _topic_for_retrieval(turn["topic"], turn["question"]) if mode == "technical" else None
            sources = retrieve(f"{turn['question']} {' '.join(turn['expected_concepts'])}"[:2000], topic) if topic else []
            evaluated = evaluate_answer(mode, turn["question"], turn["answer"], turn["expected_concepts"], sources, allow_cloud)
            results.append((turn, sources, evaluated))
        valid_scores = [item[2].score for item in results if item[2].score is not None]
        overall = round(sum(valid_scores) / len(valid_scores), 1) if valid_scores else None
        if not turns:
            summary_text = "No answered questions to assess."
        elif not valid_scores:
            summary_text = "Answers were saved, but there is insufficient evidence for a coaching score."
        else:
            summary_text = f"{len(valid_scores)} of {len(turns)} answers assessed. Review each question for evidence and study actions."
        summary = {"text": summary_text, "sample_count": len(valid_scores)}
        with get_engine().begin() as db:
            _owned_session(db, session_id, user_id, lock=True)
            for turn, _sources, evaluated in results:
                output = evaluated.output
                db.execute(
                    text("""INSERT INTO evaluations
                        (id,turn_id,rubric_version,scores,evidence,feedback,strengths,missing_concepts,
                         suggested_answer,source_ids,model_version)
                        VALUES (:id,:turn_id,:rubric_version,CAST(:scores AS JSONB),CAST(:evidence AS JSONB),
                         :feedback,CAST(:strengths AS JSONB),CAST(:missing_concepts AS JSONB),:suggested_answer,
                         CAST(:source_ids AS JSONB),:model_version)
                        ON CONFLICT (turn_id) DO UPDATE SET scores=EXCLUDED.scores,evidence=EXCLUDED.evidence,
                        feedback=EXCLUDED.feedback,strengths=EXCLUDED.strengths,
                        missing_concepts=EXCLUDED.missing_concepts,suggested_answer=EXCLUDED.suggested_answer,
                        source_ids=EXCLUDED.source_ids,model_version=EXCLUDED.model_version"""),
                    {"id": uuid4(), "turn_id": turn["id"], "rubric_version": RUBRIC_VERSION,
                     "scores": json.dumps(evaluated.scores),
                     "evidence": json.dumps({"quotes": output.evidence_quotes, "score": evaluated.score, "uncertainty": output.uncertainty}),
                     "feedback": output.feedback, "strengths": json.dumps(output.strengths),
                     "missing_concepts": json.dumps(output.missing_concepts),
                     "suggested_answer": output.suggested_answer,
                     "source_ids": json.dumps(source_ids(output)), "model_version": evaluated.model},
                )
            db.execute(
                text("""UPDATE interview_reports SET status='ready',overall_score=:score,summary=CAST(:summary AS JSONB),
                    processing_started_at=NULL,updated_at=now() WHERE session_id=:id"""),
                {"id": session_id, "score": overall, "summary": json.dumps(summary)},
            )
            sync_session_progress(db, session_id, user_id)
            return _read_report(db, session_id)
    except Exception:
        with get_engine().begin() as db:
            db.execute(text("""UPDATE interview_reports SET status='failed',processing_started_at=NULL,
                summary=CAST(:summary AS JSONB),updated_at=now() WHERE session_id=:id AND status='pending'"""),
                {"id": session_id, "summary": json.dumps({"text": "Report generation failed. Retry when local models are available.", "sample_count": 0})},
            )
            return _read_report(db, session_id)
