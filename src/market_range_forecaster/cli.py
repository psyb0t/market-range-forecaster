"""market-range-forecaster: predict, check and train from the command line."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

from . import __version__

MODEL_DIR_ENV = "MARKET_RANGE_FORECASTER_MODEL_DIR"
DEFAULT_MODEL_DIR = "/model"
CLOCK_HELP = (
    "the bars' server clock: ny7 (default), eu_dst, uk, us_eastern, sydney, utc, utc+2, utc+3, ...; "
    "2 hours or more from ny7, the daily bars are rebuilt from the H1 file"
)
EXIT_OK, EXIT_FAILED, EXIT_BAD_INPUT, EXIT_DOWNLOAD = 0, 1, 2, 3
# JSON output: ranges in ATR to 4 decimals, the ATR and prices to 8 significant digits.
ATR_DECIMALS, PRICE_DIGITS = 4, 8


def _model_dir(value: str | None) -> str:
    return value or os.environ.get(MODEL_DIR_ENV, DEFAULT_MODEL_DIR)


def _ready_model_dir(value: str | None) -> Path:
    """The model directory, downloading the published model into it first unless it holds a model you trained
    yourself (model.json without the download marker)."""
    from .hub import REVISION_FILE, download_model

    directory = Path(_model_dir(value))
    if (directory / "model.json").exists() and not (directory / REVISION_FILE).exists():
        return directory
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    return download_model(directory)


def _positive(value: str) -> int:
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError(f"must be 1 or more, not {n}")
    return n


def cmd_predict(args: argparse.Namespace) -> int:
    import pandas as pd

    from .bars import BarsError, check_bars, load_frames
    from .forecast import MissingInputsError, Model, ModelError, forecast
    from .hub import DownloadError

    try:
        m15, h1, d1 = load_frames(args.m15, args.h1, args.d1, args.clock, args.drop_last)
        check_bars(m15, h1, d1)
        model = Model(_ready_model_dir(args.model_dir))
        result = forecast(model, m15, h1, d1, args.last)
    except (BarsError, MissingInputsError, ModelError) as err:
        print(err, file=sys.stderr)
        return EXIT_BAD_INPUT
    except DownloadError as err:
        print(err, file=sys.stderr)
        return EXIT_DOWNLOAD
    if args.json:
        for row in result.to_dict(orient="records"):
            for key, value in row.items():
                if isinstance(value, float):
                    price = key.endswith("_price") or key == "atr"
                    row[key] = float(f"{value:.{PRICE_DIGITS}g}") if price else round(value, ATR_DECIMALS)
            row["untested"] = [w for w in row["untested"].split(",") if w]
            print(json.dumps(row))
        return EXIT_OK
    columns = [c for c in result.columns if c.startswith("range") and not c.endswith("_price")]
    for _, row in result.iterrows():
        text = ", ".join(f"{c}={row[c]:.2f} ATR ({row[c + '_price']:.5g} in price)" for c in columns)
        note = f" [crosses the weekend, not tested: {row['untested'].replace(',', ', ')}]" if row["untested"] else ""
        print(f"{pd.to_datetime(row['time'], unit='s')} (New York + 7) {text}{note}")
    return EXIT_OK


def cmd_check(args: argparse.Namespace) -> int:
    from .check import LOOKAHEAD_TOLERANCE, TOLERANCE, examples_difference, lookahead_difference
    from .forecast import Model, ModelError
    from .hub import DownloadError

    try:
        model = Model(_ready_model_dir(args.model_dir))
    except DownloadError as err:
        print(err, file=sys.stderr)
        return EXIT_DOWNLOAD
    except ModelError as err:
        print(err, file=sys.stderr)
        return EXIT_BAD_INPUT
    try:
        diff, rows = examples_difference(model)
    except FileNotFoundError as err:
        print(err, file=sys.stderr)
        return EXIT_BAD_INPUT
    for row in rows:
        print(
            row["symbol"],
            row["time"],
            "range in ATR (1h likely, 1h limit, 4h likely, 4h limit, day likely, day limit):",
            row["range_atr"],
        )
    print(f"largest relative difference from io_examples.json: {diff:.1e}")
    ahead = lookahead_difference()
    print(f"inputs rebuilt from the past only, largest difference: {ahead:.1e}")
    return EXIT_OK if diff <= TOLERANCE and ahead <= LOOKAHEAD_TOLERANCE else EXIT_FAILED


def cmd_train(args: argparse.Namespace) -> int:
    from .bars import BarsError
    from .train import TrainError, train

    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    try:
        train(Path(args.bars), Path(args.out), args.clock)
    except (BarsError, TrainError) as err:
        print(err, file=sys.stderr)
        return EXIT_BAD_INPUT
    except OSError as err:
        print(
            f'cannot write {err.filename}: in Docker, run with --user "$(id -u):$(id -g)" and a writable mount',
            file=sys.stderr,
        )
        return EXIT_BAD_INPUT
    return EXIT_OK


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="market-range-forecaster", description=__doc__.splitlines()[0])
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)
    model_help = (
        f"model directory (default: ${MODEL_DIR_ENV} or {DEFAULT_MODEL_DIR}); the published model is downloaded "
        "into it on first use, a model you trained there is used as it is"
    )

    pr = sub.add_parser("predict", help="forecast from three CSV files of closed bars")
    pr.add_argument("--m15", required=True, help="15-minute bars: time,open,high,low,close,tick_volume")
    pr.add_argument("--h1", required=True, help="1-hour bars, same columns")
    pr.add_argument("--d1", required=True, help="daily bars, same columns")
    pr.add_argument("--last", type=_positive, default=1, help="forecast the last N closed bars (default 1)")
    pr.add_argument("--clock", default="ny7", help=CLOCK_HELP)
    pr.add_argument("--drop-last", action="store_true", help="the 15-minute file ends with the bar still forming")
    pr.add_argument("--json", action="store_true", help="one JSON object per line instead of text")
    pr.add_argument("--model-dir", help=model_help)
    pr.set_defaults(run=cmd_predict)

    ch = sub.add_parser("check", help="check the model against its stored examples and the inputs for look-ahead")
    ch.add_argument("--model-dir", help=model_help)
    ch.set_defaults(run=cmd_check)

    tr = sub.add_parser("train", help="train your own model on your own bars")
    tr.add_argument("--bars", required=True, help="one directory per feed, <market>__<broker>/{m15,h1,d1}.csv")
    tr.add_argument("--out", required=True, help="directory to write the model to")
    tr.add_argument("--clock", default="ny7", help=CLOCK_HELP + "; one rule for every feed")
    tr.set_defaults(run=cmd_train)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    return args.run(args)
