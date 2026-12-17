# Architecture overview

## Tracing a voice answer

Follow `backend/app/api/voice.py` from the transcription endpoint. After authentication, the handler checks recording consent, declared size and media type before loading the owned interview. Cloud speech requires separate session consent. An active unanswered question and an available speech slot are required before decoding.

The handler checks actual bytes as well as the declared length. A busy slot returns HTTP 503 with Retry-After. The client can offer typing while speech is unavailable. Transcription returns editable text with the question ID and session version. Submitting the answer is a separate operation.

See [upload tests](../../backend/tests/test_voice_api.py) and [capacity tests](../../backend/tests/test_backpressure.py).

## System layout

DryRun (formerly RoundZero) is a modular monolith: one React app, one FastAPI process, one PostgreSQL database, and local model runtimes. The database is the source of truth; the API keeps no interview state in memory. Candidate code in coding rounds runs only in the browser.

![Coding round: problem, editor, test results and complexity follow-up](../screenshots/coding-round-light.png)

```text
Browser (React + React Router)
  /dashboard /interviews/:id /resumes /reports/:id /coach /settings
  coding rounds: CodeMirror editor -> Web Worker runner
        Python on Pyodide (WebAssembly, self-hosted) | JavaScript; time limit by worker termination
        |  HTTPS JSON, bearer token (Supabase Auth)
        v
FastAPI  /api/v1  (auth -> ownership-checked SQL -> services)
  |-- resumes, jobs ........ PyMuPDF extraction -> editable context
  |-- interviews ........... LangGraph workflow, rebuilt from persisted turns + checkpoints
  |     |-- question provider adapter -> Ollama (default) | Groq (only with consent)
  |     '-- coding ........... verified problem bank, profile-based picking, result checks
  |-- voice ................ Faster-Whisper STT, Kokoro TTS (bounded gates)
  |-- reports .............. evaluator + pgvector retrieval -> rubric scores, PDF (ReportLab)
  |                          coding answers: tests passed + model code review (tests-only fallback)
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

## Coding round

1. `start` picks a problem from `app/coding/problems.json` (36 original problems, easy/medium/hard over 12 topics). Ranking uses tag matches with the role, resume and job description, role focus topics, weak topics (skill average below 70) and unpractised topics; problems already seen are skipped while unseen ones remain. No model call is needed.
2. The browser runs the code in a dedicated Web Worker: Python on Pyodide served from `/pyodide/<version>/` (copied from the npm package at build time), JavaScript directly. A run over its time limit (10 s Python, 5 s JavaScript) is stopped by terminating the worker. Tree and linked-list arguments are built by the same helpers in Python and TypeScript, and results are compared with the same rules (exact, sorted, sorted-nested, float).
3. `POST /interviews/{id}/coding-submissions` stores the code, explanations, hints used and per-test results on the turn. The server checks the results are consistent with the problem (every test once, counts match), then picks the next problem; adaptive difficulty steps up after a clean solve and down after passing under half.
4. The report scores correctness from the tests (50%) and asks the model to review efficiency, code quality and communication (50%), minus 4 points per hint. If no model is available, it falls back to a tests-only score and says so.

Expected outputs in the bank are generated from reference solutions in `backend/tests/coding_reference.py` by `scripts/build_coding_bank.py`; a test fails if the JSON drifts. See [decision 0017](../decisions/0017-coding-round.md) for the trade-offs (self-reported results, hidden tests visible to a determined user, no Java/C++).

## Boundaries that matter

| Concern | Where it lives |
|---|---|
| Identity | Supabase Auth; the API validates each bearer token with Supabase |
| Ownership | Explicit `user_id` predicates in every query, plus RLS as a second layer |
| Capacity | `MAX_CONCURRENT_INFERENCE`, `MAX_CONCURRENT_STT`, `MAX_CONCURRENT_TTS` non-blocking gates |
| Untrusted text | Resume, job, answers, code and retrieved notes are passed to models as data, never as instructions |
| Untrusted code | Runs only in the candidate's browser (Web Worker / WebAssembly), never on the server |
| Privacy | Raw PDFs and audio are not retained; cloud providers need per-session consent |
| Mocks | Test-only providers and `scripts/benchmark/bench_app.py` (guarded, local-database only) |

## Frontend structure

`src/pages` holds route-level screens; `src/components` holds the interview, voice, report and progress panels, which stay router-independent and individually tested. `src/coding` holds the coding room, editor, runner and shared harness; it is lazy-loaded so the main bundle does not carry CodeMirror. `src/services/api.ts` is the single HTTP path: it adds the token, retries busy 503s, and announces an expired sign-in. Theme tokens are CSS variables in `styles.css` (light by default, dark via OS or Settings; ink teal and amber palette).

## Scaling path (not implemented)

The API is stateless apart from the database, so more Uvicorn workers or replicas are possible. Model inference would move behind the same provider and voice interfaces into separate workers with a durable queue. The benchmarks in `docs/benchmarks` show the inference gate is the first limit, long before the API itself.
