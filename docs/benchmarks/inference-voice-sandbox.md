# Local inference latency: voice-sandbox

- Recorded: 2026-12-15 11:54 UTC on Linux-6.8.0-149-generic-x86_64-with-glibc2.35 (x86_64, 4 logical CPUs)
- One process, CPU inference unless the runtime chose otherwise; cold = first call including model load; 5 warm runs.
- Single-machine observations, not latency guarantees.

| Stage | Model | Cold s | Warm p50 s | Warm p95 s | Warm max s | Notes |
|---|---|---|---|---|---|---|
| STT (Faster-Whisper) | base.en | 3.43 | 0.80 | 0.81 | 0.81 | 4.52 s audio, RTF 0.177 |
| TTS (Kokoro) | af_sarah | 7.80 | 3.26 | 3.37 | 3.39 | 5.76 s speech, RTF 0.567 |
