"""Add user-owned resumes, analysis, and job descriptions."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_resume_jobs"
down_revision = "0001_initial_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resumes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_resumes_user_created", "resumes", ["user_id", "created_at"])
    op.create_table(
        "resume_analysis",
        sa.Column("resume_id", sa.Uuid(), sa.ForeignKey("resumes.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("skills", postgresql.JSONB(), nullable=False),
        sa.Column("projects", postgresql.JSONB(), nullable=False),
        sa.Column("experience", postgresql.JSONB(), nullable=False),
        sa.Column("model_version", sa.String(60), nullable=False),
    )
    op.create_table(
        "job_descriptions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("requirements", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_jobs_user_created", "job_descriptions", ["user_id", "created_at"])
    for table in ("profiles", "resumes", "resume_analysis", "job_descriptions"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.execute("ALTER TABLE profiles DISABLE ROW LEVEL SECURITY")
    op.drop_index("ix_jobs_user_created", table_name="job_descriptions")
    op.drop_table("job_descriptions")
    op.drop_table("resume_analysis")
    op.drop_index("ix_resumes_user_created", table_name="resumes")
    op.drop_table("resumes")
