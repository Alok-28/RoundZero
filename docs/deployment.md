# Deployment feasibility (checked 15 December 2026)

The required deployment is the **reproducible local demo** (spec section 1). A public deployment is optional and must stay at INR 0 with no credit card. Free tiers change often. Re-check each provider's current terms before relying on this page.

## What the backend needs

The API alone used about 280 MB RSS in the benchmark. Local voice and retrieval add model weights and memory: Faster-Whisper `base.en`, Kokoro ONNX, MiniLM with PyTorch, and Ollama with Qwen2.5 3B (several GB). Warm question generation took about 4 s on the development PC. CPU-only voice measured an STT real-time factor of 0.18 and a TTS factor of 0.57 in the sandbox.

## Options

| Option | Fits? | Notes |
|---|---|---|
| **Local demo (Docker Compose or two terminals)** | **Yes: recommended** | Full feature set, no cost, data stays on the machine. Record the demo video from this setup. |
| Frontend on Vercel Hobby, API local | Partly | The static build deploys, but browsers call `localhost:8000`, so the API must run on the viewer's machine. Hobby is limited to personal, non-commercial use, so it suits a portfolio, not a product. |
| Render free web service for the API, **cloud mode** | **Yes, with trade-offs**: see [deployment-render.md](deployment-render.md). Groq replaces the local models, the browser speaks questions, keyword search replaces embeddings, and consent is required. |
| Render free web service with the local models | No | 512 MB RAM and 0.1 CPU are below the model requirements. Free services sleep after 15 idle minutes, take about a minute to wake, and lose local files. The free database expires after 30 days. |
| Hugging Face Spaces (Docker) | No longer free | The docs still list a free 2 vCPU / 16 GB CPU Basic tier. Since mid-2026, however, staff say compute (Docker or Gradio) Spaces need a paid plan. |
| Text-only cloud mode (API on a small free host + Groq free quota) | Untested | Would drop local voice and embeddings and needs explicit cloud-processing consent for every session. Not built; treat it as future work. |

## If a public frontend is wanted later

1. Build with `VITE_API_BASE_URL` pointing to an HTTPS API you control. Add the deployed origin to `CORS_ORIGINS`.
2. Add the deployed URL to Supabase Auth's allowed redirect and site URLs.
3. Never put the database password or service-role key in `VITE_*` variables.
4. A single-page app needs a rewrite of all paths to `index.html` so that `/interviews/:id` and other deep links load.
