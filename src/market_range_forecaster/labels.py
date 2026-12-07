# Generated from the training code the published model was trained with. Do not edit by hand.
"""The training answers: the range of the next 4, 16 and 96 M15 bars, in ATR(14). The only code
that looks at bars after a row's own bar.

The same code the published model was trained with.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

RANGE_HORIZONS = (4, 16, 96)


MAX_GAP_SECONDS = 4 * 3600


def _window_ok(t: np.ndarray, horizon: int, bad_bar: np.ndarray) -> np.ndarray:
    """True where bars t+1..t+horizon exist, hold no long gap and no excluded bar."""
    n = len(t)
    ok = np.zeros(n, bool)
    gap = np.r_[False, np.diff(t) > MAX_GAP_SECONDS]
    # A window [t+1, t+horizon] is clean when no gap or bad bar falls inside it: use prefix sums.
    flag = (gap | bad_bar).astype(int)
    csum = np.r_[0, np.cumsum(flag)]
    i = np.arange(n - horizon)
    ok[i] = (csum[i + horizon + 1] - csum[i + 1]) == 0
    return ok


def range_labels(bars: pd.DataFrame, atr14: np.ndarray, bad_bar: np.ndarray) -> pd.DataFrame:
    """High minus low of the next 4, 16 and 96 M15 bars after each bar, in that bar's ATR(14)."""
    t = bars["time"].to_numpy()
    h, low = (bars[k].to_numpy(float) for k in ("high", "low"))
    n = len(t)
    out = pd.DataFrame({"server_time": t})
    for horizon in RANGE_HORIZONS:
        fwd_hi = pd.Series(h[::-1]).rolling(horizon).max().to_numpy()[::-1]
        fwd_lo = pd.Series(low[::-1]).rolling(horizon).min().to_numpy()[::-1]
        span = np.full(n, np.nan)
        span[:-1] = fwd_hi[1:] - fwd_lo[1:]
        ok = _window_ok(t, horizon, bad_bar)
        out[f"range{horizon}_next"] = np.where(ok, span / atr14, np.nan)
    return out
