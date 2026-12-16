"""Read-only check that the expected private tables have RLS enabled."""

from sqlalchemy import create_engine, text

from app.core.config import get_settings

TABLES = {
    "profiles",
    "resumes",
    "resume_analysis",
    "job_descriptions",
    "interview_sessions",
    "interview_turns",
    "workflow_checkpoints",
    "knowledge_chunks",
    "evaluations",
    "interview_reports",
    "skill_progress",
    "study_plans",
}


def main() -> None:
    engine = create_engine(get_settings().database_url)
    try:
        with engine.connect() as connection:
            rows = connection.execute(
                text("SELECT relname, relrowsecurity FROM pg_class WHERE relname = ANY(:tables)"),
                {"tables": list(TABLES)},
            ).all()
    finally:
        engine.dispose()
    result = {name: enabled for name, enabled in rows}
    if set(result) != TABLES or not all(result.values()):
        raise SystemExit("Schema or RLS verification failed")
    print("All private tables exist with RLS enabled")


if __name__ == "__main__":
    main()
