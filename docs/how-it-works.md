---
title: "How it works"
description: "How the model turns bars into a likely range and a limit: the inputs, the decision trees, the HAR line, the limit and its calibration, and the design choice."
nav_order: 8
---

# How it works

The model is a set of decision trees, built with LightGBM, plus a simple volatility formula for two of its six outputs. It is published as one ONNX file. This page explains the mechanics; the [model card](https://huggingface.co/psyb0t/market-range-forecaster) has the data, the training run and the results.

## From bars to inputs

At every closed 15-minute bar, [`features.py`](https://github.com/psyb0t/market-range-forecaster/blob/main/src/market_range_forecaster/features.py) computes 28 numbers from the three bar files: how the last hour, 4 hours and day compare with the usual size of a bar, how the market usually moves at this time of day, where in the week and day the bar sits, and so on ([Model inputs](inputs.md)). Distances are in the 15-minute ATR, the rest are ratios, counts and time-of-day terms, and none is a price or a date, so one model serves gold, stock indices and currency pairs. Each input uses only bars that had closed by then.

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

## Six outputs

| Output | How |
| --- | --- |
| Next hour, likely range | a HAR line plus trees that correct it, scored on absolute miss |
| Next 4 hours, likely range | a HAR line plus trees that correct it, scored on absolute miss |
| Next day, likely range | trees on all 28 inputs, scored on squared miss |
| Next hour and 4 hours, limit | trees on all 28 inputs, 9:1 lopsided miss |
| Next day, limit | trees on 24 of the inputs, 9:1 lopsided miss |

- **HAR line.** HAR (Corsi, 2009) forecasts volatility as a straight-line mix of recent volatility over a day, a week and a month. Here one line per window (hour and 4 hours), fitted on all markets at once, combines the logarithms of the last hour's, 4 hours' and day's range, the average daily range of the last 5 and 22 days, and the usual range at this time of day. The trees then learn only what the line gets wrong.
- **The limit.** Trees trained under a lopsided rule: a guess that is too low costs 9 times more than one that is too high, so the cheapest answer is too low about 1 time in 10 (quantile regression). Each limit is then multiplied by one constant so it covers 90% of the rows held aside from training (calibration).
- **What "likely" means.** The hour and 4-hour likely ranges are fitted on the absolute error of the log range, so they estimate the median; the day's is fitted on the squared error of the log range, so it is the geometric mean.
- **Which design.** Each output's design was picked by a fixed rule: on every year from 2017, five designs for the likely range and two for the limit were trained and scored, and for each year from 2020 the rule kept the design with the best average score over the earlier years (2017 to 2019 only fed those averages). Every year picked the same designs, the ones above.

The recipe lives in [`model.py`](https://github.com/psyb0t/market-range-forecaster/blob/main/src/market_range_forecaster/model.py); `train` uses the same code.

## Data, testing and results

The [model card](https://huggingface.co/psyb0t/market-range-forecaster) has the training data, how it was cleaned and tested, the training run (rows, trees kept, loss per tree), the scores against the HAR-D benchmark by year and by market, and the weak spots. In short: a small, steady edge over HAR-D for the hour and 4 hours, a thin one for the day, and limits that held about 9 times in 10.
