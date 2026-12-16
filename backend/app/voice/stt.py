import io
import threading
import wave
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

import av
import httpx
import numpy as np

from app.core.config import get_settings

if TYPE_CHECKING:  # Imported lazily so cloud deployments need not install Faster-Whisper.
    from faster_whisper import WhisperModel

SAMPLE_RATE = 16_000
MAX_AUDIO_SECONDS = 120
MAX_AUDIO_SAMPLES = SAMPLE_RATE * MAX_AUDIO_SECONDS
MODEL_DIR = Path(__file__).resolve().parents[2] / ".models"
STT_GATE = threading.BoundedSemaphore(max(1, get_settings().max_concurrent_stt))


class InvalidAudio(Exception):
    pass


class AudioTooLong(Exception):
    pass


class SpeechUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Transcript:
    text: str
    language: str
    duration_seconds: float
    model: str


def decode_audio_bounded(data: bytes) -> np.ndarray:
    """Decode browser audio through PyAV's FFmpeg libraries to mono 16 kHz PCM."""
    chunks: list[np.ndarray] = []
    sample_count = 0
    try:
        with av.open(io.BytesIO(data), mode="r", metadata_errors="ignore") as container:
            if container.duration and container.duration / av.time_base > MAX_AUDIO_SECONDS:
                raise AudioTooLong("Recording exceeds 120 seconds")
            if not any(stream.type == "audio" for stream in container.streams):
                raise InvalidAudio("No audio stream found")
            resampler = av.AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE)
            for frame in container.decode(audio=0):
                for converted in resampler.resample(frame):
                    pcm = converted.to_ndarray().reshape(-1)
                    sample_count += pcm.size
                    if sample_count > MAX_AUDIO_SAMPLES:
                        raise AudioTooLong("Recording exceeds 120 seconds")
                    chunks.append(pcm.copy())
            for converted in resampler.resample(None):
                pcm = converted.to_ndarray().reshape(-1)
                sample_count += pcm.size
                if sample_count > MAX_AUDIO_SAMPLES:
                    raise AudioTooLong("Recording exceeds 120 seconds")
                chunks.append(pcm.copy())
    except (av.FFmpegError, ValueError, OSError) as exc:
        raise InvalidAudio("Audio could not be decoded") from exc
    if not chunks or sample_count < SAMPLE_RATE // 4:
        raise InvalidAudio("Recording contains too little audio")
    return np.concatenate(chunks).astype(np.float32) / 32768.0


@lru_cache(maxsize=2)
def load_model(model_name: str) -> "WhisperModel":
    from faster_whisper import WhisperModel

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    return WhisperModel(model_name, device="cpu", compute_type="int8", download_root=str(MODEL_DIR))


GROQ_TRANSCRIBE_URL = "https://api.groq.com/openai/v1/audio/transcriptions"


def pcm_to_wav(audio: np.ndarray) -> bytes:
    pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(pcm.tobytes())
    return buffer.getvalue()


def transcribe_with_groq(audio: np.ndarray) -> Transcript:
    """Cloud speech-to-text. Callers must have the session's cloud-processing consent."""
    settings = get_settings()
    if not settings.groq_api_key:
        raise SpeechUnavailable("Cloud speech recognition is not configured")
    try:
        response = httpx.post(
            GROQ_TRANSCRIBE_URL,
            headers={"Authorization": f"Bearer {settings.groq_api_key}"},
            data={"model": settings.groq_stt_model, "language": settings.stt_language or "en",
                  "response_format": "json", "temperature": "0"},
            files={"file": ("answer.wav", pcm_to_wav(audio), "audio/wav")},
            timeout=min(60, settings.stt_timeout_seconds),
        )
    except httpx.HTTPError as exc:
        raise SpeechUnavailable("Cloud speech recognition is unavailable") from exc
    if response.status_code == 429:
        raise SpeechUnavailable("Cloud speech recognition limit reached; type your answer or try later")
    if response.is_error:
        raise SpeechUnavailable("Cloud speech recognition is unavailable")
    try:
        text = str(response.json()["text"]).strip()
    except (ValueError, KeyError, TypeError) as exc:
        raise SpeechUnavailable("Cloud speech recognition returned an invalid answer") from exc
    return Transcript(text=text, language=settings.stt_language or "en",
                      duration_seconds=round(audio.size / SAMPLE_RATE, 2), model=f"groq:{settings.groq_stt_model}")


def transcribe_pcm(audio: np.ndarray) -> Transcript:
    settings = get_settings()
    if settings.stt_backend == "groq":
        return transcribe_with_groq(audio)
    if settings.stt_backend != "local":
        raise SpeechUnavailable("Speech recognition is not enabled on this server")
    try:
        model = load_model(settings.stt_model)
        segments, info = model.transcribe(
            audio,
            beam_size=1,
            language=settings.stt_language or None,
            condition_on_previous_text=False,
            vad_filter=False,
        )
        text = " ".join(segment.text.strip() for segment in segments).strip()
    except Exception as exc:
        raise SpeechUnavailable("Local speech recognition is unavailable") from exc
    return Transcript(
        text=text,
        language=info.language or settings.stt_language,
        duration_seconds=round(audio.size / SAMPLE_RATE, 2),
        model=settings.stt_model,
    )
