# market-range-forecaster: setup and details

## Install

```bash
docker pull psyb0t/market-range-forecaster
mkdir -p model
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/model:/model" psyb0t/market-range-forecaster check
```

The image holds the code only and runs as a non-root user. On first use it downloads `model.json`, `io_examples.json` and the ONNX file from huggingface.co into `/model` as plain files, with a `.revision` file naming the model version. With that directory mounted, later runs reuse the files and work offline. `--user` lets it write into the mounted directory as you; a run without the mount downloads again every time. A directory that holds `model.json` but no `.revision` (a model you trained) is used as it is, never overwritten.

## Preparing the bar files

Each file: `time,open,high,low,close,tick_volume`, one bar per row, oldest first. `time` is the bar's open time in Unix seconds as the broker's server shows it (not converted to UTC). `tick_volume` is the number of price updates in the bar; the model reads it, so it must not be all zeros.

History: more than 3,000 fifteen-minute bars, at least 1,000 hourly bars and 1,000 daily bars. The three files must cover the same period: the hourly file may lag by the current hour and the daily file by the current day, no more.

From MetaTrader 5, with its Python package (`pip install MetaTrader5`, Windows, terminal running and logged in). Starting at position 1 skips the bar still forming:

```python
import MetaTrader5 as mt5
import pandas as pd

symbol = "EURUSD"  # the name your broker uses; some add a suffix
if not mt5.initialize():
    raise SystemExit(f"MetaTrader 5 not reachable: {mt5.last_error()}")
for tf, name, n in ((mt5.TIMEFRAME_M15, "m15", 5000), (mt5.TIMEFRAME_H1, "h1", 2000), (mt5.TIMEFRAME_D1, "d1", 1500)):
    rates = mt5.copy_rates_from_pos(symbol, tf, 1, n)
    if rates is None:
        raise SystemExit(f"no {name} bars for {symbol}: {mt5.last_error()}")
    pd.DataFrame(rates)[["time", "open", "high", "low", "close", "tick_volume"]].to_csv(f"{name}.csv", index=False)
```

## The clock

The model was trained on server times on New York time + 7 hours, a common MetaTrader broker clock: 8:30 New York is 15:30 server time all year. `--clock` converts other clocks:

- `ny7`: already New York + 7 (switches daylight saving on US dates). The default.
- `eu_dst`: UTC+2 in winter and UTC+3 in summer, switching on EU dates (one hour behind New York + 7 for a few weeks in March and around November).
- `utc`, `utc+2`, `utc+3`, ...: a fixed offset from UTC, whole hours only.

MetaTrader shows the server time in Market Watch; its difference from UTC in January, mid-March and July identifies the rule. For any other clock (London time, for example), convert the times to UTC first and pass `--clock utc`. Daily bars built on another clock's day cover a different 24 hours than the model learned from; on a clock other than `ny7`, building the daily file from the 15-minute bars on the New York + 7 day is closer to what the model expects.

## Reading the forecasts

- Over the published model's last 12 months of testing, the real range came out above the likely range (`_mean`) 46% to 50% of the time, and above the limit (`_q90`) about 10% of the time. The model card has the numbers per market, broker and hour.
- Windows are counted in bars. On a market that pauses for a few hours a day, 16 bars can span more than 4 hours of clock time.
- Text output (without `--json`) prints one line per bar with every value in ATR and in price, and a `[crosses the weekend, not tested: ...]` note when it applies.

Using them for stops and targets: the model card simulates plans with stops and targets at these distances on every bar, with no entry signal. All of them averaged about zero before costs, and lose after spread and fees. The forecasts size distances to the coming volatility; they do not create an edge by themselves.

## Train your own

```bash
mkdir -p my-model
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD/my-bars:/data/bars:ro" \
  -v "$PWD/my-model:/data/model" \
  psyb0t/market-range-forecaster \
  train --bars bars --out model --clock ny7
```

- `my-bars/<market>__<broker>/{m15,h1,d1}.csv`, one directory per feed. The benchmark is fitted per market, across brokers.
- `--clock` applies one rule to every feed; convert feeds whose clocks differ, or changed over the years, before training.
- It keeps the last 12 months aside, trains, calibrates each limit to 90% on held-aside rows, prints the last-12-months error against HAR-D and how often each limit held, checks the ONNX file against LightGBM, and writes `model.json`, the ONNX file and `lightgbm/*.txt`.
- Clean the bars first: one wrong price spike or a stretch of missing bars teaches the model the wrong thing.
- `--user` lets it write to the mounted directory as you; without it the run stops with "cannot write ...".

Forecast with the trained model:

```bash
docker run --rm \
  -v "$PWD/bars:/data/bars:ro" \
  -v "$PWD/my-model:/data/model:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 bars/m15.csv --h1 bars/h1.csv --d1 bars/d1.csv --model-dir model
```

## Error messages

These exit with code 2 (download problems with code 3) and print the reason on stderr.

| Message | Cause |
| --- | --- |
| `<file>: missing columns [...]` | the CSV lacks one of the six columns |
| `<file>: time must be Unix seconds (a whole number), not ...` | dates as text instead of Unix seconds |
| `unknown clock '...': use ny7, eu_dst, utc or utc+N with whole hours` | bad `--clock` value (lowercase only) |
| `M15: 2000 bars given, at least 3001 needed` (or H1, D1) | not enough history |
| `D1: bars are usually 900 seconds apart, expected 86400: wrong file, timeframe or time unit?` | the files are swapped (here the 15-minute file was passed as `--d1`) |
| `M15: tick_volume is zero on the last 50 bars; the model needs the tick count` | the export dropped tick volume |
| `H1 ends at ... but N M15 bars come after its last bar closed: refresh it, it must cover the same period` | the hourly or daily file is stale |
| `the last bar is missing inputs [...]: give more history or check the bars` | a gap or bad bar near the end |
| `<dir>: no feed directories (<market>__<broker>/ with m15.csv, h1.csv, d1.csv)` | `train` found no feeds |
| `no rows before the last 12 months: give more history` | `train` needs more than a year of usable rows |
| `cannot download https://huggingface.co/...: ...` (exit 3) | no network, or the model repository is not reachable |
| `cannot write ...: mount a writable directory for the model (in Docker, add --user ...)` (exit 3) | the mounted model directory is not writable; add `--user "$(id -u):$(id -g)"` |
