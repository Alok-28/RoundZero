import io
import wave

import numpy as np
import pytest

from app.voice.stt import AudioTooLong, InvalidAudio, decode_audio_bounded


def wav_bytes(seconds: float) -> bytes:
    output = io.BytesIO()
    samples = np.zeros(int(seconds * 16_000), dtype=np.int16)
    with wave.open(output, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(16_000)
        writer.writeframes(samples.tobytes())
    return output.getvalue()


def test_decodes_wav_to_bounded_mono_pcm() -> None:
    audio = decode_audio_bounded(wav_bytes(1))

    assert audio.dtype == np.float32
    assert 15_900 <= audio.size <= 16_100


def test_rejects_audio_over_two_minutes() -> None:
    with pytest.raises(AudioTooLong):
        decode_audio_bounded(wav_bytes(121))


def test_rejects_invalid_audio() -> None:
    with pytest.raises(InvalidAudio):
        decode_audio_bounded(b"not an audio file")
