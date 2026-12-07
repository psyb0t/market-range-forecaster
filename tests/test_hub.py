import json

import pytest

from market_range_forecaster import cli, hub


class FakeResponse:
    def __init__(self, body: bytes):
        self.body = body

    def read(self) -> bytes:
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


@pytest.fixture
def served(trained, monkeypatch):
    """Serve the trained test model's files as if from Hugging Face; record every URL asked for."""
    source = trained[0]
    seen: list[tuple[str, str | None]] = []

    def urlopen(request, timeout):
        seen.append((request.full_url, request.get_header("Authorization")))
        return FakeResponse((source / request.full_url.rsplit("/", 1)[1]).read_bytes())

    monkeypatch.setattr(hub.urllib.request, "urlopen", urlopen)
    monkeypatch.delenv(hub.TOKEN_ENV, raising=False)
    return seen


def test_downloads_plain_files_once(served, tmp_path):
    target = tmp_path / "model"
    assert hub.download_model(target, "o/r", "abc") == target
    onnx = json.loads((target / "model.json").read_text())["onnx"]
    assert sorted(p.name for p in target.iterdir()) == sorted([".revision", "io_examples.json", "model.json", onnx])
    assert not any(p.is_symlink() for p in target.iterdir())
    assert all(url.startswith("https://huggingface.co/o/r/resolve/abc/") and auth is None for url, auth in served)
    asked = len(served)
    hub.download_model(target, "o/r", "abc")
    assert len(served) == asked


def test_new_revision_downloads_again(served, tmp_path):
    hub.download_model(tmp_path, "o/r", "abc")
    asked = len(served)
    hub.download_model(tmp_path, "o/r", "def")
    assert len(served) == 2 * asked
    assert (tmp_path / hub.REVISION_FILE).read_text().strip() == "def"


def test_sends_the_token_when_set(served, tmp_path, monkeypatch):
    monkeypatch.setenv(hub.TOKEN_ENV, "secret")
    hub.download_model(tmp_path, "o/r", "abc")
    assert {auth for _, auth in served} == {"Bearer secret"}


def test_refuses_anything_but_hugging_face_https(monkeypatch, tmp_path):
    monkeypatch.setattr(hub, "URL", "file:///{repo}/{revision}/{name}")
    with pytest.raises(hub.DownloadError, match="only https://huggingface.co/"):
        hub.download_model(tmp_path, "o/r", "abc")


def test_network_errors_name_the_url(monkeypatch, tmp_path):
    def urlopen(request, timeout):
        raise OSError("connection refused")

    monkeypatch.setattr(hub.urllib.request, "urlopen", urlopen)
    with pytest.raises(hub.DownloadError, match="cannot download https://huggingface.co/o/r/resolve/abc/model.json"):
        hub.download_model(tmp_path, "o/r", "abc")


def test_unwritable_directory_is_explained(served, tmp_path, monkeypatch):
    def refuse(path, data):
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(hub, "_write", refuse)
    with pytest.raises(hub.DownloadError, match="mount a writable directory"):
        hub.download_model(tmp_path, "o/r", "abc")


def test_cli_downloads_into_an_empty_model_dir(served, bars_dir, tmp_path, capsys):
    target = tmp_path / "model"
    feed = bars_dir / "AAA__brokerA"
    args = ["predict", "--m15", str(feed / "m15.csv"), "--h1", str(feed / "h1.csv"), "--d1", str(feed / "d1.csv")]
    assert cli.main([*args, "--model-dir", str(target), "--json"]) == cli.EXIT_OK
    assert (target / hub.REVISION_FILE).read_text().strip() == hub.MODEL_REVISION
    assert json.loads(capsys.readouterr().out)["range4_mean"] > 0
    asked = len(served)
    assert cli.main(["check", "--model-dir", str(target)]) == cli.EXIT_OK
    assert len(served) == asked


def test_cli_leaves_a_trained_model_alone(served, trained, capsys):
    assert cli.main(["check", "--model-dir", str(trained[0])]) == cli.EXIT_OK
    assert served == []


def test_cli_reports_download_failure(monkeypatch, tmp_path, capsys):
    def urlopen(request, timeout):
        raise OSError("no network")

    monkeypatch.setattr(hub.urllib.request, "urlopen", urlopen)
    assert cli.main(["check", "--model-dir", str(tmp_path)]) == cli.EXIT_DOWNLOAD
    assert "cannot download" in capsys.readouterr().err


def test_unwritable_directory_fails_before_downloading(served, tmp_path):
    target = tmp_path / "model"
    target.mkdir()
    target.chmod(0o500)
    try:
        with pytest.raises(hub.DownloadError, match="mount a writable directory"):
            hub.download_model(target, "o/r", "abc")
    finally:
        target.chmod(0o700)
    assert served == []


def test_refuses_to_overwrite_a_trained_model(served, trained):
    with pytest.raises(hub.DownloadError, match="holds a model you trained"):
        hub.download_model(trained[0], "o/r", "abc")
    assert served == []
