"""Train a range forecaster on your own bars, the way the published model was trained.

The bars directory holds one directory per feed, named <market>__<broker> (for example EURUSD__brokerA), each
with m15.csv, h1.csv and d1.csv. HAR-D is fitted per market, across brokers.

Steps, as for the published model:
1. build the inputs (features.py) and the ranges of the next 4, 16 and 96 bars (labels.py);
2. keep the last 12 months aside;
3. train the six fits of model.RECIPE (their inputs, their loss, and for the hour and 4-hour likely range a
   pooled HAR line the trees correct) on every 4th bar before that, the phase moving by one bar each day,
   holding the last 10% of those rows by time (after a 3-day gap) aside and keeping the tree count with the
   lowest loss there;
4. shift each limit on those held-aside rows so it covers 90% of them;
5. score the last 12 months once against HAR-D fitted on every training bar (har.py);
6. write the ONNX file (checked against LightGBM), model.json and lightgbm/*.txt, laid out like the published
   model so `predict --model-dir` runs it.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd

log = logging.getLogger(__name__)

NAME = "market-range-forecaster"
HOLDOUT_DAYS = 365
PURGE_SECONDS = 3 * 86400
VALID_SHARE = 0.1
TRAIN_STRIDE = 4
RANGE_FLOOR = 0.05
EARLY_STOP = 100
PARITY_ROWS = 64
PARITY_SEED = 11
EXAMPLE_ROWS = 6
TOLERANCE = 1e-4
PARAMS = dict(
    n_estimators=3000,
    learning_rate=0.05,
    num_leaves=63,
    min_child_samples=1000,
    subsample=0.7,
    subsample_freq=1,
    colsample_bytree=0.8,
    reg_lambda=1.0,
    verbose=-1,
    random_state=7,
)


class TrainError(RuntimeError):
    """Training could not produce a usable model."""


def load(bars: Path, clock: str) -> pd.DataFrame:
    from .bars import check_bars, load_frames
    from .features import FEATURES, WARMUP_D1, WARMUP_M15, build_from_frames
    from .labels import range_labels

    feeds = sorted(p for p in bars.iterdir() if p.is_dir())
    if not feeds:
        raise TrainError(f"{bars}: no feed directories (<market>__<broker>/ with m15.csv, h1.csv, d1.csv)")
    parts = []
    for feed in feeds:
        m15, h1, d1 = load_frames(str(feed / "m15.csv"), str(feed / "h1.csv"), str(feed / "d1.csv"), clock)
        check_bars(m15, h1, d1)
        f = build_from_frames(m15, h1, d1)
        y = range_labels(m15, f["_atr14"].to_numpy(), np.zeros(len(m15), bool))
        if not (f["server_time"].to_numpy() == y["server_time"].to_numpy()).all():
            raise TrainError(f"{feed.name}: inputs and answers are not aligned")
        df = pd.concat([f, y.drop(columns="server_time")], axis=1).iloc[WARMUP_M15:]
        # Live forecasts demand WARMUP_D1 daily bars; the published feeds had years of daily bars before their
        # first training row, so this keeps the same settled daily inputs.
        df = df[df["server_time"] >= int(d1["time"].iat[WARMUP_D1 - 1]) + 86400]
        df = df[df[FEATURES].notna().all(axis=1)].assign(symbol=feed.name.split("__")[0])
        log.info("%s: %d rows", feed.name, len(df))
        parts.append(df)
    return pd.concat(parts, ignore_index=True)


def log_range(df: pd.DataFrame, column: str) -> np.ndarray:
    return np.log(np.clip(df[column].to_numpy(float), RANGE_FLOOR, None))


def stride(df: pd.DataFrame) -> pd.DataFrame:
    t = df["server_time"]
    return df[((t // 900) + (t // 86400)) % TRAIN_STRIDE == 0]


def fit(train: pd.DataFrame, horizon: int, kind: str):
    import lightgbm as lgb

    from .calib import fit_offset
    from .model import RangeModel

    label = f"range{horizon}_next"
    rows = train[train[label].notna()]
    t = rows["server_time"].to_numpy()
    cut = np.quantile(t, 1 - VALID_SHARE)
    core, valid = rows[t < cut - PURGE_SECONDS], rows[t >= cut]
    model = RangeModel(f"range{horizon}_{kind}", PARAMS)
    curves: dict = {}
    model.fit(
        core,
        log_range(core, label),
        [(valid, log_range(valid, label))],
        [lgb.early_stopping(EARLY_STOP, verbose=False), lgb.record_evaluation(curves)],
        ["valid"],
    )
    model.limit_offset = fit_offset(log_range(valid, label), model.predict(valid)) if kind == "q90" else 0.0
    loss = next(iter(curves["valid"].values()))
    log.info(
        "range%d_%s: %d training rows, %d held-aside rows, best tree %d, held-aside loss %.4f -> %.4f",
        horizon,
        kind,
        len(core),
        len(valid),
        model.best_iteration_,
        loss[0],
        min(loss),
    )
    return model


def score(models: dict, dev: pd.DataFrame, hold: pd.DataFrame) -> dict:
    from .har import HarRange
    from .labels import RANGE_HORIZONS

    out = {}
    for h in RANGE_HORIZONS:
        label = f"range{h}_next"
        ok = hold[label].notna().to_numpy()
        y = log_range(hold, label)[ok]
        likely = models[f"range{h}_mean"].predict(hold[ok])
        limit = models[f"range{h}_q90"].predict(hold[ok]) + models[f"range{h}_q90"].limit_offset
        rows = dev[dev[label].notna()]
        har = HarRange(label).fit(rows, log_range(rows, label)).predict(hold[ok])[0]
        out[f"range{h}"] = {
            "vs_har": float(1 - np.mean(np.abs(y - likely)) / np.mean(np.abs(y - har))),
            "held": float(np.mean(y <= limit)),
        }
        log.info(
            "last 12 months, range%d: error %.1f%% below HAR-D, limit held %.1f%%",
            h,
            100 * out[f"range{h}"]["vs_har"],
            100 * out[f"range{h}"]["held"],
        )
    return out


def write(models: dict, df: pd.DataFrame, holdout_from: int, out: Path, clock: str) -> float:
    import onnx
    import onnxruntime as ort

    from .export import RANGE_ORDER, merge_ranges
    from .features import FEATURES
    from .model import BASE_CLIP, BASE_INPUTS

    (out / "lightgbm").mkdir(parents=True, exist_ok=True)
    graph = merge_ranges(models)
    graph.graph.name = NAME.replace("-", "_")
    for key, value in (
        ("features", ",".join(FEATURES)),
        ("outputs", ",".join(RANGE_ORDER)),
        ("units", "ATR14 on M15"),
        ("clock", "server time on New York time + 7 hours"),
    ):
        entry = graph.metadata_props.add()
        entry.key, entry.value = key, value
    onnx.save(graph, out / f"{NAME}.onnx")
    hold = df[df["server_time"] >= holdout_from]
    sample = hold.sample(min(PARITY_ROWS, len(hold)), random_state=PARITY_SEED)
    x = sample[FEATURES].to_numpy(np.float32)
    want = np.exp(np.c_[[models[t].predict(x) + models[t].limit_offset for t in RANGE_ORDER]].T)
    got = ort.InferenceSession(str(out / f"{NAME}.onnx")).run(["range_atr"], {"features": x})[0]
    diff = float(np.max(np.abs(got - want) / np.maximum(1.0, np.abs(want))))
    log.info("ONNX against LightGBM on %d rows: largest relative difference %.1e", len(x), diff)
    if diff > TOLERANCE:
        raise TrainError(f"the ONNX file does not match LightGBM (difference {diff:.1e})")
    native = {}
    for task, model in models.items():
        text = model.booster_.model_to_string(num_iteration=model.best_iteration_)
        text = text.replace(
            "feature_names=" + " ".join(f"Column_{i}" for i in range(len(model.columns))),
            "feature_names=" + " ".join(model.columns),
        )
        (out / "lightgbm" / f"{task}.txt").write_text(text)
        base = None
        if model.base is not None:
            b = model.base
            base = {
                "inputs": BASE_INPUTS,
                "clip": BASE_CLIP,
                "profile": FEATURES[b.profile],
                "profile_fill": b.fill,
                "coef": [float(c) for c in b.coef],
                "intercept": b.intercept,
            }
        native[task] = {
            "file": f"lightgbm/{task}.txt",
            "inputs": model.columns,
            "raw_output": "log range in ATR" if base is None else "log range in ATR minus har_base",
            "har_base": base,
            "limit_offset_log": model.limit_offset or None,
        }
    meta = {
        "name": NAME,
        "onnx": f"{NAME}.onnx",
        "opset": {o.domain or "ai.onnx": o.version for o in graph.opset_import},
        "features": FEATURES,
        "input": f"features float32 [n, {len(FEATURES)}]",
        "output": {"name": "range_atr", "shape": "[n, 6]", "columns": RANGE_ORDER, "units": "ATR14 on M15"},
        "lightgbm": native,
        "times": "Unix seconds on the server clock, New York time + 7 hours",
        "last_12_months_from": holdout_from,
        "training_ends": holdout_from - PURGE_SECONDS,
        "clock": f"bars given on '{clock}', moved to New York + 7",
    }
    (out / "model.json").write_text(json.dumps(meta, indent=2) + "\n")
    # Stored examples, so `check` can verify this model like the published one.
    rows = sample.head(EXAMPLE_ROWS)
    outputs = got[:EXAMPLE_ROWS]
    examples = [
        {
            "symbol": str(r["symbol"]),
            "server_time": int(r["server_time"]),
            "features": {f: float(r[f]) for f in FEATURES},
            "outputs": {"range_atr": [float(v) for v in o]},
        }
        for (_, r), o in zip(rows.iterrows(), outputs, strict=True)
    ]
    (out / "io_examples.json").write_text(json.dumps(examples, indent=1) + "\n")
    return diff


def train(bars: Path, out: Path, clock: str = "ny7") -> dict:
    """Train, score and write a model directory. Returns the last-12-months scores."""
    from .labels import RANGE_HORIZONS

    # Fail before the long run when the output directory cannot be written.
    out.mkdir(parents=True, exist_ok=True)
    probe = out / ".write-test"
    probe.write_bytes(b"")
    probe.unlink()
    df = load(bars, clock)
    holdout_from = int(df["server_time"].max()) - HOLDOUT_DAYS * 86400
    dev = df[df["server_time"] < holdout_from - PURGE_SECONDS]
    if dev.empty:
        raise TrainError("no rows before the last 12 months: give more history")
    models = {f"range{h}_{k}": fit(stride(dev), h, k) for h in RANGE_HORIZONS for k in ("mean", "q90")}
    scores = score(models, dev, df[df["server_time"] >= holdout_from])
    scores["onnx_vs_lightgbm"] = write(models, df, holdout_from, out, clock)
    log.info("wrote %s", out)
    return scores
