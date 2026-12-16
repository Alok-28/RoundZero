import json
from collections import defaultdict
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.db import get_engine
from app.schemas.progress import (
    ProgressView,
    RecurringGap,
    SkillPoint,
    SkillSummary,
    StudyPlanView,
    StudyTask,
)


def _average(points: list[tuple[float, int]]) -> float:
    return round(sum(score * count for score, count in points) / sum(count for _, count in points), 1)


def _clean_concept(value: str) -> str:
    return " ".join(value.split())[:160]


def _gap_counts(rows: list[dict]) -> list[RecurringGap]:
    sessions: dict[str, set[UUID]] = defaultdict(set)
    labels: dict[str, str] = {}
    for row in rows:
        for raw in row["missing_concepts"]:
            if not isinstance(raw, str):
                continue
            concept = _clean_concept(raw)
            if not concept:
                continue
            key = concept.casefold()
            labels.setdefault(key, concept)
            sessions[key].add(row["session_id"])
    return sorted(
        [RecurringGap(concept=labels[key], session_count=len(ids)) for key, ids in sessions.items() if len(ids) >= 2],
        key=lambda gap: (-gap.session_count, gap.concept.casefold()),
    )


def _evaluated_gaps(db: Connection, user_id: UUID) -> list[dict]:
    return [dict(row) for row in db.execute(
        text("""SELECT s.id AS session_id,t.topic,e.missing_concepts,e.source_ids
            FROM evaluations e JOIN interview_turns t ON t.id=e.turn_id
            JOIN interview_sessions s ON s.id=t.session_id
            JOIN interview_reports r ON r.session_id=s.id
            WHERE s.user_id=:user_id AND r.status='ready' AND e.evidence->>'score' IS NOT NULL"""),
        {"user_id": user_id},
    ).mappings()]


def sync_session_progress(db: Connection, session_id: UUID, user_id: UUID) -> None:
    """Materialize derived progress after a ready report; caller owns one transaction."""
    rows = [dict(row) for row in db.execute(
        text("""SELECT t.topic,e.evidence,e.missing_concepts,e.source_ids
            FROM evaluations e JOIN interview_turns t ON t.id=e.turn_id
            JOIN interview_sessions s ON s.id=t.session_id
            JOIN interview_reports r ON r.session_id=s.id
            WHERE s.id=:session_id AND s.user_id=:user_id AND r.status='ready'"""),
        {"session_id": session_id, "user_id": user_id},
    ).mappings()]
    scored = [row for row in rows if row["evidence"].get("score") is not None]
    by_skill: dict[str, list[tuple[float, int]]] = defaultdict(list)
    for row in scored:
        by_skill[row["topic"].strip()[:100]].append((float(row["evidence"]["score"]), 1))
    for skill, points in by_skill.items():
        db.execute(
            text("""INSERT INTO skill_progress(id,user_id,session_id,skill,score,sample_count,created_at)
                SELECT :id,:user_id,:session_id,:skill,:score,:sample_count,COALESCE(s.ended_at,now())
                FROM interview_sessions s WHERE s.id=:session_id AND s.user_id=:user_id
                ON CONFLICT(session_id,skill) DO UPDATE SET score=EXCLUDED.score,sample_count=EXCLUDED.sample_count"""),
            {"id": uuid4(), "user_id": user_id, "session_id": session_id, "skill": skill,
             "score": _average(points), "sample_count": len(points)},
        )
    historic = _evaluated_gaps(db, user_id)
    recurring = {gap.concept.casefold(): gap for gap in _gap_counts(historic)}
    source_ids = {UUID(value) for row in scored for value in row["source_ids"]}
    source_rows = db.execute(
        text("SELECT id,title,source_url FROM knowledge_chunks WHERE id = ANY(:ids)"),
        {"ids": list(source_ids)},
    ).mappings().all() if source_ids else []
    sources = {row["id"]: row for row in source_rows}
    candidates = []
    seen: set[str] = set()
    for row in scored:
        for raw in row["missing_concepts"]:
            if not isinstance(raw, str):
                continue
            concept = _clean_concept(raw)
            key = concept.casefold()
            if not key or key in seen:
                continue
            seen.add(key)
            source = next((sources[UUID(value)] for value in row["source_ids"] if UUID(value) in sources), None)
            candidates.append((1 if key in recurring else 0, concept, row["topic"].strip()[:100], source))
    candidates.sort(key=lambda item: (-item[0], item[1].casefold()))
    tasks = [StudyTask(
        skill=skill, concept=concept,
        action=f"Review {concept}, explain it in your own words, then answer one {skill} practice question.",
        source_title=source["title"] if source else None,
        source_url=source["source_url"] if source else None,
    ) for _, concept, skill, source in candidates[:3]]
    if not tasks and by_skill:
        weakest = min(by_skill, key=lambda skill: _average(by_skill[skill]))
        tasks = [StudyTask(skill=weakest, concept="Practice depth",
                           action=f"Practice one {weakest} question, then compare your answer with the report feedback.")]
    if not scored:
        recommendation = "Complete another interview with specific, verifiable answers to unlock a study plan."
    else:
        weakest = min(by_skill, key=lambda skill: _average(by_skill[skill]))
        recommendation = f"Next session: focus on {weakest}; explain your reasoning and give one concrete example."
    payload = {"tasks": [task.model_dump() for task in tasks], "recommendation": recommendation,
               "assessed_answers": len(scored)}
    db.execute(
        text("""INSERT INTO study_plans(id,user_id,session_id,tasks)
            VALUES (:id,:user_id,:session_id,CAST(:tasks AS JSONB))
            ON CONFLICT(session_id) DO UPDATE SET tasks=EXCLUDED.tasks,updated_at=now()"""),
        {"id": uuid4(), "user_id": user_id, "session_id": session_id, "tasks": json.dumps(payload)},
    )


def get_progress(user_id: UUID) -> ProgressView:
    with get_engine().connect() as db:
        rows = db.execute(
            text("""SELECT session_id,skill,score,sample_count,created_at FROM skill_progress
                WHERE user_id=:user_id ORDER BY created_at,session_id"""),
            {"user_id": user_id},
        ).mappings().all()
        gaps = _gap_counts(_evaluated_gaps(db, user_id))
    groups: dict[str, list[SkillPoint]] = defaultdict(list)
    for row in rows:
        groups[row["skill"]].append(SkillPoint(session_id=row["session_id"], score=row["score"],
                                              sample_count=row["sample_count"], created_at=row["created_at"]))
    skills = [SkillSummary(skill=skill,
                           average_score=_average([(point.score, point.sample_count) for point in history]),
                           sample_count=sum(point.sample_count for point in history), history=history)
              for skill, history in sorted(groups.items())]
    all_points = [(row["score"], row["sample_count"]) for row in rows]
    return ProgressView(overall_average=_average(all_points) if all_points else None,
                        assessed_answers=sum(count for _, count in all_points), skills=skills,
                        recurring_gaps=gaps[:10])


def get_coach_plan(user_id: UUID) -> StudyPlanView:
    with get_engine().connect() as db:
        row = db.execute(
            text("""SELECT p.session_id,p.tasks,p.created_at FROM study_plans p
                JOIN interview_sessions s ON s.id=p.session_id
                WHERE p.user_id=:user_id AND s.user_id=:user_id
                ORDER BY s.ended_at DESC NULLS LAST,p.created_at DESC LIMIT 1"""),
            {"user_id": user_id},
        ).mappings().first()
    if row is None:
        return StudyPlanView(status="empty", recommendation="Finish an interview and open its report to create a study plan.", tasks=[])
    payload = row["tasks"]
    return StudyPlanView(status="ready", session_id=row["session_id"], created_at=row["created_at"],
                         assessed_answers=payload.get("assessed_answers", 0),
                         recommendation=payload.get("recommendation", ""), tasks=payload.get("tasks", []))
