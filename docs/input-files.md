---
title: "Input files"
description: "The three CSV files of bars the forecaster reads: columns, an example of each, how much history, exporting from MetaTrader 5, and setting the server clock."
nav_order: 3
---

# Input files

The forecaster reads three CSV files of one market: 15-minute, hourly and daily bars. This page covers their format, how much history they need, how to export them from MetaTrader 5, and the `--clock` option that tells the forecaster which server clock their times use.

## The bar files

Three CSV files of one market, oldest first, each with the columns `time,open,high,low,close,tick_volume`:

- `time`: when the bar opened, in Unix seconds as the broker's server shows it (not converted to UTC);
- `open`, `high`, `low`, `close`: prices;
- `tick_volume`: the number of price updates in the bar. The model reads it, so it must not be all zeros.

The same hour in all three files:

```csv
time,open,high,low,close,tick_volume
1577847600,1.36224,1.36249,1.36098,1.36123,255
1577848500,1.36123,1.36163,1.36075,1.36116,405
1577849400,1.36116,1.36159,1.36071,1.36115,191
1577850300,1.36115,1.36178,1.36085,1.36147,171
```

That is `m15.csv`. `h1.csv` has the hour as one bar (first open, highest high, lowest low, last close, summed tick volume), and `d1.csv` the day:

```csv
time,open,high,low,close,tick_volume
1577847600,1.36224,1.36249,1.36071,1.36147,1022
```

```csv
time,open,high,low,close,tick_volume
1577836800,1.36253,1.36332,1.36035,1.36077,7228
```

How much history:

| File | Minimum | About |
| --- | --- | --- |
| `m15.csv` | more than 3,000 bars | 6 weeks |
| `h1.csv` | 1,000 bars | 8 weeks |
| `d1.csv` | 1,000 bars | 3 to 4 years |

The three files must cover the same period: the hourly file may lag by the current hour and the daily file by the current day, no more. Use closed bars only. A bar still forming has no final high and low; if the 15-minute file ends with one, pass `--drop-last`.

[`examples/bars/`](https://github.com/psyb0t/market-range-forecaster/tree/main/examples/bars) holds a complete synthetic set, a made-up market just over these minimums.

## Exporting bars from MetaTrader 5

With MetaTrader 5's Python package (`pip install MetaTrader5`; Windows, with the terminal running and logged in). Its times are already on the server clock, and starting at position 1 skips the bar still forming:

```python
import MetaTrader5 as mt5
import pandas as pd

symbol = "EURUSD"  # the name your broker uses; some add a suffix such as EURUSD.m
columns = ["time", "open", "high", "low", "close", "tick_volume"]

if not mt5.initialize():
    raise SystemExit(f"MetaTrader 5 not reachable: {mt5.last_error()}")
for timeframe, name, count in (
    (mt5.TIMEFRAME_M15, "m15", 5000),
    (mt5.TIMEFRAME_H1, "h1", 2000),
    (mt5.TIMEFRAME_D1, "d1", 1500),
):
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 1, count)
    if rates is None:
        raise SystemExit(f"no {name} bars for {symbol}: {mt5.last_error()}")
    pd.DataFrame(rates)[columns].to_csv(f"{name}.csv", index=False)
```

Other sources work the same way as long as the files have these columns and the times are the bar open on one consistent clock.

## The clock

The model was trained on server times on New York time + 7 hours, a common MetaTrader broker clock: data released at 8:30 New York is at 15:30 server time all year, and the server day starts when the New York session ends. The time-of-day inputs carry most of the hour and 4-hour forecasts, so a wrong clock gives wrong numbers without any error.

Find your server's offset from UTC (MetaTrader shows the server time in Market Watch) in January, between the second and the last Sunday of March, and in July, and pick the matching `--clock`:

| January | Mid-March | July | Your clock | `--clock` |
| --- | --- | --- | --- | --- |
| UTC+2 | UTC+3 | UTC+3 | New York + 7 | `ny7` (default) |
| UTC+2 | UTC+2 | UTC+3 | switches daylight saving on EU dates | `eu_dst` |
| UTC+2 | UTC+2 | UTC+2 | fixed UTC+2 | `utc+2` |
| UTC+3 | UTC+3 | UTC+3 | fixed UTC+3 | `utc+3` |
| UTC | UTC | UTC | UTC | `utc` |

Any fixed offset is `utc+N` with whole hours, in lowercase. If you cannot wait for those dates, the broker can tell you its rule. For any other clock, London time for example, convert the times to UTC first and pass `--clock utc`.

`--clock` moves the bar times, but a daily bar made on another clock's day still covers a different 24 hours than the ones the model learned from. On any clock other than `ny7`, build the daily file from your 15-minute bars on the New York + 7 day if you can.
