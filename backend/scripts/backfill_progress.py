"""Idempotently derive Day 10 data from previously ready reports."""

from sqlalchemy import text

from app.core.db import get_engine
from app.services.progress import sync_session_progress


def main() -> None:
    with get_engine().connect() as db:
        sessions = db.execute(
            text("""SELECT r.session_id,s.user_id FROM interview_reports r
                JOIN interview_sessions s ON s.id=r.session_id WHERE r.status='ready'"""),
        ).all()
    for session_id, user_id in sessions:
        with get_engine().begin() as db:
            sync_session_progress(db, session_id, user_id)
    print(f"Ready reports synchronized: {len(sessions)}")


if __name__ == "__main__":
    main()
