"""Measure REAL local inference latency: Faster-Whisper STT, Ollama question generation, Kokoro TTS.

Reports the first (cold: includes model load) call separately from warm calls, then times a
sequential voice turn (STT -> next question -> TTS) the way one interview turn runs. Only local
providers are allowed; nothing is sent to a cloud service. Results are single-machine observations.

Usage (from backend/, after prepare_stt.py, prepare_tts.py and `ollama pull <model>`):
    python scripts/benchmark/inference_latency.py --runs 5
    python scripts/benchmark/inference_latency.py --skip-llm --label voice-only
"""

from __future__ import annotations

import argparse
import io
import json
import os
import platform
import time
import wave
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[2]
REPO = BACKEND.parent
DEFAULT_AUDIO = BACKEND / ".tmp" / "speech-sample.wav"
QUESTION = "How would you investigate a slow SQL query in a production PostgreSQL database?"


def percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    rank = (len(ordered) - 1) * pct / 100
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def timed(fn: Callable[[], Any]) -> tuple[float, Any]:
    started = time.perf_counter()
    result = fn()
    return time.perf_counter() - started, result


def wav_seconds(data: bytes) -> float:
    with wave.open(io.BytesIO(data)) as handle:
        return handle.getnframes() / handle.getframerate()


def summary(name: str, cold: float | None, warm: list[float], extra: dict | None = None) -> dict:
    return {"stage": name, "cold_s": cold, "warm_runs": len(warm), "warm_p50_s": percentile(warm, 50),
            "warm_p95_s": percentile(warm, 95), "warm_max_s": max(warm) if warm else None, **(extra or {})}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=5, help="warm runs per stage after the cold call")
    parser.add_argument("--audio", type=Path, default=DEFAULT_AUDIO)
    parser.add_argument("--skip-llm", action="store_true")
    parser.add_argument("--skip-stt", action="store_true")
    parser.add_argument("--skip-tts", action="store_true")
    parser.add_argument("--label", default="local")
    parser.add_argument("--out-dir", type=Path, default=REPO / "docs" / "benchmarks")
    args = parser.parse_args()

    from app.core.config import get_settings

    settings = get_settings()
    stages: list[dict] = []

    if not args.skip_stt:
        from app.voice.stt import decode_audio_bounded, transcribe_pcm

        audio = args.audio.read_bytes()

        def stt_fn() -> str:
            return transcribe_pcm(decode_audio_bounded(audio)).text

        cold, _ = timed(stt_fn)
        warm = [timed(stt_fn)[0] for _ in range(args.runs)]
        seconds = wav_seconds(audio)
        p50 = percentile(warm, 50)
        stages.append(summary("STT (Faster-Whisper)", cold, warm, {
            "model": settings.stt_model, "audio_s": round(seconds, 2),
            "real_time_factor_p50": round(p50 / seconds, 3) if p50 else None}))

    if not args.skip_llm:
        if settings.llm_provider != "ollama":
            raise SystemExit("Refusing to benchmark a non-local LLM provider; set LLM_PROVIDER=ollama")
        from app.schemas.question import QuestionRequest
        from app.services.questions import generate_question

        def llm_fn(previous: str = QUESTION, answer: str = "I would look at the query plan.") -> str:
            request = QuestionRequest(role="Backend developer", mode="technical", difficulty="medium",
                                      previous_questions=[previous], last_answer=answer)
            return generate_question(request, settings).question.question_text

        cold, _ = timed(llm_fn)
        warm = [timed(llm_fn)[0] for _ in range(args.runs)]
        stages.append(summary("LLM next question (Ollama)", cold, warm, {"model": settings.ollama_model}))

    if not args.skip_tts:
        from app.voice.tts import synthesize_question

        def tts_fn(text: str = QUESTION) -> bytes:
            return synthesize_question(text)

        cold, sample = timed(tts_fn)
        warm = [timed(tts_fn)[0] for _ in range(args.runs)]
        seconds = wav_seconds(sample)
        p50 = percentile(warm, 50)
        stages.append(summary("TTS (Kokoro)", cold, warm, {
            "voice": settings.tts_voice, "speech_s": round(seconds, 2),
            "real_time_factor_p50": round(p50 / seconds, 3) if p50 else None}))

    if not (args.skip_stt or args.skip_llm or args.skip_tts):
        turns = []
        for _ in range(args.runs):
            started = time.perf_counter()
            transcript = stt_fn()
            question = llm_fn(QUESTION, transcript or "No answer")
            tts_fn(question[:1000])
            turns.append(time.perf_counter() - started)
        stages.append(summary("Voice turn (STT + LLM + TTS, sequential)", None, turns))

    meta = {
        "label": args.label,
        "recorded_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "platform": platform.platform(),
        "processor": platform.processor() or "unknown",
        "cpu_count": os.cpu_count(),
        "python": platform.python_version(),
        "runs": args.runs,
    }
    lines = [f"# Local inference latency: {args.label}", "",
             f"- Recorded: {meta['recorded_at']} on {meta['platform']} ({meta['processor']}, {meta['cpu_count']} logical CPUs)",
             f"- One process, CPU inference unless the runtime chose otherwise; cold = first call including model load; {args.runs} warm runs.",
             "- Single-machine observations, not latency guarantees.", "",
             "| Stage | Model | Cold s | Warm p50 s | Warm p95 s | Warm max s | Notes |", "|---|---|---|---|---|---|---|"]

    def fmt(value: float | None) -> str:
        return "n/a" if value is None else f"{value:.2f}"

    for stage in stages:
        model = stage.get("model") or stage.get("voice") or ""
        notes = []
        if "audio_s" in stage:
            notes.append(f"{stage['audio_s']} s audio, RTF {stage['real_time_factor_p50']}")
        if "speech_s" in stage:
            notes.append(f"{stage['speech_s']} s speech, RTF {stage['real_time_factor_p50']}")
        lines.append(f"| {stage['stage']} | {model} | {fmt(stage['cold_s'])} | {fmt(stage['warm_p50_s'])} | "
                     f"{fmt(stage['warm_p95_s'])} | {fmt(stage['warm_max_s'])} | {'; '.join(notes)} |")
    report = "\n".join(lines) + "\n"
    print(report)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"inference-{args.label}"
    (args.out_dir / f"{stem}.json").write_text(json.dumps({"meta": meta, "stages": stages}, indent=2))
    (args.out_dir / f"{stem}.md").write_text(report)
    print(f"Wrote {args.out_dir / stem}.md and .json")


if __name__ == "__main__":
    main()
