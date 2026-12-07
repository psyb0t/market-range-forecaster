"""A synthetic market long enough to train and run the model: 15-minute, hourly and daily bars."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

START = 1_420_070_400  # a Thursday at 00:00 UTC
YEARS = 7


def synthetic_m15(seed: int, years: int = YEARS) -> pd.DataFrame:
    """Weekday 15-minute bars whose volatility drifts slowly and follows a daily cycle."""
    rng = np.random.default_rng(seed)
    t = START + np.arange(int(96 * 365.25 * years)) * 900
    t = t[pd.to_datetime(t, unit="s").day_of_week < 5]
    hour = (t % 86400) / 3600
    slow = np.exp(np.cumsum(rng.normal(0, 0.01, len(t))) * 0.05)
    vol = 0.0003 * slow * (1 + 0.8 * np.exp(-((hour - 15.5) ** 2) / 4))
    c = 1.2 * np.exp(np.cumsum(rng.normal(0, 1, len(t)) * vol))
    o = np.r_[c[0], c[:-1]]
    wick = np.abs(rng.normal(0, 1, len(t))) * vol * c
    return pd.DataFrame(
        {
            "time": t,
            "open": o,
            "high": np.maximum(o, c) + wick,
            "low": np.minimum(o, c) - wick,
            "close": c,
            "tick_volume": rng.integers(50, 500, len(t)),
        }
    )


def resample(m15: pd.DataFrame, seconds: int) -> pd.DataFrame:
    g = m15.groupby(m15["time"] // seconds * seconds)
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


def write_feed(directory: Path, m15: pd.DataFrame) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    m15.to_csv(directory / "m15.csv", index=False)
    resample(m15, 3600).to_csv(directory / "h1.csv", index=False)
    resample(m15, 86400).to_csv(directory / "d1.csv", index=False)
    return directory


@pytest.fixture(scope="session")
def bars_dir(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("bars")
    write_feed(root / "AAA__brokerA", synthetic_m15(1))
    write_feed(root / "BBB__brokerB", synthetic_m15(2))
    return root


@pytest.fixture(scope="session")
def trained(bars_dir, tmp_path_factory) -> tuple[Path, dict]:
    """A model trained on the synthetic feeds, with an io_examples.json made from its own outputs."""
    import json

    from market_range_forecaster.features import FEATURES, build_from_frames
    from market_range_forecaster.forecast import Model
    from market_range_forecaster.train import train

    out = tmp_path_factory.mktemp("model")
    scores = train(bars_dir, out)
    feed = bars_dir / "AAA__brokerA"
    m15, h1, d1 = (pd.read_csv(feed / f"{tf}.csv") for tf in ("m15", "h1", "d1"))
    rows = build_from_frames(m15, h1, d1).dropna(subset=FEATURES).tail(3)
    outputs = Model(out).run(rows[FEATURES].to_numpy())
    examples = [
        {
            "symbol": "AAA",
            "server_time": int(r["server_time"]),
            "features": {f: float(r[f]) for f in FEATURES},
            "outputs": {"range_atr": o.tolist()},
        }
        for (_, r), o in zip(rows.iterrows(), outputs, strict=True)
    ]
    (out / "io_examples.json").write_text(json.dumps(examples))
    return out, scores
