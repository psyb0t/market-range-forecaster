---
title: "Forecasts"
description: "What predict prints: the six ranges in ATR and in price, the weekend note, how to read a likely range and a limit, and what they are good for."
nav_order: 4
---

# Forecasts

`predict` prints one forecast per bar: for the next hour, 4 hours and day, a likely range and a limit, in ATR and in price. This page explains every field and how to use them.

## What you get back

A text line per bar, or with `--json` one object:

```json
{
  "time": 1796427900,
  "range4_mean": 0.955,
  "range4_q90": 1.5979,
  "range16_mean": 2.7464,
  "range16_q90": 4.7894,
  "range96_mean": 12.7803,
  "range96_q90": 20.2219,
  "atr": 0.0004590859,
  "range4_mean_price": 0.00043844698,
  "range4_q90_price": 0.00073356391,
  "range16_mean_price": 0.0012608154,
  "range16_q90_price": 0.0021987664,
  "range96_mean_price": 0.0058672543,
  "range96_q90_price": 0.0092836063,
  "untested": ["day", "4h", "1h"]
}
```

| Field | Meaning |
| --- | --- |
| `time` | open time of the bar the forecast is made at, server time on New York + 7 |
| `range4_mean`, `range4_q90` | next hour (4 bars): likely range and limit |
| `range16_mean`, `range16_q90` | next 4 hours (16 bars) |
| `range96_mean`, `range96_q90` | next day (96 bars) |
| `atr` | the 15-minute ATR(14) at that bar, in price |
| `..._price` | the same six distances in price (ATR value times `atr`) |
| `untested` | windows that run into the weekend; the model was never trained or scored on them |

Ranges without `_price` are in units of the 15-minute ATR(14) at that bar: with an ATR of 5 pips, 3 ATR is 15 pips.

## Reading the forecasts

- A range is the distance between the highest and the lowest price in the window, in no direction. A 4-hour range of 20 pips can be 12 up and 8 down, or all 20 down. A move from the entry in one direction is at most the whole range.
- `_mean` is a middle guess: in testing the real range came out above it a bit under half the time.
- `_q90` is the limit: in testing the real range stayed under it about 9 times in 10. It breaks more often around surprise news, which the model does not know about.
- Windows are counted in bars. On a market that pauses for a few hours a day, 16 bars can span more than 4 hours of clock time.
- The scores, per year, market, broker and hour, are on the [model card](https://huggingface.co/psyb0t/market-range-forecaster).

## Stops, targets and position size

The forecasts size distances to the coming volatility: a stop, a target or a position size that grows before busy hours and shrinks at night, instead of a fixed multiple of the ATR, which only follows the ATR after the market has already got busy.

They do not give an edge by themselves. The model card simulates stops and targets at these distances on every bar of the last 12 months with no entry signal: every plan averaged about zero before costs and lost after spread and fees. An edge has to come from your entry signal.
