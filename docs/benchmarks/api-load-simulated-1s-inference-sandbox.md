# API load benchmark: simulated-1s-inference-sandbox

- Recorded: 2026-12-15 11:52 UTC on Linux-6.8.0-149-generic-x86_64-with-glibc2.35 (4 logical CPUs), Python 3.12.16
- Inference: **mocked** (`mock-benchmark-only`), simulated delay 1000 ms; inference gate = 1
- Database: PostgreSQL at 127.0.0.1:55432; one Uvicorn worker; 3 answers per session; 1 sequential sessions per concurrent client; one warm-up session excluded
- Each session: create, start, answers, recover, list, finish, delete. Every row is one observed run, not a capacity guarantee.

| Concurrent sessions | Completed | Requests | p50 ms | p95 ms | Session p50 s | Session p95 s | Sessions/min | 503 retries | Server CPU % | Server RSS MB |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1/1 | 9 | 31.0 | 1049.8 | 4.29 | 4.29 | 14 | 0 | 4 | 282 |
| 2 | 2/2 | 24 | 20.3 | 1048.4 | 6.89 | 9.19 | 13 | 6 | 3 | 282 |
| 5 | 4/5 | 82 | 44.4 | 1047.8 | 15.53 | 18.85 | 12 | 43 | 6 | 283 |
| 10 | 3/10 | 118 | 49.3 | 1050.0 | 10.08 | 13.85 | 12 | 70 | 12 | 283 |

## Per-endpoint latency (ms, p50 / p95)

| Sessions | answer | create | delete | finish | list | recover | start |
|---|---|---|---|---|---|---|---|
| 1 | 1047.7 / 1050.9 | 13.5 / 13.5 | 16.3 / 16.3 | 31.0 / 31.0 | 17.0 / 17.0 | 8.5 / 8.5 | 1033.8 / 1033.8 |
| 2 | 1040.1 / 1053.8 | 40.4 / 58.5 | 6.6 / 7.5 | 12.9 / 14.7 | 12.7 / 13.7 | 10.3 / 13.3 | 23.6 / 1031.2 |
| 5 | 39.5 / 1070.1 | 131.1 / 215.1 | 7.7 / 13.4 | 11.3 / 21.1 | 11.0 / 16.7 | 9.8 / 16.2 | 52.8 / 1049.4 |
| 10 | 1049.9 / 1053.6 | 282.3 / 445.1 | 19.4 / 25.2 | 15.9 / 24.9 | 16.4 / 18.8 | 18.7 / 21.9 | 49.3 / 192.7 |

## Errors

- 5 sessions: 503
- 10 sessions: 503, 503, 503, 503, 503, 503, 503
