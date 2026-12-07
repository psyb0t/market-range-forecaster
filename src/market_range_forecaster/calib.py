# Generated from the training code the published model was trained with. Do not edit by hand.
"""Calibration fitted on the held-aside rows: a constant shift of each limit so it covers 90% of
them (split conformal).

The same code the published model was trained with.
"""

from __future__ import annotations

import numpy as np

QUANTILE = 0.9


def fit_offset(y: np.ndarray, bound: np.ndarray) -> float:
    return float(np.quantile(y - bound, QUANTILE))
