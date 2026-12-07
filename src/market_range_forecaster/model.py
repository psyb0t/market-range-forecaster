# Generated from the training code the published model was trained with. Do not edit by hand.
"""The six fits: which inputs each uses, its loss, and whether it starts from a pooled HAR line.
RECIPE was picked by a nested walk-forward: for each year, the design with the best average score
over the earlier years. RangeModel.predict returns the log range before the limit shift.

The same code the published model was trained with.
"""

from __future__ import annotations

from dataclasses import dataclass

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

from .features import FEATURES

ADDED = ["d1_range5", "d1_range22", "prof4", "prof16"]


BASE_INPUTS = ["range4", "range16", "range96", "d1_range5", "d1_range22"]


BASE_CLIP = 1e-3


PROFILE = {"range4": "prof4", "range16": "prof16", "range96": "prof16"}


@dataclass(frozen=True)
class Spec:
    columns: tuple[str, ...]
    objective: dict
    base: bool


QUANTILE = {"objective": "quantile", "alpha": 0.9}


RECIPE = {
    "range4_mean": Spec(tuple(FEATURES), {"objective": "regression_l1"}, True),
    "range4_q90": Spec(tuple(FEATURES), QUANTILE, False),
    "range16_mean": Spec(tuple(FEATURES), {"objective": "regression_l1"}, True),
    "range16_q90": Spec(tuple(FEATURES), QUANTILE, False),
    "range96_mean": Spec(tuple(FEATURES), {"objective": "regression"}, False),
    "range96_q90": Spec(tuple(f for f in FEATURES if f not in ADDED), QUANTILE, False),
}


def matrix(data) -> np.ndarray:
    """All inputs in FEATURES order as float64, from a frame or an [n, len(FEATURES)] array."""
    if isinstance(data, pd.DataFrame):
        return data[FEATURES].to_numpy(np.float64)
    return np.asarray(data, dtype=np.float64)


class PooledBase:
    """One linear HAR for all markets on the logs of BASE_INPUTS and the time-of-day profile."""

    def __init__(self, stem: str):
        self.inputs = [FEATURES.index(c) for c in BASE_INPUTS]
        self.profile = FEATURES.index(PROFILE[stem])

    def _x(self, x: np.ndarray) -> np.ndarray:
        prof = x[:, self.profile]
        return np.c_[np.log(np.clip(x[:, self.inputs], BASE_CLIP, None)), np.where(np.isnan(prof), self.fill, prof)]

    def fit(self, x: np.ndarray, y: np.ndarray) -> "PooledBase":
        self.fill = float(np.nanmedian(x[:, self.profile]))
        line = LinearRegression().fit(self._x(x), y)
        self.coef, self.intercept = line.coef_.astype(float), float(line.intercept_)
        return self

    def predict(self, x: np.ndarray) -> np.ndarray:
        return self._x(x) @ self.coef + self.intercept


class RangeModel:
    """One output: optional pooled base, then LightGBM trees on `columns`."""

    def __init__(self, task: str, params: dict):
        self.task, self.spec = task, RECIPE[task]
        self.columns = list(self.spec.columns)
        self.index = [FEATURES.index(c) for c in self.columns]
        self.lgbm = lgb.LGBMRegressor(**{**params, **self.spec.objective})
        self.base: PooledBase | None = None
        self.limit_offset = 0.0

    def _trees_x(self, x: np.ndarray) -> np.ndarray:
        return x[:, self.index].astype(np.float32)

    def fit(self, core, y_core: np.ndarray, evals: list[tuple], callbacks: list, eval_names=None) -> "RangeModel":
        """evals: [(data, y), ...] scored after each tree; early stopping goes through `callbacks`."""
        xc = matrix(core)
        kw: dict = {"callbacks": callbacks}
        if evals:
            kw["eval_set"] = [(self._trees_x(matrix(d)), y) for d, y in evals]
            if eval_names:
                kw["eval_names"] = eval_names
        if self.spec.base:
            self.base = PooledBase(self.task.split("_")[0]).fit(xc, y_core)
            kw["init_score"] = self.base.predict(xc)
            if evals:
                kw["eval_init_score"] = [self.base.predict(matrix(d)) for d, _ in evals]
        self.lgbm.fit(self._trees_x(xc), y_core, **kw)
        return self

    @property
    def booster_(self):
        return self.lgbm.booster_

    @property
    def best_iteration_(self):
        return self.lgbm.best_iteration_

    def trees(self, data) -> np.ndarray:
        return np.asarray(self.lgbm.predict(self._trees_x(matrix(data)), raw_score=self.spec.base))

    def predict(self, data) -> np.ndarray:
        """Log range before the limit shift."""
        x = matrix(data)
        out = np.asarray(self.lgbm.predict(self._trees_x(x), raw_score=self.spec.base))
        return out + self.base.predict(x) if self.base is not None else out
