# API load benchmark: mocked-inference-sandbox

- Recorded: 2026-12-15 11:49 UTC on Linux-6.8.0-149-generic-x86_64-with-glibc2.35 (4 logical CPUs), Python 3.12.16
- Inference: **mocked** (`mock-benchmark-only`), simulated delay 0 ms; inference gate = 1
- Database: PostgreSQL at 127.0.0.1:55432; one Uvicorn worker; 3 answers per session; 3 sequential sessions per concurrent client; one warm-up session excluded
- Each session: create, start, answers, recover, list, finish, delete. Every row is one observed run, not a capacity guarantee.

| Concurrent sessions | Completed | Requests | p50 ms | p95 ms | Session p50 s | Session p95 s | Sessions/min | 503 retries | Server CPU % | Server RSS MB |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 3/3 | 27 | 13.1 | 27.8 | 0.18 | 0.19 | 317 | 0 | 48 | 281 |
| 2 | 6/6 | 54 | 23.4 | 51.3 | 0.26 | 0.33 | 399 | 0 | 59 | 281 |
| 5 | 15/15 | 136 | 67.1 | 132.9 | 0.67 | 0.89 | 396 | 1 | 82 | 282 |
| 10 | 30/30 | 270 | 144.9 | 357.4 | 1.36 | 1.57 | 384 | 0 | 83 | 283 |

## Per-endpoint latency (ms, p50 / p95)

| Sessions | answer | create | delete | finish | list | recover | start |
|---|---|---|---|---|---|---|---|
| 1 | 24.1 / 29.9 | 13.1 / 14.7 | 5.4 / 5.6 | 8.4 / 11.0 | 8.2 / 9.6 | 7.3 / 10.8 | 20.5 / 23.5 |
| 2 | 37.0 / 51.1 | 38.4 / 85.6 | 15.0 / 45.6 | 13.3 / 19.6 | 9.4 / 12.7 | 13.5 / 15.1 | 24.3 / 36.6 |
| 5 | 100.8 / 132.7 | 89.4 / 187.3 | 19.6 / 83.3 | 43.7 / 85.5 | 39.2 / 80.9 | 39.9 / 59.9 | 107.5 / 132.3 |
| 10 | 185.0 / 375.3 | 263.2 / 444.6 | 73.8 / 221.7 | 87.9 / 209.2 | 77.8 / 128.3 | 77.6 / 169.6 | 150.1 / 252.1 |

## Errors

None observed.
