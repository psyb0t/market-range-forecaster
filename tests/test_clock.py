import numpy as np
import pandas as pd
import pytest

from market_range_forecaster.clock import ny7_shift


def ts(text: str) -> int:
    return int(pd.Timestamp(text).timestamp())


@pytest.mark.parametrize(
    "rule, when, hours",
    [
        ("ny7", "2026-01-15 12:00", 0),
        ("eu_dst", "2026-01-15 12:00", 0),
        ("eu_dst", "2026-03-18 12:00", 1),  # between the US and the EU switch
        ("eu_dst", "2026-07-15 12:00", 0),
        ("utc", "2026-01-15 12:00", 2),
        ("utc", "2026-07-15 12:00", 3),
        ("utc+2", "2026-07-15 12:00", 1),
        ("utc+3", "2026-01-15 12:00", -1),
        ("uk", "2026-01-15 12:00", 2),
        ("uk", "2026-07-15 12:00", 2),
        ("us_eastern", "2026-07-15 08:00", 7),
        ("sydney", "2026-07-15 22:00", -7),  # Sydney winter, UTC+10
        ("sydney", "2026-01-15 23:00", -9),  # Sydney summer, UTC+11
    ],
)
def test_shift_to_new_york_plus_7(rule, when, hours):
    assert ny7_shift(np.array([ts(when)]), rule)[0] == hours * 3600


def test_unknown_clock_is_named():
    with pytest.raises(ValueError, match="unknown clock 'ny'"):
        ny7_shift(np.array([0]), "ny")
