# Generated from the training code the published model was trained with. Do not edit by hand.
"""The model inputs, computed from closed bars only. build_from_frames(m15, h1, d1) returns one row
per M15 bar with the inputs in FEATURES order and _atr14, the M15 ATR(14) the model works in.
Recursive averages start at the first bar given, so give at least WARMUP_M15 M15 bars and
WARMUP_H1 and WARMUP_D1 bars of history before the first row you use.

The same code the published model was trained with.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

M15, H1, D1 = 900, 3600, 86400


WARMUP_M15, WARMUP_H1, WARMUP_D1 = 3000, 1000, 1000


COUNT_CAP = 500


SPIKE_ATR = 2.0


BREAK_SECONDS = 2 * 3600


FEATURES = [
    "atr14_50",
    "atr14_200",
    "range4",
    "range16",
    "range96",
    "bar_range",
    "bar_body",
    "max_tr16",
    "bb_width",
    "bars_since_spike",
    "adx14",
    "ema50_dist",
    "er16",
    "er96",
    "tod_sin",
    "tod_cos",
    "weekday",
    "bars_since_break",
    "tick_ratio",
    "h1_atr14_50",
    "d1_atr14_50",
    "d1_atr_m15",
    "day_range",
    "prev_day_range",
    "d1_range5",
    "d1_range22",
    "prof4",
    "prof16",
]


PROFILE_DAYS, PROFILE_MIN_DAYS = 28, 5


PROFILE_FLOOR = 0.05


def wilder(x: np.ndarray, n: int) -> np.ndarray:
    """Wilder's average: y[0] = x[0], y[i] = y[i-1] + (x[i] - y[i-1]) / n."""
    return pd.Series(x).ewm(alpha=1.0 / n, adjust=False).mean().to_numpy()


def ema(x: np.ndarray, n: int) -> np.ndarray:
    """Exponential average: y[0] = x[0], y[i] = y[i-1] + (x[i] - y[i-1]) * 2 / (n + 1)."""
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def true_range(h: np.ndarray, low: np.ndarray, c: np.ndarray) -> np.ndarray:
    """High minus low, widened to the previous close; the first bar uses its own high minus low."""
    pc = np.r_[c[0], c[:-1]]
    return np.maximum(h - low, np.maximum(np.abs(h - pc), np.abs(low - pc)))


def atr(h: np.ndarray, low: np.ndarray, c: np.ndarray, n: int) -> np.ndarray:
    return wilder(true_range(h, low, c), n)


def adx(h: np.ndarray, low: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    """Wilder's ADX. The first bar has no directional movement."""
    up = np.r_[0.0, np.diff(h)]
    down = np.r_[0.0, -np.diff(low)]
    plus_dm = np.where((up > down) & (up > 0), up, 0.0)
    minus_dm = np.where((down > up) & (down > 0), down, 0.0)
    tr = wilder(true_range(h, low, c), n)
    with np.errstate(divide="ignore", invalid="ignore"):
        plus_di = 100 * wilder(plus_dm, n) / tr
        minus_di = 100 * wilder(minus_dm, n) / tr
        dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di)
    return wilder(np.nan_to_num(dx), n)


def rolling_max(x: np.ndarray, n: int) -> np.ndarray:
    return pd.Series(x).rolling(n).max().to_numpy()


def rolling_min(x: np.ndarray, n: int) -> np.ndarray:
    return pd.Series(x).rolling(n).min().to_numpy()


def bars_since(event: np.ndarray, cap: int = COUNT_CAP) -> np.ndarray:
    """Bars since event was last true (0 on an event bar), capped: no event in the last cap bars is cap."""
    out = np.full(len(event), float(cap))
    last = None
    for i, e in enumerate(event):
        if e:
            last = i
        if last is not None:
            out[i] = min(cap, i - last)
    return out


def efficiency(c: np.ndarray, n: int) -> np.ndarray:
    """Net move over n bars divided by the sum of the n bar-to-bar moves (0 to 1)."""
    step = np.abs(np.r_[np.nan, np.diff(c)])
    path = pd.Series(step).rolling(n).sum().to_numpy()
    net = np.abs(c - np.r_[np.full(n, np.nan), c[:-n]])
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(path > 0, net / path, 0.0)


def slot_profile(t: np.ndarray, h: np.ndarray, low: np.ndarray, a14: np.ndarray, n: int) -> np.ndarray:
    """For each bar, the mean log range of the n bars that followed the bar at the same time of day on each of
    the last PROFILE_DAYS calendar days, each in that bar's own ATR(14). Only windows that had closed by the
    close of the current bar count; NaN with fewer than PROFILE_MIN_DAYS of them."""
    hi = pd.Series(h[::-1]).rolling(n).max().to_numpy()[::-1]
    lo = pd.Series(low[::-1]).rolling(n).min().to_numpy()[::-1]
    fwd = np.full(len(t), np.nan)
    fwd[:-1] = np.log(np.clip((hi[1:] - lo[1:]) / a14[:-1], PROFILE_FLOOR, None))
    ends = np.full(len(t), np.inf)
    ends[:-n] = t[n:] + M15
    by_time = pd.DataFrame({"v": fwd, "end": ends}, index=t)
    acc, cnt = np.zeros(len(t)), np.zeros(len(t))
    for k in range(1, PROFILE_DAYS + 1):
        past = by_time.reindex(t - k * D1)
        v, end = past["v"].to_numpy(), past["end"].to_numpy()
        ok = ~np.isnan(v) & (end <= t + M15)
        acc[ok] += v[ok]
        cnt[ok] += 1
    return np.where(cnt >= PROFILE_MIN_DAYS, acc / np.maximum(cnt, 1), np.nan)


def m15_block(b: pd.DataFrame) -> pd.DataFrame:
    t = b["time"].to_numpy()
    o, h, low, c = (b[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    v = b["tick_volume"].to_numpy(float)
    tr = true_range(h, low, c)
    a14, a50, a200 = wilder(tr, 14), wilder(tr, 50), wilder(tr, 200)
    f = pd.DataFrame({"server_time": t})
    with np.errstate(divide="ignore", invalid="ignore"):
        f["atr14_50"] = a14 / a50
        f["atr14_200"] = a14 / a200
        for n in (4, 16, 96):
            f[f"range{n}"] = (rolling_max(h, n) - rolling_min(low, n)) / a14
        f["bar_range"] = (h - low) / a14
        f["bar_body"] = np.abs(c - o) / a14
        f["max_tr16"] = rolling_max(tr, 16) / a14
        f["bb_width"] = 4 * pd.Series(c).rolling(20).std(ddof=0).to_numpy() / a14
        spike = tr > SPIKE_ATR * np.r_[np.inf, a14[:-1]]
        f["bars_since_spike"] = bars_since(spike)
        f["adx14"] = adx(h, low, c, 14)
        f["ema50_dist"] = np.abs(c - ema(c, 50)) / a14
        f["er16"] = efficiency(c, 16)
        f["er96"] = efficiency(c, 96)
        minute = (t % 86400) / 60.0
        f["tod_sin"] = np.sin(2 * np.pi * minute / 1440)
        f["tod_cos"] = np.cos(2 * np.pi * minute / 1440)
        f["weekday"] = pd.to_datetime(t, unit="s").day_of_week.to_numpy().astype(float)
        brk = np.r_[True, np.diff(t) > BREAK_SECONDS]
        f["bars_since_break"] = bars_since(brk)
        f["tick_ratio"] = v / pd.Series(v).rolling(50).mean().to_numpy()
        f["prof4"] = slot_profile(t, h, low, a14, 4)
        f["prof16"] = slot_profile(t, h, low, a14, 16)
        day = t - t % 86400
        day_hi = pd.Series(h).groupby(day).cummax().to_numpy()
        day_lo = pd.Series(low).groupby(day).cummin().to_numpy()
    f["_atr14"] = a14
    f["_day_span"] = day_hi - day_lo
    return f


def higher_block(b: pd.DataFrame, seconds: int, prefix: str) -> pd.DataFrame:
    h, low, c = (b[k].to_numpy(float) for k in ("high", "low", "close"))
    tr = true_range(h, low, c)
    a14, a50 = wilder(tr, 14), wilder(tr, 50)
    out = pd.DataFrame({"closes_at": b["time"].to_numpy() + seconds})
    out[f"{prefix}_atr14_50"] = a14 / a50
    if prefix == "d1":
        out["_d1_atr14"] = a14
        out["prev_day_range"] = (h - low) / a14
        out["_d1_range5"] = pd.Series(h - low).rolling(5).mean().to_numpy()
        out["_d1_range22"] = pd.Series(h - low).rolling(22).mean().to_numpy()
    return out


def build_from_frames(m15: pd.DataFrame, h1: pd.DataFrame, d1: pd.DataFrame) -> pd.DataFrame:
    """Inputs for every M15 bar. Each frame has time (bar open, epoch seconds on the broker's server clock),
    open, high, low, close and tick_volume, oldest first, closed bars only."""
    m = m15
    f = m15_block(m)
    f["_closes_at"] = f["server_time"] + M15
    for frame, seconds, prefix in ((h1, H1, "h1"), (d1, D1, "d1")):
        hb = higher_block(frame, seconds, prefix)
        f = pd.merge_asof(
            f.sort_values("_closes_at"),
            hb.sort_values("closes_at"),
            left_on="_closes_at",
            right_on="closes_at",
            direction="backward",
        ).drop(columns="closes_at")
    with np.errstate(divide="ignore", invalid="ignore"):
        f["d1_atr_m15"] = f["_d1_atr14"] / f["_atr14"]
        f["day_range"] = f["_day_span"] / f["_d1_atr14"]
        f["d1_range5"] = f["_d1_range5"] / f["_atr14"]
        f["d1_range22"] = f["_d1_range22"] / f["_atr14"]
    f = f.sort_values("server_time").reset_index(drop=True)
    return f[["server_time", *FEATURES, "_atr14"]].replace([np.inf, -np.inf], np.nan)
