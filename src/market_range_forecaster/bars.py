"""Loading and checking the three bar files the model reads."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .clock import ny7_shift
from .features import WARMUP_D1, WARMUP_H1, WARMUP_M15

COLUMNS = ["time", "open", "high", "low", "close", "tick_volume"]
M15_SECONDS, H1_SECONDS, D1_SECONDS = 900, 3600, 86400
# Bars allowed after the last closed H1 / D1 bar: the current hour, the current day.
H1_ALLOWED_AFTER, D1_ALLOWED_AFTER = 4, 96
TICK_VOLUME_CHECK_BARS = 50
FRIDAY = 4


class BarsError(ValueError):
    """The bars cannot be used as given."""


def load_bars(path: str, clock: str = "ny7", drop_last: bool = False) -> pd.DataFrame:
    """Bars from a CSV, sorted, without repeated times, moved to New York + 7."""
    bars = pd.read_csv(path)
    missing = set(COLUMNS) - set(bars.columns)
    if missing:
        raise BarsError(f"{path}: missing columns {sorted(missing)}")
    try:
        bars["time"] = bars["time"].astype("int64")
    except (TypeError, ValueError) as err:
        raise BarsError(f"{path}: time must be Unix seconds (a whole number), not {bars['time'].iat[0]!r}") from err
    try:
        bars["time"] = bars["time"] + ny7_shift(bars["time"].to_numpy(), clock)
    except ValueError as err:
        raise BarsError(str(err)) from err
    bars = bars.drop_duplicates("time", keep="last").sort_values("time").reset_index(drop=True)
    return bars.iloc[:-1] if drop_last else bars


def check_bars(m15: pd.DataFrame, h1: pd.DataFrame, d1: pd.DataFrame) -> None:
    """Raise BarsError unless the three timeframes are long enough, the right size, and end together."""
    for bars, need, name, step in (
        (m15, WARMUP_M15 + 1, "M15", M15_SECONDS),
        (h1, WARMUP_H1, "H1", H1_SECONDS),
        (d1, WARMUP_D1, "D1", D1_SECONDS),
    ):
        if len(bars) < need:
            raise BarsError(f"{name}: {len(bars)} bars given, at least {need} needed")
        usual = int(np.median(np.diff(bars["time"].to_numpy())))
        if usual != step:
            raise BarsError(
                f"{name}: bars are usually {usual} seconds apart, expected {step}: wrong file, timeframe or time unit?"
            )
    if (m15["tick_volume"].tail(TICK_VOLUME_CHECK_BARS) <= 0).all():
        raise BarsError(
            f"M15: tick_volume is zero on the last {TICK_VOLUME_CHECK_BARS} bars; the model needs the tick count"
        )
    t = m15["time"].to_numpy()
    for bars, name, step, allowed in (
        (h1, "H1", H1_SECONDS, H1_ALLOWED_AFTER),
        (d1, "D1", D1_SECONDS, D1_ALLOWED_AFTER),
    ):
        after = int((t >= int(bars["time"].iat[-1]) + step).sum())
        if after > allowed:
            raise BarsError(
                f"{name} ends at {pd.to_datetime(bars['time'].iat[-1], unit='s')} but {after} M15 bars "
                "come after its last bar closed: refresh it, it must cover the same period"
            )


def untested_windows(t: int) -> list[str]:
    """Windows of a forecast made at bar open time t that run into the weekend; such windows were never trained
    on or scored."""
    when = pd.to_datetime(t, unit="s")
    if when.day_of_week != FRIDAY:
        return []
    minute = when.hour * 60 + when.minute
    return [name for name, bars in (("day", 96), ("4h", 16), ("1h", 4)) if minute + 15 * bars > 24 * 60]
