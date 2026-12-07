import numpy as np
import pandas as pd
import pytest
from conftest import resample, synthetic_m15

from market_range_forecaster.bars import BarsError, check_bars, friday_session, load_bars, untested_windows


@pytest.fixture(scope="module")
def frames():
    m15 = synthetic_m15(3, years=5)
    return m15, resample(m15, 3600), resample(m15, 86400)


def test_load_bars_sorts_dedups_and_drops_last(tmp_path):
    p = tmp_path / "b.csv"
    pd.DataFrame(
        {"time": [1800, 900, 900], "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "tick_volume": 1}
    ).to_csv(p, index=False)
    assert load_bars(str(p))["time"].tolist() == [900, 1800]
    assert load_bars(str(p), drop_last=True)["time"].tolist() == [900]


@pytest.mark.parametrize(
    "frame, message",
    [
        (pd.DataFrame({"time": [1], "open": [1]}), "missing columns"),
        (pd.DataFrame({"time": ["x"], "open": 1, "high": 1, "low": 1, "close": 1, "tick_volume": 1}), "Unix seconds"),
    ],
)
def test_load_bars_rejects_bad_files(tmp_path, frame, message):
    p = tmp_path / "b.csv"
    frame.to_csv(p, index=False)
    with pytest.raises(BarsError, match=message):
        load_bars(str(p))


def test_load_bars_rejects_unknown_clock(tmp_path):
    p = tmp_path / "b.csv"
    pd.DataFrame({"time": [900], "open": 1, "high": 1, "low": 1, "close": 1, "tick_volume": 1}).to_csv(p, index=False)
    with pytest.raises(BarsError, match="unknown clock"):
        load_bars(str(p), clock="UTC+2")


def test_check_bars_accepts_aligned_frames(frames):
    check_bars(*frames)


def test_check_bars_rejects_short_history(frames):
    m15, h1, d1 = frames
    with pytest.raises(BarsError, match="D1: .* bars given"):
        check_bars(m15, h1, d1.tail(100))


def test_check_bars_rejects_wrong_timeframe(frames):
    m15, h1, d1 = frames
    with pytest.raises(BarsError, match="H1: bars are usually 900 seconds apart"):
        check_bars(m15, m15, d1)


def test_check_bars_rejects_zero_tick_volume(frames):
    m15, h1, d1 = frames
    with pytest.raises(BarsError, match="tick_volume is zero"):
        check_bars(m15.assign(tick_volume=0), h1, d1)


def test_check_bars_rejects_stale_hourly_file(frames):
    m15, h1, d1 = frames
    with pytest.raises(BarsError, match="H1 ends at"):
        check_bars(m15, h1.iloc[:-3], d1)


def test_untested_windows_only_on_friday_evening():
    friday = int(pd.Timestamp("2026-12-04 23:45").timestamp())
    assert untested_windows(friday) == ["day", "4h", "1h"]
    assert untested_windows(int(pd.Timestamp("2026-12-04 08:00").timestamp())) == ["day"]
    assert untested_windows(int(pd.Timestamp("2026-12-03 23:45").timestamp())) == []
    assert np.isscalar(len(untested_windows(friday)))


@pytest.mark.parametrize(
    "when, windows",
    [
        ("2026-12-04 20:00", ["day", "4h"]),
        ("2026-12-04 19:45", ["day"]),
        ("2026-12-04 23:00", ["day", "4h", "1h"]),
        ("2026-12-04 22:45", ["day", "4h"]),
        ("2026-12-04 00:00", ["day"]),
    ],
)
def test_untested_windows_boundaries(when, windows):
    assert untested_windows(int(pd.Timestamp(when).timestamp())) == windows


def test_load_bars_missing_file(tmp_path):
    with pytest.raises(BarsError, match="no such file"):
        load_bars(str(tmp_path / "nope.csv"))


def test_load_bars_empty_file(tmp_path):
    p = tmp_path / "b.csv"
    p.write_text("")
    with pytest.raises(BarsError, match="not a readable CSV"):
        load_bars(str(p))


def friday_bars(day: str, last: str) -> list[int]:
    start, end = pd.Timestamp(day), pd.Timestamp(last)
    return [int(t.timestamp()) for t in pd.date_range(start, end, freq="15min")]


def test_friday_session_uses_the_fullest_recent_friday():
    short = friday_bars("2026-11-27 00:00", "2026-11-27 18:45")  # a holiday Friday
    full = friday_bars("2026-11-20 00:00", "2026-11-20 23:00")  # closes at 23:15
    minutes = friday_session(np.array(full + short))
    assert minutes is not None and minutes[-1] == 23 * 60


def test_early_friday_close_marks_more_windows():
    friday = friday_session(np.array(friday_bars("2026-11-20 00:00", "2026-11-20 23:00")))
    t = int(pd.Timestamp("2026-12-04 22:15").timestamp())  # only 3 bars left before a 23:00 last bar
    assert untested_windows(t) == ["day", "4h"]  # the clock rule alone misses the hour window
    assert untested_windows(t, friday) == ["day", "4h", "1h"]


def test_full_friday_matches_the_clock_rule():
    friday = friday_session(np.array(friday_bars("2026-11-20 00:00", "2026-11-20 23:45")))
    for hhmm in ("00:00", "19:45", "20:00", "22:45", "23:00", "23:45"):
        t = int(pd.Timestamp(f"2026-12-04 {hhmm}").timestamp())
        assert untested_windows(t, friday) == untested_windows(t)


def test_no_friday_in_history_falls_back_to_the_clock():
    assert friday_session(np.array(friday_bars("2026-11-19 00:00", "2026-11-19 23:45"))) is None
