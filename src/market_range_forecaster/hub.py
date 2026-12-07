"""Download the model from Hugging Face as plain files into a directory, once.

The files (model.json, io_examples.json and the ONNX file model.json names) are fetched over HTTPS from
huggingface.co at a fixed revision and written as ordinary files, not as a Hugging Face cache. A directory that
already holds them at the same revision is used as it is.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.request
from pathlib import Path

log = logging.getLogger(__name__)

MODEL_REPO = "psyb0t/market-range-forecaster"
# The Hugging Face commit of the model this version of the code was released with.
MODEL_REVISION = "02d2999c048704c76b383f0d955ba71208c02808"
FILES = ("model.json", "io_examples.json")
REVISION_FILE = ".revision"
# The name of the environment variable that may hold a token, not a token.
TOKEN_ENV = "HF_TOKEN"  # noqa: S105  # nosec B105
URL = "https://huggingface.co/{repo}/resolve/{revision}/{name}"
ALLOWED_PREFIX = "https://huggingface.co/"
TIMEOUT_SECONDS = 120


class DownloadError(RuntimeError):
    """The model could not be downloaded or written."""


def _fetch(repo: str, revision: str, name: str, token: str | None) -> bytes:
    url = URL.format(repo=repo, revision=revision, name=name)
    if not url.startswith(ALLOWED_PREFIX):
        raise DownloadError(f"refusing to fetch {url!r}: only {ALLOWED_PREFIX} is allowed")
    request = urllib.request.Request(url)  # noqa: S310 - https only, checked above
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310  # nosec B310
            return response.read()
    except OSError as err:
        raise DownloadError(f"cannot download {url}: {err}") from err


def _write(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def is_complete(directory: Path, revision: str) -> bool:
    """The directory holds every model file, downloaded at this revision."""
    marker = directory / REVISION_FILE
    if not (marker.exists() and marker.read_text().strip() == revision):
        return False
    if not all((directory / name).exists() for name in FILES):
        return False
    onnx = json.loads((directory / "model.json").read_text()).get("onnx", "")
    return bool(onnx) and (directory / onnx).exists()


def download_model(directory: str | Path, repo: str = MODEL_REPO, revision: str = MODEL_REVISION) -> Path:
    """Make sure `directory` holds the model at `revision`, downloading it if needed. Returns the directory.

    A token in $HF_TOKEN is sent when set (only needed for a private repository)."""
    directory = Path(directory)
    if is_complete(directory, revision):
        return directory
    if (directory / "model.json").exists() and not (directory / REVISION_FILE).exists():
        raise DownloadError(
            f"{directory} holds a model you trained (model.json without {REVISION_FILE}); "
            "download the published model into another directory"
        )
    log.info("downloading the model %s@%s into %s", repo, revision, directory)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        # Fail before downloading anything when the directory cannot be written.
        probe = directory / ".write-test"
        probe.write_bytes(b"")
        probe.unlink()
        token = os.environ.get(TOKEN_ENV) or None
        meta = _fetch(repo, revision, "model.json", token)
        onnx = json.loads(meta)["onnx"]
        _write(directory / onnx, _fetch(repo, revision, onnx, token))
        _write(directory / "io_examples.json", _fetch(repo, revision, "io_examples.json", token))
        _write(directory / "model.json", meta)
        _write(directory / REVISION_FILE, (revision + "\n").encode())
    except OSError as err:
        raise DownloadError(
            f"cannot write {err.filename}: mount a writable directory for the model "
            '(in Docker, add --user "$(id -u):$(id -g)")'
        ) from err
    return directory
