"""Run a built image: `check`, then `predict` on a synthetic market, with a mounted model directory.

    python tests/image_smoke.py <image> [model directory]

Without a model directory the published model is downloaded into the mount on the first run; with one, its files
are copied into the mount and used as they are. The second run must not download again. Used by `make test-image`.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import synthetic_m15, write_feed  # noqa: E402

DOWNLOADING = "downloading the model"


def run(image: str, model: Path, *args: str, data: Path | None = None) -> str:
    cmd = ["docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "-v", f"{model}:/model"]
    if data:
        cmd += ["-v", f"{data}:/data:ro"]
    done = subprocess.run([*cmd, image, *args], capture_output=True, text=True, check=False)
    sys.stdout.write(done.stdout)
    sys.stderr.write(done.stderr)
    if done.returncode:
        raise SystemExit(f"{' '.join(args[:1])} exited {done.returncode}")
    return done.stderr


def main() -> int:
    image = sys.argv[1]
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
        model = Path(tmp) / "model"
        model.mkdir()
        if len(sys.argv) > 2:
            source = Path(sys.argv[2])
            onnx = json.loads((source / "model.json").read_text())["onnx"]
            for name in ("model.json", "io_examples.json", onnx):
                shutil.copy(source / name, model / name)
        run(image, model, "check")
        feed = write_feed(Path(tmp) / "feed", synthetic_m15(5, years=5))
        second = run(image, model, "predict", "--m15", "m15.csv", "--h1", "h1.csv", "--d1", "d1.csv", data=feed)
        if DOWNLOADING in second:
            raise SystemExit("the second run downloaded the model again")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
