# Day 1 foundation decisions

- Keep the requested React/Vite frontend and FastAPI backend as independently buildable services in a modular monolith.
- Use PostgreSQL 16 in local Compose and SQLAlchemy's psycopg driver. Alembic owns schema changes.
- Keep the initial schema deliberately small (`profiles`) until authentication and ownership rules are implemented together in the next milestone.
- `/health/live` checks only that the API process responds; `/health/ready` also checks database connectivity and reports a generic unavailable state without leaking credentials.
- CI uses local checks and does not need a database, paid model, or cloud credentials.
- Voice, RAG, auth, and LLM dependencies are not installed in this milestone; provider and inference decisions remain configurable for later work.
