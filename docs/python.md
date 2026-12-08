---
title: "Python"
description: "Install the package with pip, download the model, forecast in your own Python code, compute the inputs yourself, or run the ONNX file directly."
nav_order: 6
---

# Python

The code in the image is a Python package. Install it from GitHub to forecast inside your own program; it downloads the model from Hugging Face the same way the image does.

## Install

Python 3.12 or newer:

```bash
pip install git+https://github.com/psyb0t/market-range-forecaster
```

This also installs the training dependencies (LightGBM, scikit-learn, onnx, onnxmltools). LightGBM needs the OpenMP runtime: on Debian or Ubuntu, `apt-get install libgomp1`.

## Forecast

```python
from market_range_forecaster.bars import check_bars, load_frames
from market_range_forecaster.forecast import Model, forecast
from market_range_forecaster.hub import download_model

model = Model(download_model("model"))  # plain files in ./model, downloaded once

# clock: your server's clock, see the clock table in Input files
m15, h1, d1 = load_frames("m15.csv", "h1.csv", "d1.csv", clock="ny7")
check_bars(m15, h1, d1)
row = forecast(model, m15, h1, d1, last=1).iloc[-1]
print("next 4 hours: likely", row["range16_mean_price"], "limit", row["range16_q90_price"])
```

## API

### `market_range_forecaster.hub`

`download_model(directory, repo="psyb0t/market-range-forecaster", revision=MODEL_REVISION) -> Path`

Makes sure `directory` holds `model.json`, `io_examples.json` and the ONNX file at `revision`, downloading them over HTTPS from huggingface.co as plain files if they are missing or from another revision, and returns the directory. `MODEL_REVISION` is the Hugging Face commit this version of the code was released with. It sends `$HF_TOKEN` when set. Raises `DownloadError` when the download fails, when the directory cannot be written (checked before downloading anything), or when the directory holds a model you trained (`model.json` without `.revision`), which it never overwrites.

### `market_range_forecaster.bars`

`load_bars(path, clock="ny7", drop_last=False) -> DataFrame`

Reads one CSV file (`time,open,high,low,close,tick_volume`), sorts it, drops repeated times and moves the times from `clock` to New York + 7 (see [the clock](input-files.md#the-clock)). `drop_last=True` drops the final row, for a file that ends with the bar still forming. Raises `BarsError` on a missing or unreadable file, a missing column, times that are not numbers, or an unknown clock.

`load_frames(m15_path, h1_path, d1_path, clock="ny7", drop_last=False) -> (m15, h1, d1)`

Reads the three files with `load_bars` (`drop_last` applies to the 15-minute file). On a clock 2 hours or more from New York + 7 (`needs_daily_rebuild`), it builds the daily bars from the hourly ones with `daily_from_hourly` and does not read `d1_path`; it raises `BarsError` when the hourly bars give fewer than 1,000 days (see [the clock](input-files.md#the-clock)).

`needs_daily_rebuild(t, clock) -> bool` and `daily_from_hourly(h1) -> DataFrame`

`needs_daily_rebuild` says whether a server on `clock` starts its day 2 hours or more from New York + 7's midnight at time `t`. `daily_from_hourly` cuts hourly bars already on New York + 7 into days at its midnight and leaves out the day still forming.

`check_bars(m15, h1, d1) -> None`

Raises `BarsError` unless the three frames are long enough, spaced as 15-minute, hourly and daily bars, carry tick volume, and end together. The messages are listed in [Troubleshooting](troubleshooting.md).

`friday_session(times) -> list[int] | None` and `untested_windows(t, friday=None) -> list[str]`

`friday_session` learns when a market trades on a normal Friday from its bar times (the fullest of the last four Fridays). `untested_windows` gives the windows (`"day"`, `"4h"`, `"1h"`) of a forecast made at bar open `t` that run into the weekend; without `friday` it assumes trading until Friday 24:00.

### `market_range_forecaster.forecast`

`Model(model_dir)`

Loads `model.json` and the ONNX file from a model directory: one from `download_model` or one you trained. Raises `ModelError` when `model.json` is missing or unreadable, or when the model reads other inputs than this version of the code computes. `Model.run(x)` takes an array of inputs `[n, 28]` in `FEATURES` order and returns the six ranges in ATR, `[n, 6]`.

`forecast(model, m15, h1, d1, last=1) -> DataFrame`

Forecasts for the last `last` closed 15-minute bars (bars older than the newest that lack an input are skipped). One row per bar with the columns of [`predict --json`](forecasts.md#what-you-get-back): `time`, the six ranges in ATR, `atr`, the six in price, and `untested` (the weekend windows, comma separated). Raises `MissingInputsError` when the newest bar lacks an input.

### `market_range_forecaster.features`

`build_from_frames(m15, h1, d1) -> DataFrame`

The model inputs: one row per 15-minute bar with `server_time`, the 28 inputs named in `FEATURES` and `_atr14`, the 15-minute ATR(14) the ranges are measured in. Give it more than `WARMUP_M15` 15-minute bars and `WARMUP_H1` and `WARMUP_D1` bars of history before the rows you use. [Model inputs](inputs.md) describes each input.

## Run the ONNX file directly

To use the model without the forecast helper, or to check a port to another language against it. The inputs are computed on bar times on New York + 7, the clock the model was trained on, so pass your server's clock to `load_frames` (see [the clock](input-files.md#the-clock)). A wrong clock gives wrong forecasts with no error.

```python
import numpy as np
import onnxruntime as ort

from market_range_forecaster.bars import load_frames
from market_range_forecaster.features import FEATURES, build_from_frames

# clock: your server's clock; files must end with a closed bar (or pass drop_last=True)
m15, h1, d1 = load_frames("m15.csv", "h1.csv", "d1.csv", clock="ny7")
last = build_from_frames(m15, h1, d1).iloc[[-1]]
session = ort.InferenceSession("model/market-range-forecaster.onnx")
ranges = session.run(["range_atr"], {"features": last[FEATURES].to_numpy(np.float32)})[0][0]
print("next 4 hours in price: likely", ranges[2] * last["_atr14"].iloc[0], "limit", ranges[3] * last["_atr14"].iloc[0])
```

The file takes `features`, float32 `[n, 28]`, and returns `range_atr`, float32 `[n, 6]`: hour likely, hour limit, 4-hour likely, 4-hour limit, day likely, day limit, in ATR. A port to another language has to convert the server's bar times to New York + 7 first, cut the daily bars on that clock, and compute the same inputs; [`features.py`](https://github.com/psyb0t/market-range-forecaster/blob/main/src/market_range_forecaster/features.py) and [`clock.py`](https://github.com/psyb0t/market-range-forecaster/blob/main/src/market_range_forecaster/clock.py) are the reference.

## Train

`market_range_forecaster.train.train(bars, out, clock="ny7") -> dict` trains on a directory of feeds and writes a model directory; it returns the last-12-months scores. See [Training](training.md).
