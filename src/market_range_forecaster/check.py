"""Two checks that need no market data: the model reproduces its stored examples, and the inputs look only at
the past."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .features import FEATURES, build_from_frames
from .forecast import Model

TOLERANCE = 1e-4
LOOKAHEAD_TOLERANCE = 1e-9
SYNTHETIC_DAYS = 5 * 60
SYNTHETIC_SEED = 0
# Bars, counted back from the end of the synthetic market, whose inputs are rebuilt from their past alone.
REBUILD_BACK = (1500, 700, 97, 1)


def examples_difference(model: Model) -> tuple[float, list[dict]]:
    """Largest relative difference between the model's outputs and the stored ones in io_examples.json."""
    path = model.dir / "io_examples.json"
    if not path.exists():
        raise FileNotFoundError(f"{path}: no stored examples to check the model against")
    examples = json.loads(path.read_text())
    x = np.array([[e["features"][f] for f in model.meta["features"]] for e in examples])
    got = model.run(x)
    want = np.array([e["outputs"]["range_atr"] for e in examples])
    rows = [
        {"symbol": e["symbol"], "time": e["server_time"], "range_atr": [round(float(v), 3) for v in g]}
        for e, g in zip(examples, got, strict=True)
    ]
    return float(np.max(np.abs(got - want) / np.maximum(1.0, np.abs(want)))), rows


def _synthetic_m15() -> pd.DataFrame:
    rng = np.random.default_rng(SYNTHETIC_SEED)
    start = 1_600_000_000 - 1_600_000_000 % 86400
    t = start + np.arange(96 * SYNTHETIC_DAYS) * 900
    t = t[pd.to_datetime(t, unit="s").day_of_week < 5]
    c = 1.1 + np.cumsum(rng.normal(0, 0.0004, len(t)))
    o = np.r_[c[0], c[:-1]]
    spread = np.abs(rng.normal(0, 0.0003, len(t)))
    return pd.DataFrame(
        {
            "time": t,
            "open": o,
            "high": np.maximum(o, c) + spread,
            "low": np.minimum(o, c) - spread,
            "close": c,
            "tick_volume": rng.integers(50, 500, len(t)),
        }
    )


def _resample(bars: pd.DataFrame, seconds: int) -> pd.DataFrame:
    g = bars.groupby(bars["time"] // seconds * seconds)
    return pd.DataFrame(
        {
            "time": g["time"].first() // seconds * seconds,
            "open": g["open"].first(),
            "high": g["high"].max(),
            "low": g["low"].min(),
            "close": g["close"].last(),
            "tick_volume": g["tick_volume"].sum(),
        }
    ).reset_index(drop=True)


def _frames(m15: pd.DataFrame, end: int) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    close = end + 900
    return (
        m15[m15["time"] <= end],
        _resample(m15[m15["time"] < close // 3600 * 3600], 3600),
        _resample(m15[m15["time"] < close // 86400 * 86400], 86400),
    )


def lookahead_difference() -> float:
    """Largest relative change of a bar's inputs when every later bar is removed, on a synthetic market.
    Infinite when an input is missing in one build and present in the other."""
    m15 = _synthetic_m15()
    full = build_from_frames(*_frames(m15, int(m15["time"].iat[-1]))).set_index("server_time")
    worst = 0.0
    for back in REBUILD_BACK:
        end = int(m15["time"].iat[len(m15) - back])
        part = build_from_frames(*_frames(m15, end)).set_index("server_time").loc[end, FEATURES].to_numpy(float)
        want = full.loc[end, FEATURES].to_numpy(float)
        if (np.isnan(part) != np.isnan(want)).any():
            return float("inf")
        ok = ~np.isnan(want)
        worst = max(worst, float(np.max(np.abs(part[ok] - want[ok]) / np.maximum(1.0, np.abs(want[ok])))))
    return worst
