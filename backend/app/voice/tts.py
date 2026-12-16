import io
import threading
import wave
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from app.core.config import get_settings

if TYPE_CHECKING:  # Imported lazily so cloud deployments need not install Kokoro.
    from kokoro_onnx import Kokoro

MODEL_DIR = Path(__file__).resolve().parents[2] / ".models" / "kokoro"
MODEL_PATH = MODEL_DIR / "kokoro-v1.0.onnx"
VOICES_PATH = MODEL_DIR / "voices-v1.0.bin"
MAX_QUESTION_CHARS = 1000
MAX_SPEECH_SECONDS = 90
TTS_GATE = threading.BoundedSemaphore(max(1, get_settings().max_concurrent_tts))


class SpeechSynthesisUnavailable(Exception):
    pass


@lru_cache(maxsize=1)
def load_synthesizer() -> "Kokoro":
    if not MODEL_PATH.is_file() or not VOICES_PATH.is_file():
        raise SpeechSynthesisUnavailable("Local voice model is not installed")
    try:
        from kokoro_onnx import Kokoro

        return Kokoro(str(MODEL_PATH), str(VOICES_PATH))
    except Exception as exc:
        raise SpeechSynthesisUnavailable("Local voice model could not load") from exc


def synthesize_question(question: str) -> bytes:
    if not question.strip() or len(question) > MAX_QUESTION_CHARS:
        raise SpeechSynthesisUnavailable("Question cannot be spoken")
    settings = get_settings()
    if settings.tts_backend != "kokoro":
        raise SpeechSynthesisUnavailable("Server voice is not enabled")
    try:
        samples, sample_rate = load_synthesizer().create(
            question, voice=settings.tts_voice, speed=1.0, lang="en-us"
        )
    except SpeechSynthesisUnavailable:
        raise
    except Exception as exc:
        raise SpeechSynthesisUnavailable("Local voice generation failed") from exc
    if sample_rate <= 0 or samples.size == 0 or samples.size > sample_rate * MAX_SPEECH_SECONDS:
        raise SpeechSynthesisUnavailable("Generated speech is unavailable")
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype(np.int16)
    output = io.BytesIO()
    with wave.open(output, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(sample_rate)
        writer.writeframes(pcm.tobytes())
    return output.getvalue()
