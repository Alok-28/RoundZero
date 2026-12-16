"""Download and load the configured CPU speech model before the first request."""

import time

from app.core.config import get_settings
from app.voice.stt import load_model


def main() -> None:
    model_name = get_settings().stt_model
    started = time.perf_counter()
    load_model(model_name)
    print(f"Local speech model ready: {model_name}")
    print(f"Load seconds: {time.perf_counter() - started:.2f}")


if __name__ == "__main__":
    main()
