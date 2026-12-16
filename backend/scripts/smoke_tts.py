"""Generate one local Kokoro question audio sample for setup verification."""

import time
from pathlib import Path

from app.voice.tts import load_synthesizer, synthesize_question


def main() -> None:
    started = time.perf_counter()
    synthesizer = load_synthesizer()
    print(f"Voices available: {len(synthesizer.get_voices())}")
    audio = synthesize_question("How would you investigate a slow SQL query?")
    output = Path(__file__).resolve().parents[1] / ".tmp" / "question-sample.wav"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(audio)
    print(f"WAV bytes: {len(audio)}")
    print(f"Elapsed seconds: {time.perf_counter() - started:.2f}")


if __name__ == "__main__":
    main()
