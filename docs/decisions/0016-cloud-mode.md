# Cloud mode for free hosting

## Why
Free web services offer about 512 MB of memory. Faster-Whisper, Kokoro and PyTorch with MiniLM do not fit, and Ollama cannot run there. Cloud mode keeps one codebase and switches only the heavy parts by environment variables.

## What changed
- **Lazy imports:** Faster-Whisper and Kokoro now load inside their loader functions. Embeddings already did. The API starts without them installed, and a test checks that importing the app loads none of these libraries.
- **`STT_BACKEND`** (`local` | `groq` | `off`): Groq Whisper receives a re-encoded 16 kHz mono WAV after the same 120-second bound check. It is refused (403) for sessions without cloud consent.
- **`TTS_BACKEND=browser`:** the server reports no voice, and the UI goes straight to the browser's speech synthesis.
- **`RETRIEVAL_BACKEND`** (`embeddings` | `keyword` | `off`): keyword mode runs PostgreSQL full-text search (an OR of sanitised terms, ranked by `ts_rank_cd`) over the same curated notes. Notes sharing no term are not returned, so weak evidence still yields no citation. The evaluator still validates cited IDs.
- **Consent:** when `LLM_PROVIDER` is not local, creating an interview without `allow_cloud_processing` returns 422. The UI shows a consent checkbox naming Groq and what is sent.
- **`GET /api/v1/config`:** a public, secret-free description of server capabilities, so the UI adapts (consent, recorder, voice).
- **Slow requests:** after 8 seconds the UI says a sleeping server can take up to a minute, instead of looking broken.
- **Image:** `backend/Dockerfile.cloud` and `requirements-cloud.txt` (a subset of the pinned dependencies, checked by a test). It honours `PORT`, runs migrations on start, uses one worker and runs as non-root. CI builds it on every push.

## Measured
With only the cloud requirements installed, a cloud-mode server used 160 MB at idle and 170–172 MB under 1–10 concurrent mocked sessions, with every session completing. Backend: 46 passed, 79.6% coverage. Frontend: 24 tests. The Playwright journey passed in local mode.

## Not verified
A real Groq call: no key was available in the build environment, so the Groq requests were tested against mocked HTTP responses. The first Render deploy and a real Groq call are the remaining checks.
