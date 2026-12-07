---
title: "Forecasts"
description: "What predict prints: the six ranges in ATR and in price, the weekend note, how to read a likely range and a limit, and what they are good for."
nav_order: 4
---

# Forecasts

`predict` prints one forecast per bar: for the next hour, 4 hours and day, a likely range and a limit, in ATR and in price. This page explains every field and how to use them.

## What you get back

Without `--json`, one text line per bar: the bar's open time on New York + 7, then each output in ATR (2 decimals) and in price (5 significant digits), and a `[crosses the weekend, not tested: ...]` note when it applies:

```
2026-12-02 16:30:00 (New York + 7) range4_mean=2.68 ATR (0.0020213 in price), range4_q90=4.29 ATR (0.0032407 in price), range16_mean=4.07 ATR (0.0030722 in price), range16_q90=6.35 ATR (0.0047968 in price), range96_mean=8.50 ATR (0.0064197 in price), range96_q90=14.10 ATR (0.010643 in price)
```

With `--json`, one object per bar (ranges in ATR to 4 decimals, prices to 8 significant digits):

```json
{
  "time": 1796229000,
  "range4_mean": 2.6769,
  "range4_q90": 4.2917,
  "range16_mean": 4.0685,
  "range16_q90": 6.3525,
  "range96_mean": 8.5017,
  "range96_q90": 14.0952,
  "atr": 0.00075510568,
  "range4_mean_price": 0.0020213312,
  "range4_q90_price": 0.0032406924,
  "range16_mean_price": 0.0030721608,
  "range16_q90_price": 0.0047967757,
  "range96_mean_price": 0.0064196931,
  "range96_q90_price": 0.010643329,
  "untested": []
}
```

| Field | Meaning |
| --- | --- |
| `time` | open time of the bar the forecast is made at, on New York + 7; the windows start when that bar closes |
| `range4_mean`, `range4_q90` | next hour (4 bars): likely range and limit |
| `range16_mean`, `range16_q90` | next 4 hours (16 bars) |
| `range96_mean`, `range96_q90` | next day (96 bars) |
| `atr` | the 15-minute ATR(14) at that bar, in price |
| `..._price` | the same six distances in price (ATR value times `atr`) |
| `untested` | windows that run into the weekend, judged from when this market trades on a normal Friday in your bars; the model was never trained or scored on them. Holidays and other closures are not marked. |

Ranges without `_price` are in units of the 15-minute ATR(14) at that bar: with an ATR of 5 pips, 3 ATR is 15 pips.

## Reading the forecasts

- A range is the distance between the highest and the lowest price in the window, in no direction. A 4-hour range of 20 pips can be 12 up and 8 down, or all 20 down. A move from the entry in one direction is at most the whole range.
- `_mean` is a middle guess: the real range comes out above it about half the time, less often for the day on some markets (the [model card](https://huggingface.co/psyb0t/market-range-forecaster) has the numbers).
- `_q90` is the limit: the real range stayed under it about 9 times in 10. It is weakest around the server day rollover (New York + 7 00:00 to 02:59), and a surprise announcement can break it.
- Windows are counted in bars. On a market that pauses for a few hours a day, 16 bars can span more than 4 hours of clock time.
- The model's scores, by year and by market, are on the [model card](https://huggingface.co/psyb0t/market-range-forecaster).

## Distance from the entry

A range spans both directions, so price gets a given distance from the entry in one direction far less often than the range itself: within the next 4 hours, about 1 time in 7 for the likely range and 1 in 30 for the limit. The [model card](https://huggingface.co/psyb0t/market-range-forecaster) has the table.

## Stops, targets and position size

The forecasts size things to the coming volatility: stops and targets that widen before busy hours and tighten at night, and a position size that shrinks when the expected range grows, instead of a fixed multiple of the ATR, which only follows the ATR after the market has already got busy.

They do not give an edge by themselves. Stops and targets at these distances, entered at every bar with no entry signal, averaged about zero before costs (the [model card](https://huggingface.co/psyb0t/market-range-forecaster) has the test); spread, fees and slippage come on top. An edge has to come from your entry signal.
