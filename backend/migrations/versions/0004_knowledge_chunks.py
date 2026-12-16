"""Add curated knowledge chunks with exact pgvector search."""

import sqlalchemy as sa
from alembic import op

revision = "0004_knowledge_chunks"
down_revision = "0003_interviews"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public")
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("license", sa.String(100), nullable=False),
        sa.Column("topic", sa.String(80), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("model_id", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("content_hash", name="uq_knowledge_content_hash"),
    )
    op.execute("ALTER TABLE knowledge_chunks ADD COLUMN embedding vector(384) NOT NULL")
    op.create_index("ix_knowledge_topic", "knowledge_chunks", ["topic"])
    op.execute("ALTER TABLE knowledge_chunks ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_knowledge_topic", table_name="knowledge_chunks")
    op.drop_table("knowledge_chunks")
