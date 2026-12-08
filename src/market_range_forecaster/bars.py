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
# A server whose day starts this far from New York + 7's midnight cuts its daily bars at another hour than the
# model learned (a UTC server also makes a short Sunday bar every week), so its days are rebuilt from H1 bars.
REBUILD_HOURS = 2


class BarsError(ValueError):
    """The bars cannot be used as given."""


def load_bars(path: str, clock: str = "ny7", drop_last: bool = False) -> pd.DataFrame:
    """Bars from a CSV, sorted, without repeated times, moved to New York + 7."""
    try:
        bars = pd.read_csv(path)
    except FileNotFoundError as err:
        raise BarsError(f"{path}: no such file") from err
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as err:
        raise BarsError(f"{path}: not a readable CSV file ({err})") from err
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


def needs_daily_rebuild(t: int, clock: str) -> bool:
    """Whether a server on `clock` starts its day REBUILD_HOURS or more from New York + 7's midnight at time t."""
    return abs(int(ny7_shift(np.array([t]), clock)[0])) >= REBUILD_HOURS * H1_SECONDS


def daily_from_hourly(h1: pd.DataFrame) -> pd.DataFrame:
    """Daily bars cut at New York + 7's midnight from H1 bars already on that clock. The day the H1 bars do not
    cover to its end (the one still forming) is left out."""
    if h1.empty:
        return h1.iloc[0:0]
    day = h1["time"] // D1_SECONDS * D1_SECONDS
    d1 = (
        h1.assign(day=day)
        .groupby("day", sort=True)
        .agg(
            open=("open", "first"),
            high=("high", "max"),
            low=("low", "min"),
            close=("close", "last"),
            tick_volume=("tick_volume", "sum"),
        )
        .reset_index()
        .rename(columns={"day": "time"})
    )
    covered = int(h1["time"].iat[-1]) + H1_SECONDS
    return d1[d1["time"] + D1_SECONDS <= covered].reset_index(drop=True)[COLUMNS]


def load_frames(
    m15_path: str, h1_path: str, d1_path: str, clock: str = "ny7", drop_last: bool = False
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """The three frames on New York + 7. When the server's day starts REBUILD_HOURS or more from New York + 7's
    midnight, the daily bars are rebuilt from the H1 bars and the D1 file is not read."""
    m15 = load_bars(m15_path, clock, drop_last)
    h1 = load_bars(h1_path, clock)
    if m15.empty or not needs_daily_rebuild(int(m15["time"].iat[-1]), clock):
        return m15, h1, load_bars(d1_path, clock)
    d1 = daily_from_hourly(h1)
    if len(d1) < WARMUP_D1:
        raise BarsError(
            f"H1: {len(h1)} bars give {len(d1)} days; on clock {clock!r} the daily bars are rebuilt from H1 bars, "
            f"so give at least {WARMUP_D1} days of them (about {WARMUP_D1 * 24} bars for a market open 24 hours)"
        )
    return m15, h1, d1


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


WINDOWS = (("day", 96), ("4h", 16), ("1h", 4))
# Fridays looked at to learn when a market trades on a Friday; the fullest one is used, so a short holiday
# Friday or the Friday still in progress does not count.
FRIDAYS_LOOKED_AT = 4


def friday_session(times: np.ndarray) -> list[int] | None:
    """Minutes of the day (New York + 7) of the 15-minute bars of the fullest of the last few Fridays in the
    history: when this market trades on a Friday. None when the history has no Friday."""
    when = pd.to_datetime(np.asarray(times), unit="s")
    fridays = when[when.day_of_week == FRIDAY]
    if fridays.empty:
        return None
    days = fridays.normalize()
    recent = sorted(set(days))[-FRIDAYS_LOOKED_AT:]
    fullest = max(recent, key=lambda d: int((days == d).sum()))
    bars = fridays[days == fullest]
    return sorted(int(b.hour * 60 + b.minute) for b in bars)


def untested_windows(t: int, friday: list[int] | None = None) -> list[str]:
    """Windows of a forecast made at bar open time t that run into the weekend; such windows were never trained
    on or scored. A window of n bars starts with the next bar. With `friday` (from friday_session), a window runs
    into the weekend when fewer than n bars are left on a normal Friday after t; without it, every market is
    assumed to trade until Friday 24:00."""
    when = pd.to_datetime(t, unit="s")
    if when.day_of_week != FRIDAY:
        return []
    minute = when.hour * 60 + when.minute
    if friday:
        left = sum(1 for m in friday if m > minute)
        return [name for name, bars in WINDOWS if bars > left]
    return [name for name, bars in WINDOWS if minute + 15 * bars >= 24 * 60]
