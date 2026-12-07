---
title: "How it works"
description: "How the model turns bars into a likely range and a limit: the HAR line, the decision trees, the calibration, the data, the checks and how well it does."
nav_order: 8
---

# How it works

The model is a set of decision trees, built with LightGBM, plus a simple volatility formula for two of its six outputs. It is published as one ONNX file. The [model card](https://huggingface.co/psyb0t/market-range-forecaster) has the full results; this page explains the mechanics.

## From bars to inputs

At every closed 15-minute bar, [`features.py`](https://github.com/psyb0t/market-range-forecaster/blob/main/src/market_range_forecaster/features.py) computes 28 numbers from the three bar files: how the last hour, 4 hours and day compare with the usual size of a bar, how the market usually moves at this time of day, where in the week and day the bar sits, and so on ([Model inputs](inputs.md)). All are measured in the 15-minute ATR, and none is a price or a date, so one model serves gold, stock indices and currency pairs. Each input uses only bars that had closed by then.

## Decision trees

A decision tree is a chain of yes/no questions about the inputs that ends in a number:

```
Is it within an hour of the US market open?
├─ yes: Was the last bar bigger than usual?
│       ├─ yes → 4.1 ATR
│       └─ no  → 2.8 ATR
└─ no:  Has the last day been quieter than usual?
        ├─ yes → 1.2 ATR
        └─ no  → 1.9 ATR
```

Nobody writes the questions. Training tries the inputs at many cut-off points and keeps the question that best separates bars followed by big moves from bars followed by small ones. One tree is crude, so LightGBM builds dozens to hundreds, each trained on the mistakes the trees before it still make, and the answer is their sum (gradient boosting). Every set of trees predicts the logarithm of the range, because ranges are skewed: many quiet hours, a few wild ones.

## Six outputs, six fits

| Output | How |
| --- | --- |
| Next hour, likely range | a HAR line plus trees that correct it, scored on absolute miss |
| Next 4 hours, likely range | a HAR line plus trees that correct it, scored on absolute miss |
| Next day, likely range | trees on all 28 inputs, scored on squared miss |
| Next hour and 4 hours, limit | trees on all 28 inputs, 9:1 lopsided miss |
| Next day, limit | trees on 24 of the inputs, 9:1 lopsided miss |

- **HAR line.** HAR (Corsi, 2009) forecasts volatility as a straight-line mix of recent volatility over a day, a week and a month. Here one line, fitted on all markets at once, combines the logarithms of the last hour's, 4 hours' and day's range, the average daily range of the last 5 and 22 days, and the usual range at this time of day. The trees then learn only what the line gets wrong.
- **The limit.** Trees trained under a lopsided rule: a guess that is too low costs 9 times more than one that is too high, so the cheapest answer is too low about 1 time in 10 (quantile regression). Each limit is then multiplied by one constant so it covers 90% of the rows held aside from training (calibration).
- **Which design.** Each output's design was picked by a fixed rule: on every year from 2017, five designs for the likely range and two for the limit were trained and scored, and for each year the rule kept the design with the best average score over the earlier years. Every year picked the same designs, the ones above.

The recipe lives in [`model.py`](https://github.com/psyb0t/market-range-forecaster/blob/main/src/market_range_forecaster/model.py); `train` uses the same code.

## Data and checks

- **Data.** 14 price feeds from three brokers for gold, the S&P 500 and Nasdaq 100 index CFDs, EURUSD, GBPUSD and USDJPY, from 2011 at the earliest: about 3.6 million 15-minute bars.
- **One clock.** Some brokers' servers switched daylight saving on EU dates for some years. Those stretches were moved to New York + 7, so every market's time of day means the same thing.
- **Cleaning.** Stretches with a wrong clock, packed or missing bars were removed. A one-bar spike that other feeds showed at the same moment (a data release) stays; a spike no other feed showed was treated as an error.
- **No look-ahead.** Tests rebuild sampled rows from their past alone and require identical inputs; [`check`](command-line.md#check) repeats this on a synthetic market on your machine.
- **Years held out.** Each year from 2020 to 2025 was forecast by a model trained only on bars that ended 3 days before the year started. The last 12 months were held out of training.

## How well it does

The benchmark is HAR-D: a HAR line fitted separately for each market, with time-of-day terms, the usual way to forecast volatility. "Missed less" means the model's typical error was that much smaller.

| Year | Missed less than HAR-D (hour / 4 hours / day) | Limit held (hour / 4 hours / day) |
| --- | --- | --- |
| 2020 | 1.7% / 1.3% / 1.2% | 90.4% / 91.1% / 92.1% |
| 2021 | 1.7% / 1.0% / 1.5% | 90.0% / 90.5% / 89.1% |
| 2022 | 2.1% / 1.5% / 4.8% | 90.2% / 89.1% / 87.9% |
| 2023 | 2.4% / 1.6% / 3.1% | 90.2% / 90.7% / 92.4% |
| 2024 | 2.2% / 1.5% / 3.0% | 89.3% / 88.5% / 86.3% |
| 2025 (to 2025-12-07) | 2.2% / 1.8% / 0.1% | 90.3% / 90.9% / 93.3% |
| Last 12 months (to 2026-12-07) | 2.9% / 2.7% / 1.6% | 89.7% / 89.9% / 90.5% |

A small, steady edge for the hour and 4 hours. The day forecast's edge cannot be told apart from zero in 2020 and 2025, and it moves the most from year to year. An earlier, buggy version was scored on the last 12 months before the final design was picked, so treat that row as a check rather than an untouched test. The model card has the results per market, broker and hour, the 95% intervals, and the weak spots.
