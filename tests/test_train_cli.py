import json

import pytest

from market_range_forecaster import cli
from market_range_forecaster.forecast import Model


def test_training_scores_and_writes_a_model(trained):
    out, scores = trained
    assert scores["onnx_vs_lightgbm"] < 1e-4
    assert {"range4", "range16", "range96"} <= set(scores)
    meta = json.loads((out / "model.json").read_text())
    assert meta["lightgbm"]["range4_mean"]["har_base"] is not None
    assert len(meta["lightgbm"]["range96_q90"]["inputs"]) == 24
    assert (out / meta["onnx"]).exists()


def feed_args(bars_dir, name="AAA__brokerA"):
    feed = bars_dir / name
    return ["--m15", str(feed / "m15.csv"), "--h1", str(feed / "h1.csv"), "--d1", str(feed / "d1.csv")]


def test_cli_predict_text(trained, bars_dir, capsys):
    assert cli.main(["predict", *feed_args(bars_dir), "--last", "2", "--model-dir", str(trained[0])]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2 and "(New York + 7) range4_mean=" in lines[0] and "range96_q90=" in lines[0]


def test_cli_predict_json(trained, bars_dir, capsys, monkeypatch):
    monkeypatch.setenv(cli.MODEL_DIR_ENV, str(trained[0]))
    assert cli.main(["predict", *feed_args(bars_dir), "--json"]) == 0
    row = json.loads(capsys.readouterr().out)
    assert row["range16_q90"] >= row["range16_mean"] > 0
    # ATR values are rounded to 4 decimals in JSON, so the recomputed price matches to about 1e-4.
    assert row["range16_q90_price"] == pytest.approx(row["range16_q90"] * row["atr"], rel=1e-4)
    assert isinstance(row["untested"], list)


def test_cli_predict_bad_bars_exit_code(trained, bars_dir, tmp_path, capsys):
    (tmp_path / "m15.csv").write_text("time,open\n1,1\n")
    args = ["predict", "--m15", str(tmp_path / "m15.csv"), *feed_args(bars_dir)[2:], "--model-dir", str(trained[0])]
    assert cli.main(args) == cli.EXIT_BAD_INPUT
    assert "missing columns" in capsys.readouterr().err


def test_cli_check(trained, capsys):
    assert cli.main(["check", "--model-dir", str(trained[0])]) == 0
    out = capsys.readouterr().out
    assert "largest relative difference from io_examples.json" in out
    assert "inputs rebuilt from the past only, largest difference: 0.0e+00" in out


def test_cli_train_reports_missing_feeds(tmp_path, capsys):
    assert cli.main(["train", "--bars", str(tmp_path), "--out", str(tmp_path / "m")]) == cli.EXIT_BAD_INPUT
    assert "no feed directories" in capsys.readouterr().err


def test_model_refuses_other_inputs(trained, tmp_path):
    meta = json.loads((trained[0] / "model.json").read_text())
    meta["features"] = meta["features"][:-1]
    (tmp_path / "model.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="other inputs"):
        Model(tmp_path)


def test_version_flag(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--version"])
    assert capsys.readouterr().out.startswith("market-range-forecaster ")


def test_cli_train_explains_unwritable_output(monkeypatch, tmp_path, capsys):
    import market_range_forecaster.train as train_module

    def refuse(*args, **kwargs):
        raise PermissionError(13, "Permission denied", "model/lightgbm")

    monkeypatch.setattr(train_module, "train", refuse)
    assert cli.main(["train", "--bars", str(tmp_path), "--out", "model"]) == cli.EXIT_BAD_INPUT
    assert "cannot write model/lightgbm" in capsys.readouterr().err
