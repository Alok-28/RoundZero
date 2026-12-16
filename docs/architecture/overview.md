# Architecture overview

DryRun (formerly RoundZero) is a modular monolith: one React app, one FastAPI process, one PostgreSQL database, and local model runtimes. The database is the source of truth; the API keeps no interview state in memory.

```text
Browser (React + React Router)
  /dashboard /interviews/:id /resumes /reports/:id /coach /settings
        |  HTTPS JSON, bearer token (Supabase Auth)
        v
FastAPI  /api/v1  (auth -> ownership-checked SQL -> services)
  |-- resumes, jobs ........ PyMuPDF extraction -> editable context
  |-- interviews ........... LangGraph workflow, rebuilt from persisted turns + checkpoints
  |     '-- question provider adapter -> Ollama (default) | Groq (only with consent)
  |-- voice ................ Faster-Whisper STT, Kokoro TTS (bounded gates)
  |-- reports .............. evaluator + pgvector retrieval -> rubric scores, PDF (ReportLab)
  |-- progress, coach ...... skill history and study plan from scored answers
  '-- health ............... live / ready
        |
        v
PostgreSQL 16 + pgvector (RLS on every private table; API also filters by user_id)
```

## Request path for one interview turn

1. The browser posts the answer with a `client_turn_id` and the `expected_version` it last saw.
2. The API locks the session row, rejects a stale version (409) or replays a duplicate turn, and marks the session `processing` with a token.
3. The workflow routes deterministically (follow-up, new topic or finish) and asks the provider for one validated question, **outside** any open database transaction.
4. If the inference gate is full, the API returns `503` with `Retry-After`. The client waits and retries; the turn is idempotent.
5. The new question and version are written only if the processing token still matches. That token is how deletion or a parallel retry cancels a late result.

## Boundaries that matter

| Concern | Where it lives |
|---|---|
| Identity | Supabase Auth; the API validates each bearer token with Supabase |
| Ownership | Explicit `user_id` predicates in every query, plus RLS as a second layer |
| Capacity | `MAX_CONCURRENT_INFERENCE`, `MAX_CONCURRENT_STT`, `MAX_CONCURRENT_TTS` non-blocking gates |
| Untrusted text | Resume, job, answers and retrieved notes are passed to models as data, never as instructions |
| Privacy | Raw PDFs and audio are not retained; cloud providers need per-session consent |
| Mocks | Test-only providers and `scripts/benchmark/bench_app.py` (guarded, local-database only) |

## Frontend structure

`src/pages` holds route-level screens; `src/components` holds the interview, voice, report and progress panels, which stay router-independent and individually tested. `src/services/api.ts` is the single HTTP path: it adds the token, retries busy 503s, and announces an expired sign-in. Theme tokens are CSS variables in `styles.css` (dark default, light via OS or Settings).

## Scaling path (not implemented)

The API is stateless apart from the database, so more Uvicorn workers or replicas are possible. Model inference would move behind the same provider and voice interfaces into separate workers with a durable queue. The benchmarks in `docs/benchmarks` show the inference gate is the first limit, long before the API itself.
