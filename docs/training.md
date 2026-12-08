---
title: "Training"
description: "Train a forecaster on your own bars with the published recipe: the directory layout, how much data, what it prints and writes, and how to use it."
nav_order: 7
---

# Training

`train` runs the recipe of the published model on your own bars: other markets, other brokers, or more recent data. It writes a model directory that `predict` and `check` run like the published one.

## Run it

```bash
mkdir -p my-model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/my-bars:/bars:ro" \
  -v "$PWD/my-model:/my-model" \
  psyb0t/market-range-forecaster \
  train --bars /bars --out /my-model --clock ny7
```

`--clock` is the clock of your bar files, your broker's server clock, not the model's: the tool moves the times to New York + 7, the clock the model was trained on, and `ny7` means they are already on it. [The clock](input-files.md#the-clock) has a table to find yours.

The two mounts put your `my-bars` directory at `/bars` and your `my-model` directory at `/my-model` inside the container; `--bars` and `--out` name those paths.

`--user` lets it write into `my-model/` as you; without it the run stops at the start with `cannot write ...`.

## The bars directory

One subdirectory per feed, named `<market>__<broker>`, each holding the three files described in [Input files](input-files.md):

```
my-bars/
├── EURUSD__brokerA/
│   ├── m15.csv
│   ├── h1.csv
│   └── d1.csv
└── US500__brokerB/
    ├── m15.csv
    ├── h1.csv
    └── d1.csv
```

- The part before `__` names the market. The HAR-D benchmark ([model card](https://huggingface.co/psyb0t/market-range-forecaster)) is fitted per market, across brokers.
- `--clock` applies one rule to every feed. Convert feeds whose clocks differ, or changed over the years, to one clock first.
- Clean the bars first: one wrong price spike or a stretch of missing or misplaced bars teaches the model the wrong thing.

How much: every feed needs 1,000 daily bars before its first training row (the daily inputs settle on them; unlike the published run, which had years of daily bars before its first row, `train` drops earlier rows), then more than a year of 15-minute bars, because the last 12 months are held out for scoring. The published model trained on 14 feeds from three brokers, from 2011 at the earliest.

## What it does

1. Builds the 28 inputs ([Model inputs](inputs.md)) and the answers: the range of the next 4, 16 and 96 bars, in ATR. A window that crosses a weekend or a gap of more than 4 hours is dropped.
2. Holds out the last 12 months.
3. Trains the six fits of the published recipe on every 4th bar before that (the starting bar moves by one each day so every quarter of the hour is covered). For each fit, the last 10% of those rows by time, after a 3-day gap, are held aside and not used to fit: the trees are fitted on the rows before them, and training stops 100 trees after the best score on the held-aside rows.
4. Shifts each limit so it covers 90% of the held-aside rows.
5. Scores the last 12 months once against HAR-D fitted on every training bar.
6. Writes the ONNX file, checks it against LightGBM, and writes `model.json`, six stored examples and the trees as plain-text LightGBM files.

[How it works](how-it-works.md) explains the recipe.

## What it prints

A run on two feeds:

```
EURUSD__brokerA: 87000 rows
US500__brokerB: 86816 rows
range4_mean: 28311 training rows, 3161 held-aside rows, best tree 617, held-aside loss 0.3092 -> 0.2992
range4_q90: 28311 training rows, 3161 held-aside rows, best tree 129, held-aside loss 0.0953 -> 0.0741
range16_mean: 27431 training rows, 3063 held-aside rows, best tree 389, held-aside loss 0.3084 -> 0.3001
range16_q90: 27431 training rows, 3063 held-aside rows, best tree 290, held-aside loss 0.1003 -> 0.0739
range96_mean: 21741 training rows, 2431 held-aside rows, best tree 66, held-aside loss 0.1987 -> 0.1287
range96_q90: 21741 training rows, 2431 held-aside rows, best tree 199, held-aside loss 0.0823 -> 0.0651
last 12 months, range4: error 2.8% below HAR-D, limit held 89.5%
last 12 months, range16: error 2.1% below HAR-D, limit held 88.9%
last 12 months, range96: error -1.0% below HAR-D, limit held 88.7%
ONNX against LightGBM on 64 rows: largest relative difference 1.5e-06
wrote model
```

The last-12-months lines test your model on data it never trained on (until you change something because of them): "error 2.8% below HAR-D" means its typical miss was 2.8% smaller than the benchmark's, and "limit held" should be near 90%. A negative number means HAR-D did better on that window, as for the day forecast in this small two-feed run.

## What it writes

| File | Content |
| --- | --- |
| `market-range-forecaster.onnx` | the model, calibration included |
| `model.json` | input order, outputs, calibration shifts, where the last 12 months start |
| `io_examples.json` | six held-out bars with their inputs and outputs, for `check` |
| `lightgbm/*.txt` | the six sets of trees as plain-text LightGBM models with named inputs |

## Use the trained model

```bash
docker run --rm \
  -v "$PWD/bars:/bars:ro" \
  -v "$PWD/my-model:/my-model:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 /bars/m15.csv --h1 /bars/h1.csv --d1 /bars/d1.csv --model-dir /my-model
```

A model directory without a `.revision` file is used as it is; the forecaster never downloads into it. `check --model-dir /my-model` checks it against its own stored examples.
