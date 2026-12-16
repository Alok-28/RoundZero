"""Add durable interview sessions, turns, and workflow checkpoints."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003_interviews"
down_revision = "0002_resume_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "interview_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resume_id", sa.Uuid(), sa.ForeignKey("resumes.id", ondelete="SET NULL")),
        sa.Column("jd_id", sa.Uuid(), sa.ForeignKey("job_descriptions.id", ondelete="SET NULL")),
        sa.Column("mode", sa.String(20), nullable=False),
        sa.Column("role", sa.String(120), nullable=False),
        sa.Column("difficulty", sa.String(20), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("question_budget", sa.Integer(), nullable=False),
        sa.Column("allow_cloud_processing", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(20), nullable=False, server_default="created"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("processing_token", sa.Uuid()),
        sa.Column("processing_started_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("version >= 0", name="ck_interview_version_nonnegative"),
        sa.CheckConstraint("question_budget > 0", name="ck_interview_budget_positive"),
    )
    op.create_index("ix_interviews_user_created", "interview_sessions", ["user_id", "created_at"])
    op.create_table(
        "interview_turns",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text()),
        sa.Column("topic", sa.String(100), nullable=False),
        sa.Column("difficulty", sa.String(20), nullable=False),
        sa.Column("expected_concepts", postgresql.JSONB(), nullable=False),
        sa.Column("client_turn_id", sa.Uuid()),
        sa.Column("asked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("answered_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("session_id", "sequence", name="uq_interview_turn_sequence"),
        sa.UniqueConstraint("session_id", "client_turn_id", name="uq_interview_client_turn"),
    )
    op.create_index("ix_interview_turns_session_sequence", "interview_turns", ["session_id", "sequence"])
    op.create_table(
        "workflow_checkpoints",
        sa.Column("session_id", sa.Uuid(), sa.ForeignKey("interview_sessions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("state", postgresql.JSONB(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    for table in ("interview_sessions", "interview_turns", "workflow_checkpoints"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("workflow_checkpoints")
    op.drop_index("ix_interview_turns_session_sequence", table_name="interview_turns")
    op.drop_table("interview_turns")
    op.drop_index("ix_interviews_user_created", table_name="interview_sessions")
    op.drop_table("interview_sessions")
