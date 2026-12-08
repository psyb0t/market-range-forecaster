---
title: "Getting started"
description: "Pull the image, run a first forecast on the bundled synthetic bars, keep the model in a mounted directory, then run it on your own bars."
nav_order: 2
---

# Getting started

The shortest path from nothing to a forecast. You need Docker; nothing else is installed on the host.

## 1. Get the example bars

The repository ships a synthetic set of 15-minute, hourly and daily bars (a made-up market) in [`examples/bars/`](https://github.com/psyb0t/market-range-forecaster/tree/main/examples/bars):

```bash
git clone https://github.com/psyb0t/market-range-forecaster
cd market-range-forecaster
```

## 2. Run a forecast

```bash
mkdir -p model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  -v "$PWD/examples/bars:/bars:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 /bars/m15.csv --h1 /bars/h1.csv --d1 /bars/d1.csv
```

The first run downloads the model (about 9 MB) from Hugging Face into `model/` and prints:

```
downloading the model psyb0t/market-range-forecaster@02d2999c048704c76b383f0d955ba71208c02808 into /model
2020-01-01 05:45:00 (New York + 7) range4_mean=1.57 ATR (0.0012753 in price), range4_q90=2.90 ATR (0.0023493 in price), ...
```

[Forecasts](forecasts.md) explains every field.

Run it again: the model is already in `model/`, so nothing is downloaded and no network is needed.

- `--user "$(id -u):$(id -g)"` lets the container write into `model/` as you.
- `-v "$PWD/model:/model"` keeps the model between runs. Without it, every run downloads again.
- `-v ".../examples/bars:/bars:ro"` mounts the bars read-only at `/bars`, so `--m15 /bars/m15.csv` and the others point at your files.

## 3. Check the install

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  psyb0t/market-range-forecaster \
  check
```

It ends with two lines like these and exits 0:

```
largest relative difference from io_examples.json: 2.3e-06
inputs rebuilt from the past only, largest difference: 0.0e+00
```

## 4. Use your own bars

Export three CSV files of one market (15-minute, hourly and daily bars) into a directory, find out which clock your broker's server uses, and run `predict` on them with `--clock`. [Input files](input-files.md) has the format, how much history, a MetaTrader 5 export script and the clock table. Add `--json` when a program reads the output; [Forecasts](forecasts.md) explains every field.
