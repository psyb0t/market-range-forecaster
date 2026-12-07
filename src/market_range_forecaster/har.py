# Generated from the training code the published model was trained with. Do not edit by hand.
"""The benchmark the model is scored against: HAR-D, fitted per market (rows need a symbol column).

The same code the published model was trained with.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

SMOOTH_ROWS = 50


def _slot(df: pd.DataFrame) -> pd.Series:
    t = df["server_time"].to_numpy()
    return pd.Series((t % 86400) // 900 + 96 * pd.to_datetime(t, unit="s").day_of_week.to_numpy(), index=df.index)


class ClockProfile:
    def __init__(self, stat: str):
        self.stat = stat

    def fit(self, df: pd.DataFrame, y: np.ndarray) -> "ClockProfile":
        d = pd.DataFrame({"symbol": df["symbol"].to_numpy(), "slot": _slot(df).to_numpy(), "y": y})
        if self.stat == "median":
            self.by_symbol = d.groupby(["symbol", "slot"])["y"].median()
            self.by_slot = d.groupby("slot")["y"].median()
            self.overall = float(np.median(y))
        else:
            g = d.groupby(["symbol", "slot"])["y"].agg(["sum", "count"])
            sym_rate = d.groupby("symbol")["y"].mean()
            prior = sym_rate.reindex(g.index.get_level_values(0)).to_numpy()
            rate = (g["sum"].to_numpy() + SMOOTH_ROWS * prior) / (g["count"].to_numpy() + SMOOTH_ROWS)
            self.by_symbol = pd.Series(rate, index=g.index)
            self.by_slot = d.groupby("slot")["y"].mean()
            self.overall = float(np.mean(y))
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        keys = pd.MultiIndex.from_arrays([df["symbol"].to_numpy(), _slot(df).to_numpy()])
        out = self.by_symbol.reindex(keys).to_numpy(dtype=float, copy=True)
        miss = np.isnan(out)
        out[miss] = self.by_slot.reindex(_slot(df).to_numpy()[miss]).to_numpy()
        return np.where(np.isnan(out), self.overall, out)


HAR_INPUTS = ("range4", "range16", "range96", "d1_range5", "d1_range22")


PROFILE_FOR = {"range4_next": "prof4", "range16_next": "prof16", "range96_next": "prof16"}


def _har_logs(df: pd.DataFrame) -> list[np.ndarray]:
    return [np.log(np.clip(df[c].to_numpy(float), 1e-3, None)) for c in HAR_INPUTS]


class _PerSymbol:
    """Fits one model per instrument and a pooled one for an instrument the training rows never had."""

    def _fit_groups(self, df: pd.DataFrame, y: np.ndarray, make) -> None:
        self.pooled = make(df, y)
        self.by_symbol = {}
        sym = df["symbol"].to_numpy()
        for name in np.unique(sym):
            m = sym == name
            if m.sum() >= 2000 and len(np.unique(y[m])) > 1:
                self.by_symbol[name] = make(df[m], y[m])

    def _predict_groups(self, df: pd.DataFrame, apply) -> np.ndarray:
        out = np.empty(len(df))
        sym = df["symbol"].to_numpy()
        for name in np.unique(sym):
            m = sym == name
            out[m] = apply(self.by_symbol.get(name, self.pooled), df[m])
        return out


class HarRange(_PerSymbol):
    """HAR-D benchmark, fitted per instrument: a least-squares line on the logs of the last 4, 16 and 96 bars'
    ranges, of the 5- and 22-day average daily range (Corsi's weekly and monthly terms), the instrument's clock
    profile (median log label at that weekday and 15-minute slot) and the rolling time-of-day profile of the
    last 28 days. Ranges stand in for realized variance. Its 0.9 bound adds the instrument's 0.9 quantile of
    training residuals."""

    def __init__(self, label: str):
        self.label = label

    def _x(self, df: pd.DataFrame, clock: "ClockProfile") -> np.ndarray:
        cl = clock.predict(df)
        prof = df[PROFILE_FOR[self.label]].to_numpy(float)
        return np.c_[(*_har_logs(df), cl, np.where(np.isnan(prof), cl, prof))]

    def _make(self, df: pd.DataFrame, y: np.ndarray) -> tuple:
        clock = ClockProfile("median").fit(df, y)
        x = self._x(df, clock)
        line = LinearRegression().fit(x, y)
        return clock, line, float(np.quantile(y - line.predict(x), 0.9))

    def fit(self, df: pd.DataFrame, y_log: np.ndarray) -> "HarRange":
        self._fit_groups(df, y_log, self._make)
        return self

    def predict(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        mean = self._predict_groups(df, lambda m, d: m[1].predict(self._x(d, m[0])))
        q90 = self._predict_groups(df, lambda m, d: np.full(len(d), m[2]))
        return mean, mean + q90
