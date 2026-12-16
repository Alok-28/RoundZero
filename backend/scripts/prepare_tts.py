"""Download the public Kokoro ONNX weights into the ignored local model cache."""

from pathlib import Path
from urllib.request import urlopen

BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1"
DEST = Path(__file__).resolve().parents[1] / ".models" / "kokoro"
FILES = {
    "kokoro-v1.0.onnx": 325_505_369,
    "voices-v1.0.bin": 28_214_398,
}


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    for name, expected_size in FILES.items():
        target = DEST / name
        if target.is_file() and target.stat().st_size == expected_size:
            print(f"Ready: {name}")
            continue
        partial = target.with_suffix(target.suffix + ".part")
        try:
            with urlopen(f"{BASE}/{name}", timeout=60) as source, partial.open("wb") as output:
                while chunk := source.read(1024 * 1024):
                    output.write(chunk)
            if partial.stat().st_size != expected_size:
                raise RuntimeError(f"Unexpected size for {name}")
            partial.replace(target)
        finally:
            partial.unlink(missing_ok=True)
        print(f"Ready: {name}")


if __name__ == "__main__":
    main()
