# Deploying the API on Render (free, cloud mode)

The free Render web service has about 512 MB of memory, which is too small for the local models. `backend/Dockerfile.cloud` runs the same API in **cloud mode**:

| Feature | Local (your PC) | Cloud mode (Render) |
|---|---|---|
| Questions and scoring | Ollama, on your machine | Groq free API (cloud) |
| Speech-to-text | Faster-Whisper, on your machine | Groq Whisper (cloud) |
| Reading questions aloud | Kokoro voice | The browser's built-in voice |
| Report sources | Embedding search (pgvector) | PostgreSQL keyword search |
| Consent | Not needed | Required per interview: the UI shows a checkbox and the API refuses without it |

Measured on 16 December 2026 with only the cloud dependencies installed: about 160 MB at idle and 172 MB with 10 concurrent sessions (mocked model).

## 1. Get a Groq API key (free)
console.groq.com → API Keys → Create API Key. Copy it once; it is a secret. Models available differ by account: check console.groq.com → Settings → Limits. On 16 December 2026 the development account had `openai/gpt-oss-20b` (used below) and `whisper-large-v3-turbo`, but no Llama models; a model your account lacks fails with `model_not_found` in the Render logs. The free tier allowed about 100 chat requests a day per model, roughly 10–15 interviews including reports.

## 2. Get the Supabase connection string Render can reach
Render's free services use IPv4. Supabase's direct database host may be IPv6-only, so use the **pooler**: Supabase → your project → Connect → **Session pooler**. The host contains `pooler.supabase.com`. Change the start from `postgresql://` to `postgresql+psycopg://` and put in your database password. If your existing `DATABASE_URL` or `API_DATABASE_URL` in the root `.env` already uses a pooler host, reuse it.

## 3. Create the Render web service
Render → New → Web Service → connect GitHub → `Alok-28/RoundZero`.

| Setting | Value |
|---|---|
| Language / Runtime | Docker |
| Branch | `main` |
| Root Directory | leave empty |
| Dockerfile Path | `backend/Dockerfile.cloud` |
| Docker Build Context Directory | `backend` |
| Instance Type | Free |
| Health Check Path | `/api/v1/health/live` |

Environment variables (mark the secret ones as secret):

| Key | Value |
|---|---|
| `DATABASE_URL` | the pooler URL from step 2 (secret) |
| `SUPABASE_URL` | same value as `VITE_SUPABASE_URL` in Vercel |
| `SUPABASE_ANON_KEY` | same value as `VITE_SUPABASE_ANON_KEY` in Vercel |
| `GROQ_API_KEY` | your Groq key (secret) |
| `GROQ_MODEL` | `openai/gpt-oss-20b` (or another chat model your account lists) |
| `CORS_ORIGINS` | `https://round-zero-gamma.vercel.app` |

`LLM_PROVIDER=groq`, `STT_BACKEND=groq`, `TTS_BACKEND=browser` and `RETRIEVAL_BACKEND=keyword` are already set inside the image. Migrations run automatically on every start and are idempotent.

Check after the first deploy: open `https://YOUR-SERVICE.onrender.com/api/v1/config`. It should show `"cloud_model":true`. `/api/v1/health/ready` should return `{"status":"ok"}`.

## 4. Point Vercel at it
Vercel → project → Settings → Environment Variables → set `VITE_API_BASE_URL` to `https://YOUR-SERVICE.onrender.com` (no trailing slash) → Deployments → Redeploy.

## Good to know
- Free services sleep after 15 idle minutes; the first request then takes about a minute. The UI shows a "Still working…" banner instead of failing.
- Groq's free tier has per-minute and per-day limits; a limit shows as a clear error and you can retry later.
- Report sources need the curated notes in your Supabase database. If reports never show sources, run `python scripts/ingest_knowledge.py` once from `backend/` on your PC with `DATABASE_URL` pointing at Supabase.
- Your PC remains the full, private version. Nothing here changes local behaviour.
