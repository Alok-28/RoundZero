"""Coding round: link a turn to a bank problem and keep the candidate's submission."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0007_coding_round"
down_revision = "0006_progress_and_plans"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("interview_turns", sa.Column("problem_id", sa.String(60)))
    op.add_column("interview_turns", sa.Column("submission", postgresql.JSONB()))
    op.create_index("ix_interview_turns_problem", "interview_turns", ["problem_id"])


def downgrade() -> None:
    op.drop_index("ix_interview_turns_problem", table_name="interview_turns")
    op.drop_column("interview_turns", "submission")
    op.drop_column("interview_turns", "problem_id")
