# Day 12: Docker, CI and measured benchmarks

## Reproducible installs
A fresh install pulled `av` 19.x, whose `av.open()` no longer accepts `metadata_errors`, and audio decoding failed. The verified Windows environment had 18.1.1. Two changes fix this:
- `av` and `numpy` are now pinned in `pyproject.toml`, because the app imports them directly;
- `backend/constraints.txt` records all 96 packages of the verified environment. Docker and CI install with `-c constraints.txt`. Update it deliberately, after the full suite passes.

Docker and CI add the PyTorch CPU wheel index, so `sentence-transformers` doesn't pull multi-GB CUDA wheels. The constraint `torch==2.15.0` also matches the local `+cpu` build. This path has **not** been run yet, because PyPI-only network access in the sandbox blocked the PyTorch index. The first CI run will confirm or reject it.

## Docker
- `.dockerignore` files keep `.env`, `.venv`, model weights, `node_modules` and the frontend's `.env.local` out of build contexts. Before this, the frontend image copied `.env.local` and Windows `node_modules`.
- Both images run as non-root users. The API image has a liveness `HEALTHCHECK`, and the web service waits for a healthy API.
- The database image is now `pgvector/pgvector:pg16`. The earlier `1.0.0-pg16` tag was never pulled and couldn't be confirmed. Pin by digest after the first successful pull.
- Compose now passes `LLM_PROVIDER`, the fallback settings and `MAX_CONCURRENT_INFERENCE`, and maps `host.docker.internal` for Linux hosts.
- `docker compose config` passed with Compose v5.8.1. No image was built or started, because Docker Hub was unreachable from the sandbox and Docker Desktop did not start on the development PC. The CI `docker` job builds both images.

## CI
Each push runs:
- **Backend:** Ruff, mypy (7 annotation fixes made it clean), Alembic upgrade → downgrade base → upgrade against a disposable pgvector service, then the RLS schema check. Pytest runs with the database and report integrations enabled and fails below 75% coverage (observed 78.9%). A load-harness smoke run follows.
- **Frontend:** lint, `tsc -b` typecheck, Vitest and build.
- **Docker:** compose validation and image builds.

No Supabase, Ollama or Groq credentials are used. The report integration uses its existing, explicitly mocked evaluator.

## Benchmarks
- `scripts/benchmark/bench_app.py` wraps the real API and database with **mocked** auth and question generation. It refuses to start without `ROUNDZERO_BENCHMARK_MODE=1` or against a non-local database host.
- `api_load.py` runs 1/2/5/10 concurrent sessions over real HTTP and reports per-endpoint p50/p95, session time, throughput, 503 backpressure retries, server CPU and RSS.
- `inference_latency.py` times real local STT, Ollama and TTS (cold vs warm) and a sequential voice turn. It refuses cloud providers.
- `locustfile.py` is an optional interactive UI.

`docs/benchmarks/README.md` summarizes the results. The main finding: inference capacity, not API overhead, limits concurrent use, and the UI does not yet retry busy 503 responses.
