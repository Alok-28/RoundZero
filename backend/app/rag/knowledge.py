import hashlib
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import get_engine

DIMENSIONS = 384
TOPICS = {"python", "sql", "dsa", "ai_ml"}
MODEL_CACHE = Path(__file__).resolve().parents[2] / ".models" / "embeddings"


class KnowledgeNote(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    source_url: HttpUrl
    license: str = Field(min_length=3, max_length=100)
    topic: str
    content: str = Field(min_length=40, max_length=20_000)


class RetrievedChunk(BaseModel):
    id: UUID
    title: str
    source_url: str
    license: str
    topic: str
    content: str
    distance: float


def chunk_text(content: str, target_words: int = 360, overlap_words: int = 40) -> list[str]:
    if target_words < 1 or overlap_words < 0 or overlap_words >= target_words:
        raise ValueError("Invalid chunk sizing")
    words = content.split()
    if not words:
        return []
    chunks = []
    step = target_words - overlap_words
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start : start + target_words]))
        if start + target_words >= len(words):
            break
    return chunks


@lru_cache(maxsize=1)
def load_embedder():
    from sentence_transformers import SentenceTransformer

    MODEL_CACHE.mkdir(parents=True, exist_ok=True)
    return SentenceTransformer(get_settings().embedding_model, cache_folder=str(MODEL_CACHE), device="cpu")


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts or any(not value.strip() or len(value) > 20_000 for value in texts):
        raise ValueError("Invalid embedding input")
    vectors = load_embedder().encode(texts, normalize_embeddings=True, show_progress_bar=False)
    result = [vector.tolist() for vector in vectors]
    if any(len(vector) != DIMENSIONS or not all(math.isfinite(value) for value in vector) for vector in result):
        raise RuntimeError("Invalid embedding output")
    return result


def _vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(str(value) for value in vector) + "]"


def ingest_notes(path: Path) -> tuple[int, int]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("Knowledge file must be a list")
    notes = [KnowledgeNote.model_validate(item) for item in raw]
    if any(note.topic not in TOPICS for note in notes):
        raise ValueError("Unsupported knowledge topic")
    rows = []
    for note in notes:
        for content in chunk_text(note.content):
            rows.append((note, content, hashlib.sha256(content.encode("utf-8")).hexdigest()))
    if not rows:
        return 0, 0
    model_id = get_settings().embedding_model
    hashes = [row[2] for row in rows]
    with get_engine().connect() as db:
        existing: dict[str, str] = dict(db.execute(text("SELECT content_hash,model_id FROM knowledge_chunks WHERE content_hash = ANY(:hashes)"), {"hashes": hashes}).all())
    pending = [row for row in rows if existing.get(row[2]) != model_id]
    if not pending:
        return len(rows), 0
    vectors = embed_texts([row[1] for row in pending])
    inserted = 0
    with get_engine().begin() as db:
        for (note, content, content_hash), vector in zip(pending, vectors, strict=True):
            result = db.execute(
                text("""INSERT INTO knowledge_chunks
                    (id,source_url,title,license,topic,content,content_hash,model_id,embedding)
                    VALUES (:id,:source_url,:title,:license,:topic,:content,:content_hash,:model_id,CAST(:embedding AS vector(384)))
                    ON CONFLICT (content_hash) DO UPDATE SET
                    source_url=EXCLUDED.source_url,title=EXCLUDED.title,license=EXCLUDED.license,
                    topic=EXCLUDED.topic,model_id=EXCLUDED.model_id,embedding=EXCLUDED.embedding"""),
                {"id": uuid4(), "source_url": str(note.source_url), "title": note.title,
                 "license": note.license, "topic": note.topic, "content": content,
                 "content_hash": content_hash, "model_id": model_id,
                 "embedding": _vector_literal(vector)},
            )
            inserted += result.rowcount
    return len(rows), inserted


def retrieve(query: str, topic: str, limit: int = 5, max_distance: float | None = None) -> list[RetrievedChunk]:
    if not query.strip() or len(query) > 2000:
        raise ValueError("Query must be 1–2000 characters")
    if topic not in TOPICS or not 1 <= limit <= 6:
        raise ValueError("Invalid retrieval topic or limit")
    backend = get_settings().retrieval_backend
    if backend == "off":
        return []
    if backend == "keyword":
        return retrieve_keyword(query, topic, limit)
    threshold = get_settings().rag_max_distance if max_distance is None else max_distance
    if not 0 <= threshold <= 2:
        raise ValueError("Invalid distance threshold")
    vector = _vector_literal(embed_texts([query])[0])
    with get_engine().connect() as db:
        rows = db.execute(
            text("""SELECT id,title,source_url,license,topic,content,
                       embedding <=> CAST(:query_vector AS vector(384)) AS distance
                FROM knowledge_chunks WHERE topic=:topic AND model_id=:model_id
                ORDER BY embedding <=> CAST(:query_vector AS vector(384)) LIMIT :limit"""),
            {"query_vector": vector, "topic": topic, "model_id": get_settings().embedding_model, "limit": limit},
        ).mappings().all()
    return [RetrievedChunk.model_validate(dict(row)) for row in rows if row["distance"] <= threshold]


KEYWORD_STOPWORDS = {"the", "and", "for", "are", "how", "why", "you", "its", "can", "was", "what", "when", "where",
                     "which", "would", "could", "should", "about", "their", "there", "your", "with", "from",
                     "that", "this", "have", "does", "into", "explain", "describe", "tell"}


def keyword_terms(query: str, limit: int = 12) -> list[str]:
    """Distinct lowercase words of 3+ letters, safe to place in a tsquery."""
    terms: list[str] = []
    for word in re.findall(r"[a-z][a-z0-9]{2,}", query.lower()):
        if word not in KEYWORD_STOPWORDS and word not in terms:
            terms.append(word)
    return terms[:limit]


def retrieve_keyword(query: str, topic: str, limit: int = 5) -> list[RetrievedChunk]:
    """Low-memory retrieval for small cloud hosts: PostgreSQL full-text match over the same notes.

    Any shared term counts (OR query), ranked by ts_rank_cd; chunks with no shared term are not
    returned, so weak evidence still yields no citation. `distance` is 1 / (1 + rank).
    """
    terms = keyword_terms(query)
    if not terms:
        return []
    with get_engine().connect() as db:
        rows = db.execute(
            text("""SELECT id,title,source_url,license,topic,content,
                       1.0 / (1.0 + ts_rank_cd(to_tsvector('english', title || ' ' || content), q)) AS distance
                FROM knowledge_chunks, to_tsquery('english', :query) AS q
                WHERE topic=:topic AND to_tsvector('english', title || ' ' || content) @@ q
                ORDER BY distance LIMIT :limit"""),
            {"query": " | ".join(terms), "topic": topic, "limit": limit},
        ).mappings().all()
    return [RetrievedChunk.model_validate(dict(row)) for row in rows]

