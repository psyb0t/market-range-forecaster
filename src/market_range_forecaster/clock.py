# Generated from the training code the published model was trained with. Do not edit by hand.
"""Move bar times to the clock the model expects, New York time + 7 hours. ny7_shift(times, rule)
returns the seconds to add: 'ny7' for a server already on that clock (daylight saving on US dates),
'eu_dst' for a server on UTC+2/UTC+3 that switches on EU dates (one hour behind New York + 7 in the
weeks between the US and the EU switch), 'uk', 'us_eastern' and 'sydney' for those regions' clocks,
and 'utc' or 'utc+N' for a fixed offset.

The same code the published model was trained with.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def ny7_shift(t: np.ndarray, rule: str) -> np.ndarray:
    """Seconds to add to each time under `rule` to get New York + 7.

    "ny7": already New York + 7 (UTC+2 in winter, UTC+3 from the US switch in March to the US switch back).
    "eu_dst": UTC+2 in winter and UTC+3 in summer, switching on EU dates (a week or more later in March).
    "utc", "utc+2", "utc+3", ...: a fixed offset from UTC all year.
    "uk", "us_eastern", "sydney": UTC+0/+1 on EU dates, UTC-5/-4 on US dates, UTC+10/+11 on Sydney dates.
    The training feeds used only ny7 and eu_dst; the others serve brokers on other clocks at forecast time."""
    if rule == "ny7":
        return np.zeros(len(t), dtype=np.int64)
    if rule.startswith("utc"):
        try:
            hours = int(rule[3:] or 0)
        except ValueError:
            raise ValueError(
                f"unknown clock {rule!r}: use ny7, eu_dst, uk, us_eastern, sydney, utc or utc+N with whole hours"
            ) from None
        utc = pd.to_datetime(np.asarray(t) - hours * 3600, unit="s").tz_localize("UTC")
        ny7 = utc.tz_convert("America/New_York").tz_localize(None) + pd.Timedelta(hours=7)
        naive = pd.to_datetime(np.asarray(t), unit="s")
        return ((ny7 - naive).total_seconds()).astype(np.int64).to_numpy()
    # Regional clocks: (time zone, standard offset). Daylight saving is read at the server time less its
    # standard offset, as eu_dst below does.
    regional = {"uk": ("Europe/London", 0), "us_eastern": ("America/New_York", -5), "sydney": ("Australia/Sydney", 10)}
    if rule in regional:
        zone, base = regional[rule]
        naive = pd.to_datetime(np.asarray(t), unit="s")
        standard = (naive - pd.Timedelta(hours=base)).tz_localize("UTC")
        offset = standard.tz_convert(zone).tz_localize(None) - standard.tz_localize(None)
        utc = naive - offset
        ny7 = utc.tz_localize("UTC").tz_convert("America/New_York").tz_localize(None) + pd.Timedelta(hours=7)
        return ((ny7 - naive).total_seconds()).astype(np.int64).to_numpy()
    if rule != "eu_dst":
        raise ValueError(
            f"unknown clock {rule!r}: use ny7, eu_dst, uk, us_eastern, sydney, utc or utc+N with whole hours"
        )
    # Server time under EU rules -> UTC -> New York + 7.
    naive = pd.to_datetime(np.asarray(t), unit="s")
    eu = (naive - pd.Timedelta(hours=2)).tz_localize("UTC")
    eu_summer = np.array([bool(x.tz_convert("Europe/Athens").dst()) for x in eu])
    utc = naive - pd.to_timedelta(np.where(eu_summer, 3, 2), unit="h")
    ny = utc.tz_localize("UTC").tz_convert("America/New_York")
    ny7 = ny.tz_localize(None) + pd.Timedelta(hours=7)
    return ((ny7 - naive).total_seconds()).astype(np.int64).to_numpy()
