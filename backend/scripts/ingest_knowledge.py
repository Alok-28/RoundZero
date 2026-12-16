"""Ingest original notes linked to curated official references."""

from pathlib import Path

from app.rag.knowledge import ingest_notes


def main() -> None:
    path = Path(__file__).resolve().parents[2] / "knowledge_base" / "curated_notes.json"
    total, inserted = ingest_notes(path)
    print(f"Knowledge chunks: {total}; inserted: {inserted}")


if __name__ == "__main__":
    main()
