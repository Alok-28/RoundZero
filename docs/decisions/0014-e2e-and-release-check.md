# Day 14: end-to-end journey, regression and release check

## Primary-journey test
`frontend/e2e/journey.e2e.ts` (Playwright, Chromium) drives the real UI against the real FastAPI app and a local PostgreSQL database. `backend/scripts/e2e/e2e_app.py` replaces only Supabase sign-in, question generation and answer scoring, with labelled deterministic stand-ins. It refuses to start without `ROUNDZERO_E2E_MODE=1` or against a non-local database.

The journey covers:
- sign-in, the empty dashboard and profile;
- resume upload, review and correction, and a job description;
- a personalised interview with typed answers, including a full page reload mid-session;
- finishing, the report with evidence and a PDF download;
- progress and the dashboard reflecting scores;
- a second user blocked from the first user's interview;
- deletion that removes the report and progress.

Voice and real-model quality are out of scope here and covered by the opt-in integration tests and benchmarks.

## Bug found by the journey
Opening a finished interview could leave the report stuck on "being prepared". Two report requests can overlap (React development double effects, a reload or a second tab). The one that generates the report can have its result discarded, while the other only sees `pending`. `ReportPanel` now re-checks a pending report every 2 seconds, up to 3 minutes. A unit test reproduces the case, and the journey passed 3 of 3 repeated runs after the fix (it had failed 3 of 3 before).

## CI
A new `e2e` job runs the journey with a pgvector service and uploads traces on failure. Fixture: `frontend/e2e/fixtures/sample-resume.pdf`, a synthetic resume generated with ReportLab.

## Not done
No demo video was recorded: a real demo needs the local models on the development PC, and `docs/demo-script.md` gives the shot list. The real Ollama benchmark and end-to-end voice-turn latency also still need to be run on that PC.
