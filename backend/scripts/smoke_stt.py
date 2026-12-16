"""Decode and transcribe a local audio file without retaining it."""

import sys
import time
from pathlib import Path

from app.voice.stt import decode_audio_bounded, transcribe_pcm


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/smoke_stt.py <audio-file>")
    path = Path(sys.argv[1])
    if path.stat().st_size > 10 * 1024 * 1024:
        raise SystemExit("Audio file exceeds 10 MB")
    started = time.perf_counter()
    pcm = decode_audio_bounded(path.read_bytes())
    result = transcribe_pcm(pcm)
    print(f"Model: {result.model}")
    print(f"Duration seconds: {result.duration_seconds}")
    print(f"Transcript: {result.text}")
    print(f"Elapsed seconds: {time.perf_counter() - started:.2f}")


if __name__ == "__main__":
    main()
