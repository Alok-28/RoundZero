"""Concurrent interview-session load test against the API with MOCKED inference.

Each simulated session runs the real HTTP journey: create -> start -> answer x N -> recover (GET)
-> list -> finish -> delete. Question generation is mocked by bench_app.py (optionally with a
simulated delay), so results describe API + PostgreSQL + workflow overhead, NOT model latency.
Use inference_latency.py for real STT/LLM/TTS timings.

A 503 "inference busy" response is the server's documented backpressure (bounded inference gate).
The client retries it with capped exponential backoff, like the UI should, and it is reported
separately from errors.

Usage (from backend/, with a local PostgreSQL at DATABASE_URL already migrated):
    python scripts/benchmark/api_load.py --levels 1,2,5,10 --answers 3
    python scripts/benchmark/api_load.py --mock-delay-ms 1500 --label simulated-inference
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import socket
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx

BACKEND = Path(__file__).resolve().parents[2]
REPO = BACKEND.parent
BUSY_RETRIES = 8


@dataclass
class LevelStats:
    concurrency: int
    latencies: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    statuses: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    busy_retries: int = 0
    errors: list[str] = field(default_factory=list)
    sessions_ok: int = 0
    session_seconds: list[float] = field(default_factory=list)
    wall_seconds: float = 0.0
    server_cpu_percent: float | None = None
    server_rss_mb: float | None = None
    rounds: int = 1


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) - 1) * pct / 100
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


async def call(client: httpx.AsyncClient, stats: LevelStats, name: str, method: str, url: str, **kwargs) -> httpx.Response:
    delay = 0.1
    for attempt in range(BUSY_RETRIES + 1):
        started = time.perf_counter()
        response = await client.request(method, url, **kwargs)
        stats.latencies[name].append((time.perf_counter() - started) * 1000)
        stats.statuses[str(response.status_code)] += 1
        if response.status_code == 503 and attempt < BUSY_RETRIES:
            stats.busy_retries += 1
            await asyncio.sleep(delay)
            delay = min(delay * 2, 2.0)
            continue
        return response
    return response


async def run_session(base_url: str, stats: LevelStats, answers: int, duration: int) -> None:
    user = uuid4()
    headers = {"Authorization": f"Bearer bench-{user}"}
    session_id = None
    started = time.perf_counter()
    async with httpx.AsyncClient(base_url=base_url, headers=headers, timeout=120) as client:
        try:
            created = await call(client, stats, "create", "POST", "/api/v1/interviews", json={
                "role": "Backend developer", "mode": "technical", "difficulty": "adaptive",
                "duration_seconds": duration,
                # Inference is mocked, so nothing leaves the machine; consent is sent so the
                # harness also works against a server configured for a cloud model.
                "allow_cloud_processing": True,
            })
            created.raise_for_status()
            session_id = created.json()["id"]
            view = await call(client, stats, "start", "POST", f"/api/v1/interviews/{session_id}/start")
            view.raise_for_status()
            for index in range(answers):
                body = view.json()
                if body["status"] == "completed":
                    break
                view = await call(client, stats, "answer", "POST", f"/api/v1/interviews/{session_id}/turns", json={
                    "client_turn_id": str(uuid4()), "expected_version": body["version"],
                    "answer": f"Benchmark answer {index + 1}: I would read the query plan and check indexes.",
                })
                view.raise_for_status()
            (await call(client, stats, "recover", "GET", f"/api/v1/interviews/{session_id}")).raise_for_status()
            (await call(client, stats, "list", "GET", "/api/v1/interviews?limit=20")).raise_for_status()
            (await call(client, stats, "finish", "POST", f"/api/v1/interviews/{session_id}/finish")).raise_for_status()
            stats.sessions_ok += 1
            stats.session_seconds.append(time.perf_counter() - started)
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            detail = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else type(exc).__name__
            stats.errors.append(str(detail))
        finally:
            if session_id:
                deleted = await call(client, stats, "delete", "DELETE", f"/api/v1/interviews/{session_id}")
                if deleted.status_code != 204:
                    stats.errors.append(f"cleanup {deleted.status_code}")


def proc_cpu_seconds(pid: int) -> float | None:
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")
    except (OSError, IndexError, ValueError, AttributeError):
        return None


def proc_rss_mb(pid: int) -> float | None:
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1]) / 1024
    except (OSError, ValueError):
        return None
    return None


async def run_client(base_url: str, stats: LevelStats, answers: int, duration: int, rounds: int) -> None:
    for _ in range(rounds):
        await run_session(base_url, stats, answers, duration)


async def run_level(base_url: str, concurrency: int, answers: int, duration: int, rounds: int, pid: int | None) -> LevelStats:
    stats = LevelStats(concurrency)
    stats.rounds = rounds
    cpu_before = proc_cpu_seconds(pid) if pid else None
    started = time.perf_counter()
    await asyncio.gather(*(run_client(base_url, stats, answers, duration, rounds) for _ in range(concurrency)))
    stats.wall_seconds = time.perf_counter() - started
    if pid and cpu_before is not None:
        cpu_after = proc_cpu_seconds(pid)
        if cpu_after is not None:
            stats.server_cpu_percent = 100 * (cpu_after - cpu_before) / stats.wall_seconds
        stats.server_rss_mb = proc_rss_mb(pid)
    return stats


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def start_server(mock_delay_ms: int) -> tuple[subprocess.Popen, str]:
    port = free_port()
    env = {**os.environ, "ROUNDZERO_BENCHMARK_MODE": "1", "BENCH_MOCK_LLM_DELAY_MS": str(mock_delay_ms),
           "PYTHONPATH": str(BACKEND) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "bench_app:app", "--app-dir", str(Path(__file__).parent),
         "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning", "--no-access-log"],
        cwd=BACKEND, env=env,
    )
    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 60
    while time.time() < deadline:
        if process.poll() is not None:
            raise SystemExit("Benchmark server exited; check DATABASE_URL and ROUNDZERO_BENCHMARK_MODE guards")
        try:
            if httpx.get(f"{base_url}/api/v1/health/ready", timeout=2).status_code == 200:
                return process, base_url
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    process.terminate()
    raise SystemExit("Benchmark server did not become ready within 60 seconds")


def fmt(value: float | None, digits: int = 1) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def summarize(levels: list[LevelStats]) -> list[dict]:
    rows = []
    for stats in levels:
        endpoints = {
            name: {"count": len(values), "p50_ms": percentile(values, 50), "p95_ms": percentile(values, 95),
                   "max_ms": max(values)}
            for name, values in sorted(stats.latencies.items())
        }
        everything = [v for values in stats.latencies.values() for v in values]
        rows.append({
            "concurrency": stats.concurrency,
            "sessions_ok": stats.sessions_ok,
            "sessions_total": stats.concurrency * stats.rounds,
            "sessions_failed": stats.concurrency * stats.rounds - stats.sessions_ok,
            "sessions_per_minute": 60 * stats.sessions_ok / stats.wall_seconds if stats.wall_seconds else None,
            "requests": len(everything),
            "all_p50_ms": percentile(everything, 50),
            "all_p95_ms": percentile(everything, 95),
            "session_p50_s": percentile(stats.session_seconds, 50),
            "session_p95_s": percentile(stats.session_seconds, 95),
            "wall_seconds": stats.wall_seconds,
            "busy_503_retries": stats.busy_retries,
            "status_counts": dict(stats.statuses),
            "errors": stats.errors,
            "server_cpu_percent": stats.server_cpu_percent,
            "server_rss_mb": stats.server_rss_mb,
            "endpoints": endpoints,
        })
    return rows


def markdown(meta: dict, rows: list[dict]) -> str:
    lines = [
        f"# API load benchmark: {meta['label']}",
        "",
        f"- Recorded: {meta['recorded_at']} on {meta['platform']} ({meta['cpu_count']} logical CPUs), Python {meta['python']}",
        f"- Inference: **mocked** (`{meta['mock_model']}`), simulated delay {meta['mock_delay_ms']} ms; inference gate = {meta['max_concurrent_inference']}",
        f"- Database: {meta['database']}; one Uvicorn worker; {meta['answers']} answers per session; {meta['rounds']} sequential sessions per concurrent client; one warm-up session excluded",
        "- Each session: create, start, answers, recover, list, finish, delete. Every row is one observed run, not a capacity guarantee.",
        "",
        "| Concurrent sessions | Completed | Requests | p50 ms | p95 ms | Session p50 s | Session p95 s | Sessions/min | 503 retries | Server CPU % | Server RSS MB |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['concurrency']} | {r['sessions_ok']}/{r['sessions_total']} | {r['requests']} | {fmt(r['all_p50_ms'])} | "
            f"{fmt(r['all_p95_ms'])} | {fmt(r['session_p50_s'], 2)} | {fmt(r['session_p95_s'], 2)} | {fmt(r['sessions_per_minute'], 0)} | "
            f"{r['busy_503_retries']} | {fmt(r['server_cpu_percent'], 0)} | {fmt(r['server_rss_mb'], 0)} |"
        )
    lines += ["", "## Per-endpoint latency (ms, p50 / p95)", "",
              "| Sessions | " + " | ".join(sorted(rows[-1]["endpoints"])) + " |",
              "|---|" + "---|" * len(rows[-1]["endpoints"])]
    for r in rows:
        cells = [f"{fmt(e['p50_ms'])} / {fmt(e['p95_ms'])}" for _, e in sorted(r["endpoints"].items())]
        lines.append(f"| {r['concurrency']} | " + " | ".join(cells) + " |")
    errors = [f"- {r['concurrency']} sessions: {', '.join(r['errors'])}" for r in rows if r["errors"]]
    lines += ["", "## Errors", ""] + (errors or ["None observed."])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--levels", default="1,2,5,10", help="comma-separated concurrent session counts")
    parser.add_argument("--answers", type=int, default=3)
    parser.add_argument("--duration", type=int, default=900, choices=[300, 900, 1800])
    parser.add_argument("--rounds", type=int, default=3, help="sequential sessions per concurrent client")
    parser.add_argument("--mock-delay-ms", type=int, default=0)
    parser.add_argument("--base-url", help="use an already running bench_app server instead of starting one")
    parser.add_argument("--label", default="mocked-inference")
    parser.add_argument("--out-dir", default=str(REPO / "docs" / "benchmarks"))
    parser.add_argument("--no-write", action="store_true", help="print only (used by the CI smoke run)")
    args = parser.parse_args()
    levels = [int(level) for level in args.levels.split(",") if level.strip()]

    from sqlalchemy.engine import make_url

    from app.core.config import get_settings

    settings = get_settings()
    process = None
    base_url = args.base_url
    if not base_url:
        process, base_url = start_server(args.mock_delay_ms)
    try:
        asyncio.run(run_level(base_url, 1, args.answers, args.duration, 1, None))  # warm-up, discarded
        results = [asyncio.run(run_level(base_url, n, args.answers, args.duration, args.rounds, process.pid if process else None))
                   for n in levels]
    finally:
        if process:
            process.terminate()
            process.wait(timeout=10)
    db = make_url(settings.database_url)
    meta = {
        "label": args.label,
        "recorded_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "mock_model": "mock-benchmark-only",
        "mock_delay_ms": args.mock_delay_ms,
        "max_concurrent_inference": settings.max_concurrent_inference,
        "database": f"PostgreSQL at {db.host}:{db.port or 5432}",
        "answers": args.answers,
        "rounds": args.rounds,
    }
    rows = summarize(results)
    report = markdown(meta, rows)
    print(report)
    if not args.no_write:
        out_dir = Path(args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = f"api-load-{args.label}"
        (out_dir / f"{stem}.json").write_text(json.dumps({"meta": meta, "levels": rows}, indent=2))
        (out_dir / f"{stem}.md").write_text(report)
        print(f"Wrote {out_dir / stem}.md and .json")
    if any(r["sessions_failed"] for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
