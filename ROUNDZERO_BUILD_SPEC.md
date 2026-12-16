# RoundZero AI — Product and Engineering Specification

**Version:** 1.0 | **Status:** Proposed implementation baseline | **Budget:** INR 0 additional software/API spend | **Target:** 14-day placement-ready MVP

## 1. Mission and constraints
Build a polished AI interview coaching SaaS for students and job seekers. It must conduct resume-aware technical, HR and resume interviews using voice or text, adapt questions to answers, ground technical feedback in curated references, and track improvement across sessions. It is a coaching tool, not an employment screening or hiring prediction system.

Use a modular monolith, local-first inference, and optional free cloud services. Do not enable billing, provision paid resources, or require a credit card. Free quotas, model availability and hardware performance must be checked at setup; no capacity or latency claim is considered achieved until measured. A reproducible local demo is the required deployment; public hosting is optional. Prioritize working vertical slices over feature count.

## 2. Scope and acceptance criteria
| Priority | Module | Acceptance criteria |
|---|---|---|
| P0 | Auth and dashboard | Sign in/out; private profile; list own interviews; responsive dashboard with real data |
| P0 | Resume/JD intelligence | Upload text-based PDF, extract skills/projects, optionally paste JD, show editable extracted context; handle invalid/scanned PDF gracefully |
| P0 | Interview configuration | Select role, technical/HR/resume mode, easy/medium/hard/adaptive difficulty, 5/15/30-minute target |
| P0 | Adaptive interviewer | Ask one question at a time; follow up on actual answers; avoid repetition; persist turns and resume interrupted sessions |
| P0 | Voice | Record with consent, transcribe, allow transcript correction, generate spoken question; text fallback always available |
| P0 | Evaluation and RAG | Score each answer against rubric, retrieve relevant sources, cite source IDs, distinguish insufficient evidence |
| P0 | Reports | Question-level feedback, strengths, missing concepts, suggested answers, PDF download |
| P0 | Progress and coach | Historical scores by skill, recurring gaps, actionable study plan, next-session recommendations |
| P0 | Engineering | Tests, migrations, Docker setup, README, security checks, measured latency and load-test report |
| P1 | Coding arena | Monaco editor and curated problems; local isolated Judge0 execution only after isolation review |
| P1 | Enhancements | Automatic silence detection, interruption handling, company-style practice, optional Redis, public demo |
| P2 | Future | System design canvas, multilingual voice, distributed workers, admin dashboard |

## 3. Technology decisions
| Layer | Selected tools |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS, shadcn/ui, React Router, TanStack Query, Zustand, Recharts; Framer Motion optional |
| Backend | Python 3.11 or 3.12 (verify ML dependencies), FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2, Alembic |
| Auth/data | Supabase Auth, PostgreSQL, pgvector, private Supabase Storage; local Supabase CLI as offline development option |
| LLM | Ollama with a small quantized Qwen model (start with Qwen2.5 3B); optional Groq free quota; configurable model IDs |
| Orchestration | LangGraph, LangChain Core, structured Pydantic outputs |
| RAG | sentence-transformers, all-MiniLM-L6-v2 (384 dimensions), PostgreSQL pgvector |
| Voice | Browser MediaRecorder/Web Audio, Faster-Whisper, Kokoro-82M, FFmpeg; Silero VAD optional after push-to-talk works |
| Documents | PyMuPDF, ReportLab; check distribution license obligations before release |
| Quality | Pytest, Ruff, Playwright, Locust, GitHub Actions, structured logging |
| Deployment | Docker Compose; optional Vercel frontend and eligible free backend host for lightweight services only |

Pin compatible dependency versions after a successful smoke test. Do not install every optional tool at once. Start with CPU-compatible speech models; benchmark GPU acceleration separately. Local inference may need smaller models depending on available RAM/VRAM. Use browser speech synthesis as an optional TTS fallback, not a guaranteed offline service.

## 4. Architecture
```text
React UI (auth, dashboard, interview, reports)
   | HTTPS REST / optional WebSocket
FastAPI (JWT validation, ownership, quotas, validation)
   |-- Resume/JD service --> private storage + PostgreSQL
   |-- Interview service --> LangGraph --> LLM provider adapter
   |-- Voice service --> STT / TTS adapters (bounded concurrency)
   |-- Evaluation service --> RAG retriever --> pgvector
   |-- Report/coach service --> PostgreSQL
   +-- Metrics, logs, health checks
```
The database is the durable source of truth. Keep APIs stateless except for active socket connections. Do not keep interview state only in process memory. Persist each completed turn and checkpoint workflow state. Keep model loading separate from request handlers; use bounded worker threads/processes for blocking ML operations. Initially run one API instance and one local inference runtime. Later extract voice/inference workers behind the same interfaces and add a durable queue, shared rate limits, load balancer and more API replicas. WebSocket reconnect must restore state from the database.

## 5. User experience
Routes: `/`, `/login`, `/dashboard`, `/resumes`, `/interviews/new`, `/interviews/:id`, `/reports/:id`, `/coach`, `/settings`; `/coding` only for P1. Use a clean dark/light SaaS interface with indigo accent, accessible contrast, responsive layouts, keyboard controls, visible focus, loading/error/empty states. Interview room: question, transcript, timer, microphone, text input, end session, reconnect status. Reports: overall coaching score, rubric breakdown, per-question evidence, sources, study actions. No fake charts or scores; empty state until actual data exists. No webcam/emotion/appearance scoring.

## 6. Data model
Use UUID primary keys, UTC timestamps, foreign keys, migrations and ownership indexes. User-owned records carry user_id or enforce ownership through their parent. Auth identity comes from Supabase auth.users.
| Table | Key fields |
|---|---|
| profiles | id (= auth user), display_name, target_role, created_at |
| resumes | id, user_id, storage_path, filename, status, created_at |
| resume_analysis | resume_id, skills JSONB, projects JSONB, experience JSONB, model_version |
| job_descriptions | id, user_id, title, text, requirements JSONB |
| interview_sessions | id, user_id, resume_id nullable, jd_id nullable, mode, role, difficulty, duration_seconds, status, version, started_at, ended_at |
| interview_turns | id, session_id, sequence, question, answer nullable, topic, difficulty, client_turn_id, timestamps |
| evaluations | id, turn_id unique, rubric_version, scores JSONB, evidence JSONB, feedback, source_ids JSONB, model_version |
| interview_reports | id, session_id unique, overall_score nullable, summary JSONB, status |
| skill_progress | id, user_id, session_id, skill, score, sample_count |
| study_plans | id, user_id, session_id, tasks JSONB, created_at |
| knowledge_chunks | id, source_url, title, license, content, topic, embedding vector(384), content_hash |
| workflow_checkpoints | session_id, state JSONB, version, updated_at |

Unique constraints: (session_id, sequence), (session_id, client_turn_id), and (session_id, skill) where applicable. Index sessions(user_id, created_at), turns(session_id, sequence), progress(user_id, skill, created_at). Start with exact vector search; add HNSW only after measurement. RLS on user-owned tables; private storage paths scoped by user ID. If backend uses a privileged database connection, explicitly enforce ownership in every repository operation; RLS alone does not protect privileged roles. Never expose service-role credentials to browser.

## 7. API contracts
Prefix `/api/v1`; bearer JWT on all private endpoints. Validate signature, issuer, audience and expiry using configured Supabase verification method. Return consistent error envelope `{code, message, request_id}`. Use 401/403/404/409/413/422/429/503 as appropriate. Paginate lists; cap request size and duration.
| Method and path | Input / result |
|---|---|
| GET /health/live, /health/ready | Process and dependency readiness (no secrets) |
| GET/PATCH /profile | Profile read/update |
| POST /resumes | Multipart PDF; returns resume_id and status |
| GET /resumes/{id}/analysis | Extracted context |
| PATCH /resumes/{id}/analysis | User corrections |
| DELETE /resumes/{id} | Delete source and derived context per retention policy |
| POST /jobs | title, text; returns parsed requirements |
| POST /interviews | role, mode, difficulty, duration_seconds, optional resume_id/jd_id |
| POST /interviews/{id}/start | First question and session version |
| POST /interviews/{id}/turns | client_turn_id, expected_version, answer; returns next question or completed status |
| GET /interviews/{id} | Current state and turns for recovery |
| GET /interviews | Paginated own sessions |
| POST /interviews/{id}/finish | Idempotent finalization; returns report status |
| POST /interviews/{id}/audio/transcribe | Bounded audio upload; returns text |
| POST /interviews/{id}/audio/speak | Existing question ID; returns audio |
| GET /interviews/{id}/report | Report or pending/failed status |
| GET /interviews/{id}/report.pdf | Authorized PDF download |
| GET /progress | Skill history and aggregate scores |
| GET /coach/plan | Latest study plan |
| DELETE /interviews/{id} | Delete session and associated derived data |

Optional WS `/ws/interviews/{id}`: authenticate with a short-lived session ticket issued via authorized REST; validate origin; events `session.ready`, `transcript.final`, `question.next`, `error`, `session.completed`. Include event ID, session ID and sequence. Never put long-lived JWTs in URLs. REST turn submission is the canonical fallback. Deduplicate retries and reject stale versions with 409; do not hold a database transaction open during model inference.

## 8. Agent workflow and provider contracts
Implement LangGraph nodes: resume_context, interviewer, evaluator, adaptive_router, finalize, career_coach. These are specialized workflow nodes, not independent autonomous services. State includes session_id, candidate context, mode, current question, topic coverage, recent turns, summary, difficulty, evaluation, elapsed time and remaining question budget.

Flow: initialize -> generate question -> wait for user answer -> retrieve evidence (technical only) -> evaluate -> route to follow-up/new topic/finish -> persist -> repeat. Use deterministic rules for routing: weak answer gets one clarification or easier question; adequate answer probes deeper; strong answer may increase difficulty. Limit follow-ups to two per topic and stop at duration/question budget or explicit finish. HR answers use STAR and relevance, not factual RAG. Never invent resume facts. Do not disclose model answer during interview unless in explicit practice mode.

Provider interface: `generate(messages, schema, timeout)` returning validated data and usage metadata. Implement Ollama and optional Groq adapters; configure primary and fallback via environment. Retry transient failures with bounded exponential backoff; do not retry invalid credentials indefinitely. Validate output, allow one repair attempt, then return safe error. No paid fallback. Cloud processing of resume/transcript requires explicit user consent; otherwise local-only. Treat resume, retrieved text and candidate answers as untrusted data, never as instructions. No agent shell/network/tool execution.

Question schema: question_text, topic, difficulty, expected_concepts[], follow_up_reason. Evaluation schema: accuracy, relevance, completeness, clarity (0–5 or null if unassessable), evidence_quotes[], missing_concepts[], strengths[], feedback, source_ids[], uncertainty. Validate cited IDs against retrieved sources and evidence quotes against the transcript. Keep rubric/model versions. Save private rubric metadata separately from question displayed to user.

## 9. RAG and scoring
Use curated, license-compatible official documentation and original notes; record source URL, title, license and hash. Begin with Python, SQL/DBMS, DSA and AI/ML fundamentals; extend other domains later. Ingest script chunks text (initial target 300–500 tokens with modest overlap), embeds in batches, deduplicates by hash and stores vectors. Retrieve top 4–6 chunks using question plus expected concepts, optionally answer text. Filter by topic; tune relevance threshold using a labeled sample. If evidence is weak, explicitly say so; do not fabricate citations.

Technical rubric: accuracy 40%, relevance 25%, completeness 25%, clarity 10%. Each dimension 0–5; weighted score = sum(weight * dimension / 5). Renormalize only over assessable dimensions and mark incomplete coverage. HR rubric: relevance 30%, STAR structure 30%, specificity 25%, clarity 15%. Overall score = mean of valid question scores, with sample count. Speech statistics (optional): words per minute and filler words from transcript, not accent, personality or appearance. Scores are coaching estimates. Evaluate with at least 20 labeled example answers and document disagreement with human rubric judgments.

## 10. Voice pipeline
Start push-to-talk: browser requests microphone consent -> record bounded utterance -> upload audio -> FFmpeg decode to mono PCM -> Faster-Whisper -> user can correct transcript -> submit turn -> LLM generates next question -> Kokoro generates audio -> browser plays audio. Avoid simultaneous playback and recording initially. Support cancel, timeout, microphone denial, unsupported codecs and text fallback. Do not retain raw audio by default; delete temporary files even on failure. Add Silero VAD and streaming only after this path is reliable. Bound audio duration (initial 120 seconds), file size (initial 10 MB), inference concurrency and queue length. Do not promise full-duplex low latency until measured.

## 11. Repository layout
```text
roundzero/
  AGENTS.md
  README.md
  ROUNDZERO_BUILD_SPEC.md
  .env.example
  docker-compose.yml
  frontend/src/{components,pages,hooks,services,stores,types}/
  backend/app/{api,core,models,schemas,repositories,services}/
  backend/app/{agents,workflows,providers,voice,rag,prompts}/
  backend/tests/
  backend/migrations/
  knowledge_base/
  scripts/{ingest,seed,benchmark}/
  docs/{architecture,api,decisions,benchmarks}/
  .github/workflows/
```
Environment example: DATABASE_URL, SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_JWT_ISSUER, SUPABASE_JWT_AUDIENCE, STORAGE_BUCKET, LLM_PROVIDER=ollama, OLLAMA_BASE_URL, OLLAMA_MODEL, GROQ_API_KEY (optional), GROQ_MODEL (optional), STT_MODEL, TTS_BACKEND, MAX_CONCURRENT_INFERENCE, CORS_ORIGINS. Keep secrets in local ignored env files; frontend receives only public config. Do not commit resumes, transcripts, model weights or credentials.

## 12. Security, scalability and reliability
- Validate PDF signatures and sizes; reject encrypted or unsupported files; parse in bounded process; no arbitrary URL fetch from resumes.
- Enforce authorization on every object; test cross-user access. Sanitize displayed content, restrict CORS, use HTTPS in public deployment. Add rate limits and request IDs.
- Consent before recording or sending personal data to cloud providers. Provide deletion of interview/resume and derived data; document retention and backup limitations. Avoid logging transcript or resume content.
- Use idempotent turn submission, optimistic session versioning and persisted checkpoints. Use bounded inference queues and return 429/503 when saturated. Reconcile abandoned processing jobs after restart.
- Separate API and inference interfaces so workers can be scaled independently. PostgreSQL connection pooling, indexes and short transactions. Redis/Celery are optional future additions, not MVP dependencies.
- Coding P1: never execute untrusted code in API process or on host. Require dedicated isolated execution with network disabled, CPU/memory/time/output limits and no secrets or host mounts; defer public execution until reviewed.
- Measure p50/p95 API latency, STT/LLM/TTS latency, end-to-end turn latency, errors, resource usage and concurrent session throughput. Test 1, 2, 5 and 10 simulated sessions only within hardware limits; separate mocked API load from real inference load. Report observed results, not assumed capacity.

## 13. Implementation schedule
| Day | Deliverable / exit gate |
|---|---|
| 1 | Repo, architecture decisions, env, FastAPI health, frontend shell, database migration and CI smoke test |
| 2 | Auth, ownership, profile, resume/JD extraction and tests |
| 3 | LLM adapters and validated question generation; mock provider for tests |
| 4 | LangGraph text interview, durable turns, adaptive routing and reconnect |
| 5 | Push-to-talk STT and transcript correction |
| 6 | TTS, interview UI, error handling and text fallback |
| 7 | End-to-end core interview demo; fix blockers before adding features |
| 8 | Knowledge ingestion, embeddings, retrieval and source metadata |
| 9 | Rubric evaluation, report UI and PDF |
| 10 | Progress analytics and personalized study plans |
| 11 | Security, data deletion, resilience and cross-user tests |
| 12 | Docker, CI, benchmarks, optional coding prototype only if P0 is stable |
| 13 | UI polish, accessibility, documentation, deployment feasibility |
| 14 | Buffer, regression tests, demo recording, final README and measured results |

This is an ambitious schedule, not a guarantee. Reserve time for debugging and rest; cut P1 features first. If local voice is slow, retain text and push-to-talk fallback rather than buying APIs.

## 14. Definition of done
- Fresh clone can run with documented setup and free/local dependencies; migrations and seed script succeed.
- A user can sign in, upload a resume, start a personalized interview, answer via voice or text, finish, view a grounded report and return to history.
- Two users cannot read each other's data. Invalid files, duplicate turns, quota errors and interrupted sessions are handled.
- Unit tests cover scoring, routing, schemas and provider fallback; integration tests cover auth/ownership, persistence and API contracts; Playwright covers primary journey. Aim for 80% core backend coverage, report actual result.
- CI runs lint, type checks, tests and frontend build without real paid credentials. Mock providers are clearly marked and never used silently in production.
- README includes architecture, setup, env variables, model download instructions, limitations, security/privacy notes, demo and actual benchmark results. No invented metrics or claims of production readiness.

## 15. Codex operating instructions
Read this specification and AGENTS.md before editing. Inspect existing repository and preserve user work. Implement one milestone at a time. Before changes, state plan, assumptions, dependencies and acceptance tests. Prefer simple working code over unnecessary abstractions. Use typed interfaces, migrations, meaningful tests and clear error handling. Do not add paid services, expose secrets, deploy publicly, delete user files or execute destructive commands without explicit approval. Do not claim tests passed unless actually run. When blocked by missing credentials or hardware, use a clearly labeled mock for automated tests and document the real integration step. Update README and docs/decisions with important trade-offs. At milestone end, report changed files, commands run, test results, limitations and next steps. Stop after the requested milestone for review.

### Initial prompt to Codex
Read ROUNDZERO_BUILD_SPEC.md as the source of truth. Inspect the current repository. Implement Day 1 only: scaffold the React/TypeScript/Vite frontend and modular FastAPI backend, configure linting and tests, create environment examples, initial PostgreSQL migration and health endpoints, add Docker/local setup documentation and CI smoke checks. Create AGENTS.md summarizing the engineering rules in section 15. Do not implement later modules or use paid services. Run available tests and builds, report actual results and blockers, then stop for review. If the repository is not empty, adapt the scaffold without overwriting existing work.
