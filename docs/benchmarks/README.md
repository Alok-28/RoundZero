# Benchmarks

Every number here is one observed run on the named machine. None is a capacity or latency guarantee.
Mocked-API load and real-inference latency are measured separately, as section 12 of the spec requires.

| File | What it measures | Where it ran |
|---|---|---|
| `api-load-mocked-inference-sandbox.md` | API + PostgreSQL + workflow overhead, inference mocked with no delay | Linux sandbox VM, 4 vCPU / 3 GB, local PostgreSQL 16 + pgvector 0.6.2 |
| `api-load-simulated-1s-inference-sandbox.md` | Same journey with a simulated 1 s model call behind the inference gate | Same sandbox |
| `inference-voice-sandbox.md` | Real Faster-Whisper `base.en` STT and Kokoro TTS on CPU | Same sandbox (Ollama was not reachable there) |
| `inference-local.md` | Real STT + Ollama + TTS and a sequential voice turn | **Not yet recorded:** run on the development PC (command below) |

## Commands

From `backend/`, with a migrated **local** database in `DATABASE_URL` (the harness refuses a remote host such as hosted Supabase):

```powershell
python scripts/benchmark/api_load.py --levels 1,2,5,10 --answers 3 --rounds 3 --label mocked-inference-local
python scripts/benchmark/api_load.py --levels 1,2,5,10 --answers 3 --rounds 1 --mock-delay-ms 1000 --label simulated-1s-inference-local
python scripts/benchmark/inference_latency.py --runs 5 --label local
```

`inference_latency.py` needs `prepare_stt.py`, `prepare_tts.py`, `ollama pull qwen2.5:3b`, and the `backend/.tmp/speech-sample.wav` fixture. Optional interactive load UI: `pip install -e ".[bench]"`, then run `scripts/benchmark/bench_app.py` with `ROUNDZERO_BENCHMARK_MODE=1` and `locust -f scripts/benchmark/locustfile.py`.

## What the sandbox runs show (15 December 2026)

- **API overhead is small next to inference.** With mocked inference, one session (create, start, 3 answers, recover, list, finish, delete) took 0.18 s at p50 and every request stayed under 30 ms p95. At 10 concurrent sessions all 30 sessions completed with no errors; request p95 grew to 357 ms.
- **One Uvicorn worker saturates early.** Throughput levelled at about 400 sessions/min from 2 concurrent sessions upward while server CPU reached 83 %. Latency grows with queueing rather than failing. Two levers exist, and neither is applied yet: more workers or replicas (the API is stateless), and a database pool larger than the current 5 connections.
- **The inference gate is the real limit.** With a simulated 1 s model and `MAX_CONCURRENT_INFERENCE=1`, total throughput was about 12–14 sessions/min at every concurrency level. Excess requests got fast 503 responses, as designed: no pile-up, CPU under 15 %. The harness retries 503 with capped backoff, about 9 s in total. That budget ran out for 1 of 5 sessions at 5 concurrent users and for 7 of 10 at 10. Real Qwen2.5 3B calls measured about 3.8 s warm on the development PC (Day 3), so expect "busy" responses with 2–3 simultaneous real users.
- **Voice on CPU is usable for push-to-talk.** Warm STT transcribed 4.5 s of speech in 0.80 s (real-time factor 0.18). Warm TTS produced 5.8 s of speech in 3.26 s (RTF 0.57). Cold calls including model load took 3.4 s (STT) and 7.8 s (TTS), which supports loading models at startup.

## Known gaps

- The development-PC run with real Ollama is still missing, so there is no measured end-to-end voice-turn latency yet.
- The UI shows a busy 503 as an error and does not retry it automatically.
- Report generation (evaluator + RAG) is not part of the load journey.
- These runs measure a single API process. No multi-worker or multi-replica test has been done.
