"""Opt-in pgvector search test using the curated public notes."""

import os
from pathlib import Path

import pytest
from sqlalchemy import text

from app.core.db import get_engine
from app.rag.knowledge import ingest_notes, retrieve

pytestmark = pytest.mark.skipif(
    os.getenv("ROUNDZERO_RUN_REAL_RAG_TESTS") != "1",
    reason="Requires pgvector database and the local MiniLM model",
)


def test_ingest_is_idempotent_and_search_is_grounded() -> None:
    path = Path(__file__).resolve().parents[2] / "knowledge_base" / "curated_notes.json"
    total, _ = ingest_notes(path)
    assert total == 8
    assert ingest_notes(path) == (8, 0)

    relevant = retrieve("How do I investigate a slow SQL query using indexes?", "sql")
    assert relevant
    assert relevant[0].title == "SQL indexes and query plans"
    assert relevant[0].source_url.startswith("https://www.postgresql.org/")
    assert all(item.topic == "sql" for item in relevant)
    assert retrieve("What is a quantum spaceship made of?", "sql") == []
    with get_engine().connect() as db:
        assert db.execute(text("SELECT relrowsecurity FROM pg_class WHERE relname='knowledge_chunks'")).scalar_one()
