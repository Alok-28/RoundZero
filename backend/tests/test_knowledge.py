import pytest
from pydantic import ValidationError

from app.rag.knowledge import KnowledgeNote, chunk_text


def test_chunking_has_overlap_without_tiny_duplicate_tail() -> None:
    words = " ".join(f"word{i}" for i in range(650))
    chunks = chunk_text(words, target_words=360, overlap_words=40)
    assert [len(chunk.split()) for chunk in chunks] == [360, 330]
    assert chunks[0].split()[-40:] == chunks[1].split()[:40]


def test_knowledge_note_requires_source_and_content() -> None:
    with pytest.raises(ValidationError):
        KnowledgeNote(title="bad", source_url="file:///private", license="", topic="sql", content="short")


def test_invalid_chunk_sizes_rejected() -> None:
    with pytest.raises(ValueError):
        chunk_text("hello", target_words=40, overlap_words=40)
