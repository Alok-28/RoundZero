# DryRun

> A free, local-first AI interview coach. Formerly "RoundZero AI"; internal names such as database and package names keep the old identifier.

Local-first AI interview coaching. Practise resume-aware technical, HR and resume interviews by voice or text, get rubric-based feedback grounded in curated sources, and track progress across sessions. Questions, transcription and voice run on your own computer by default; no paid service is needed. Scores are coaching estimates, not hiring decisions.

| Landing page | Dashboard |
|---|---|
| ![Landing page](docs/screenshots/landing-light.png) | ![Dashboard with score, skill and practice charts](docs/screenshots/dashboard-light.png) |
| **Interview room (dark theme)** | **Dashboard (dark theme)** |
| ![Interview room with transcript and voice controls](docs/screenshots/practice-room-dark.png) | ![Dashboard in dark theme](docs/screenshots/dashboard-dark.png) |

Screenshots use sample data.

## Quick start

1. Install Docker Desktop, or Python 3.11/3.12 + Node.js 20 + PostgreSQL 16 with pgvector, and [Ollama](https://ollama.com).
2. `ollama pull qwen2.5:3b`
3. Copy `.env.example` to `.env` and set `SUPABASE_URL` and `SUPABASE_ANON_KEY` (public values from a free Supabase project).
4. `docker compose up --build`, then open <http://localhost:5173>. Without Docker, see "Run services without Docker" below.
5. Prepare local voice and retrieval once (from `backend/`): `python scripts/prepare_stt.py`, `python scripts/prepare_tts.py`, `python scripts/ingest_knowledge.py`.

## Using the app

| Page | What you do there |
|---|---|
| Dashboard (`/dashboard`) | Interview count, coaching average, recent sessions and a suggested next step, all from your real data. |
| Practice (`/interviews/new`, `/interviews/:id`) | Choose role, mode, difficulty, length and optional resume and job context. Answer by typing or push-to-talk, correct the transcript, play questions aloud, and resume any session later. |
| Coding round (Practice → Mode: Coding) | Solve 1–2 DSA problems in Python or JavaScript in a browser editor: explain your approach, run the examples, submit against hidden tests, use up to three hints, then answer a complexity follow-up. Problems are picked from your role, resume, job description and weak topics. |
| Resume & job (`/resumes`) | Upload a text PDF, review and correct the extracted skills, save job descriptions, delete context with or without linked interviews. |
| Report (`/reports/:id`) | Per-question rubric scores, evidence quotes, gaps, suggested answers, sources and PDF download. |
| Progress & coach (`/coach`) | Skill history, recurring gaps and a study plan. |
| Settings (`/settings`) | Profile, target role, light/dark theme and privacy notes. |

When the local model is busy with another request, the app shows a banner and retries automatically. If your sign-in expires, you are returned to the sign-in page with an explanation.

Further reading: [architecture](docs/architecture/overview.md), [API](docs/api/interviews.md), [benchmarks](docs/benchmarks/README.md), [deployment feasibility](docs/deployment.md), [decisions](docs/decisions), [verification log](docs/verification-log.md).

## Project status (definition of done, spec section 14)

Checked on 15 December 2026. "Verified" means a check was actually run; see the [verification log](docs/verification-log.md).

| Requirement | Status |
|---|---|
| Fresh setup with free/local dependencies; migrations and seed succeed | **Verified.** Migrations apply, roll back and re-apply on a fresh pgvector database, knowledge ingestion works, and both Docker images build in CI. Running the full stack with `docker compose up` on the development PC is still untested. |
| Sign in, upload resume, personalised interview by voice or text, finish, grounded report, history | **Verified in parts.** The Playwright journey covers the text path end to end with mocked sign-in and models. The Day 7 opt-in test covered real local voice and question generation. A real Supabase browser sign-in with the microphone has not been tested together. |
| Users cannot read each other's data; invalid files, duplicate turns, busy/quota errors and interrupted sessions handled | **Verified** by backend integration tests and the browser journey. |
| Unit, integration and Playwright tests; about 80% backend coverage | **Verified:** 36 backend tests (79% coverage), 15 frontend tests, 1 browser journey. |
| CI: lint, type checks, tests and build without paid credentials | **Verified on GitHub Actions** (16 Dec 2026): backend, frontend, browser journey and Docker image builds all passed. |
| README: architecture, setup, env, models, limitations, privacy, demo, measured benchmarks | **Mostly done.** No demo video yet (see [demo script](docs/demo-script.md)). Benchmarks were measured in a sandbox; the real Ollama run on the development PC is pending. |

To finish: run `python scripts/benchmark/inference_latency.py --runs 5 --label local` from `backend/` on the development PC and record the demo.

## Development notes

Local-first AI interview coaching MVP. The foundation includes a React + TypeScript + Vite UI, modular FastAPI service, PostgreSQL migrations, health endpoints, Supabase email auth integration, user-owned profile, PDF context extraction, job description capture, validated LLM question generation, durable text interviews, local push-to-talk transcription, spoken questions, persisted coaching reports, skill history and study plans, plus Docker images, CI with a real database, and measured benchmarks.

## Requirements

- Docker Desktop with Compose, or PostgreSQL 16 with pgvector plus Python 3.11/3.12 and Node.js 20+
- No paid service or API key is required for this foundation
- A Supabase project URL and public anon key are required for sign-in. Keep the database password in ignored local configuration only.

## Run locally with Docker

1. Copy `.env.example` to `.env` and keep the local-only credentials private.
2. Start the stack: `docker compose up --build`
3. Open the frontend at <http://localhost:5173> and API docs at <http://localhost:8000/docs>.
4. Check liveness at <http://localhost:8000/api/v1/health/live> and readiness at <http://localhost:8000/api/v1/health/ready>.

The API container applies Alembic migrations before starting. PostgreSQL data is stored in the `roundzero-postgres` Docker volume.
For hosted Supabase PostgreSQL instead, set `API_DATABASE_URL` in ignored root `.env` to the SQLAlchemy psycopg connection URL. The web container receives only the public Supabase URL and anon key.

## Run services without Docker

Start a local PostgreSQL 16 database and set `DATABASE_URL` to a SQLAlchemy psycopg URL. Then:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -c constraints.txt -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Set `VITE_API_BASE_URL` if the API is not at `http://localhost:8000`.
For sign-in, set `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` in ignored `frontend/.env.local`. Set `SUPABASE_URL` and `SUPABASE_ANON_KEY` in `backend/.env` when running the API directly. Create a user with the sign-up form, confirm the email if Supabase requires it, then sign in.

## Checks

Backend: `cd backend; python -m ruff check app tests migrations scripts`, `python -m mypy`, and `python -m pytest --cov`. Set `ROUNDZERO_RUN_DB_TESTS=1` and `ROUNDZERO_RUN_REAL_REPORT_TESTS=1` with a local test database to include the integration tests that CI runs.
Frontend: `cd frontend; npm run lint`, `npm run typecheck`, `npm test`, and `npm run build`.
Browser journey: `cd frontend; npm run e2e` (needs a migrated local `DATABASE_URL`, `E2E_PYTHON` set to the backend's Python, and `npx playwright install chromium`).
Benchmarks: see `docs/benchmarks/README.md`.
CI runs these checks without external model credentials. Health readiness requires a reachable database; liveness only reports process status. Run `cd backend; python scripts/check_schema.py` to verify the migrated private tables and RLS.

## Architecture notes

- `backend/app/api`, `core`, `schemas`, and `services` are separate modules; route handlers delegate readiness checks to a service.
- PostgreSQL migrations are managed by Alembic. The initial `profiles` table uses UUIDs; auth identity and row-level security integration are intentionally deferred to the auth milestone.
- The health readiness endpoint checks PostgreSQL connectivity and exposes no connection details.
- The backend validates bearer tokens with Supabase Auth `/auth/v1/user`; authenticated profile, resume, and job queries use the verified user ID. Direct Supabase Data API access to the tables is blocked by RLS without client policies.
- PDF context extraction uses simple documented rules (`rules-v1`), and the editable result is saved. Raw PDF bytes are not retained by this milestone.
- Day 3 adds real Ollama and optional Groq adapters. `LLM_PROVIDER=ollama` is the default. `LLM_FALLBACK_PROVIDER=groq` is optional and is skipped without explicit cloud-processing consent. The mock provider is test-only and cannot be selected through runtime config.
- Run `ollama pull qwen2.5:3b`, then `cd backend; python scripts/smoke_question.py` to check local structured question generation. The first run may include model load time.
- Day 4 adds authenticated `/api/v1/interviews` endpoints for create, list, start, answer, recover, finish, and delete. See `docs/api/interviews.md`. The first question and every completed turn are stored in PostgreSQL; the LangGraph workflow is reconstructed from durable turns and checkpoints.
- Day 5 adds `/api/v1/interviews/{id}/audio/transcribe` and a browser Record button in the practice panel. Click Record to grant microphone access, Stop to upload, review or correct the transcript in the answer box, then click Submit answer. Text input remains available. Audio is decoded with PyAV's FFmpeg libraries and is not retained in application storage.
- Prepare local speech weights with `cd backend; python scripts/prepare_stt.py` before the first audio request. The default CPU model is `base.en`; files are cached in ignored `backend/.models`. To smoke check a local audio file, run `python scripts/smoke_stt.py <audio-file>` from `backend`.
- Day 6 adds Play/Stop question audio, a target timer, and connection status in the interview room. Run `cd backend; python scripts/prepare_tts.py` to download Kokoro ONNX weights and voices into ignored `backend/.models/kokoro`. Run `python scripts/smoke_tts.py` to verify a local WAV. The API speaks only questions belonging to the signed-in user's session and returns audio without storing it. Browser speech is visibly labeled as a fallback when local voice is unavailable.
- Day 8 adds curated local knowledge retrieval. After `alembic upgrade head`, run `cd backend; python scripts/ingest_knowledge.py`. The first run downloads `all-MiniLM-L6-v2` into ignored `backend/.models/embeddings`; subsequent runs skip matching content hashes. The Compose database image includes pgvector, and the knowledge notes are mounted read-only. Day 9 reports use these notes as optional technical evidence; they do not alter interview questions.
- Day 9 adds on-demand reports after a completed interview. Open a completed session to generate or view its report; failed generation offers Retry report. Technical evaluations retrieve the curated notes when the topic maps to a supported domain, validate cited source IDs and exact quotes, then calculate a weighted coaching score only for assessable dimensions. The UI shows the evidence, gaps, suggested answer and a PDF download. The open-source ReportLab library creates PDFs in memory. A local model may omit verifiable evidence; that question remains unscored rather than displaying an invented number.
- Day 10 adds `/api/v1/progress` and `/api/v1/coach/plan` plus a Progress & study plan section in the workspace. Open a completed interview report, then click Refresh progress to see its skill points and study actions. Only scored answers contribute numeric history. Repeated gaps require at least two scored sessions. On an existing installation, run `cd backend; python scripts/backfill_progress.py` after `alembic upgrade head` to derive progress from already-ready reports; the script is idempotent.
- Day 11 adds saved resume/job lists and explicit deletion controls. Deleting an interview also deletes its report, evaluations, progress and plan through database cascades. Deleting a resume or job record alone removes its analysis and future context, while historical questions/answers remain; choose the linked-interviews option to purge that history too. The API invalidates in-flight linked interview generation when context is removed. Private API responses send `no-store` and a request ID. Raw uploaded PDF and microphone audio are not retained by the app. Supabase/database backups and account deletion are outside this local app's deletion scope.
- Day 12 makes installs reproducible: `backend/constraints.txt` pins the verified package set, and `av`/`numpy` are pinned because a fresh `av` 19 broke audio decoding. Docker images run as non-root and exclude secrets and local environments from the build context. The API has a healthcheck, and the database uses the official `pgvector/pgvector:pg16` image. CI now runs mypy and frontend typechecks, applies and rolls back migrations on a disposable pgvector database, checks RLS, runs the database integration tests with a 75% coverage gate, smoke-tests the load harness and builds the Docker images. `backend/scripts/benchmark` contains a mocked-inference API load harness (local databases only), a real local inference latency script and an optional Locust file. See `docs/decisions/0012-docker-ci-benchmarks.md`.
- Cloud mode for free hosting (Render or Railway): Groq for questions, scoring and speech-to-text, the browser's voice, PostgreSQL keyword search for sources, a per-interview consent checkbox, and a 170 MB image (`backend/Dockerfile.cloud`). See `docs/deployment-render.md` and `docs/decisions/0016-cloud-mode.md`.
- After Day 14: a landing page at `/`, the forest/olive/cream/tan/ember brand palette (light default, dark option), bundled Bricolage Grotesque and Atkinson Hyperlegible fonts, and dashboard charts (score by session, skills, weekly practice) plus a setup checklist. See `docs/decisions/0015-brand-landing-dashboard.md`.
- Day 13 adds routed pages (`/dashboard`, `/interviews/:id`, `/resumes`, `/reports/:id`, `/coach`, `/settings`), a dashboard built from real data, light and dark themes, resume/job selection when starting an interview, a transcript of earlier answers, automatic retry of busy (`503` + `Retry-After`) responses and a clear expired-session flow. Accessibility work: skip link, landmarks, focus moved to each page heading, unique control names, WCAG AA contrast in both themes, and an axe-core audit. See `docs/decisions/0013-ui-accessibility-docs.md`.

## Privacy and limitations

Only the public Supabase URL and anon key may be put in `VITE_` frontend variables. Never put database passwords or service-role keys there. Do not commit `.env`, resumes, transcripts, or model weights. The local Compose credentials are for a private development machine only. Benchmark results in `docs/benchmarks` are single observed runs, not capacity guarantees. A full human sign-in journey still needs an account with a confirmed email. Coding-round code runs only in your browser (Pyodide for Python, a Web Worker for JavaScript), never on the server; test results are therefore self-reported practice results, and hidden tests are hidden in the interface only.

## Verification

See [docs/verification-log.md](docs/verification-log.md) for every check that was actually run, with dates and limits.

See `ROUNDZERO_BUILD_SPEC.md` for scope and acceptance criteria. See `docs/decisions/0001-day-one-foundation.md` for initial implementation choices.
