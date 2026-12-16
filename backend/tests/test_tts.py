import io
import wave

import numpy as np
import pytest

from app.voice import tts


def test_synthesizes_wav_without_storing_audio(monkeypatch) -> None:
    class FakeSynthesizer:
        def create(self, question, voice, speed, lang):
            assert question == "Explain SQL indexes."
            assert voice == "af_sarah"
            return np.zeros(24_000, dtype=np.float32), 24_000

    monkeypatch.setattr(tts, "load_synthesizer", lambda: FakeSynthesizer())

    audio = tts.synthesize_question("Explain SQL indexes.")

    with wave.open(io.BytesIO(audio), "rb") as reader:
        assert reader.getframerate() == 24_000
        assert reader.getnframes() == 24_000


def test_rejects_oversized_question() -> None:
    with pytest.raises(tts.SpeechSynthesisUnavailable):
        tts.synthesize_question("x" * 1001)
