---
title: "Model inputs"
description: "The 28 numbers the model reads at each 15-minute bar, in model order: what each one is and why it helps."
nav_order: 9
---

# Model inputs

[`features.py`](https://github.com/psyb0t/market-range-forecaster/blob/main/src/market_range_forecaster/features.py) turns the three bar files into 28 numbers per 15-minute bar. The model reads them in this order (also listed in `model.json` and in the ONNX file's metadata). None of them is a price or a date, so one model serves every market. Every input uses only bars that had closed by then.

The inputs are computed on bar times on New York + 7, the clock the model was trained on. A port has to convert the server's bar times to that clock first and cut the daily bars on it, or the time of day, the day's range and the daily inputs come out wrong with no error. [The clock](input-files.md#the-clock) has a table to find the server's clock.

## Terms

- **True range:** how far price moved in one bar, counting a jump from the previous bar's close: the largest of high minus low, high minus previous close, and previous close minus low.
- **ATR(n):** average true range: the average size of a bar over roughly the last n bars, using Wilder's smoothing (each new bar moves the average 1/n of the way towards its own true range). It is the yardstick here: most inputs and all outputs are measured in multiples of the M15 ATR(14).
- **M15, H1, D1:** 15-minute, 1-hour and 1-day bars.
- **EMA(n):** exponential moving average of the close over roughly n bars, weighting recent bars more.
- **ADX(14):** Wilder's average directional index, 0 to 100: how strongly price has been trending, in either direction. Low means sideways, high means a steady trend.
- **Bollinger width:** how spread out the last 20 closes are (four standard deviations), a classic squeeze measure.
- **Efficiency ratio:** net move over a window divided by the total distance travelled bar to bar, 0 to 1. Close to 1 means price went straight; close to 0 means it went back and forth.
- **Tick volume:** the number of price updates in a bar. A broker-specific measure of activity, not traded volume.

## The inputs

| # | Input | What it is | Why it helps |
| --- | --- | --- | --- |
| 1 | `atr14_50` | Short-term ATR divided by a longer ATR on M15 (14 bars against 50). | Above 1 means the last few hours are busier than usual; volatility tends to persist. |
| 2 | `atr14_200` | The same against a 200-bar ATR, about two days. | The slower comparison: is the whole recent stretch quiet or busy. |
| 3 | `range4` | High minus low of the last 4 M15 bars (the last hour), in ATR. | The most recent realized volatility. |
| 4 | `range16` | The same over the last 16 bars (4 hours). | Medium-term realized volatility. |
| 5 | `range96` | The same over the last 96 bars (one day). | Slow realized volatility. |
| 6 | `bar_range` | High minus low of the bar that just closed, in ATR. | A big bar is often followed by more. |
| 7 | `bar_body` | Distance between that bar's open and close, in ATR, ignoring direction. | Separates a decisive bar from an indecisive one of the same size. |
| 8 | `max_tr16` | The largest true range among the last 16 bars, in ATR. | Whether a shock happened recently. |
| 9 | `bb_width` | Bollinger width of the last 20 closes, in ATR. | Tight width is a squeeze, which often comes before a bigger move. |
| 10 | `bars_since_spike` | Bars since the last bar with a true range over 2 ATR, counted up to 500. | Spikes cluster: one is more likely soon after another. |
| 11 | `adx14` | ADX(14) on M15. | Trend strength; trending and sideways markets move differently. |
| 12 | `ema50_dist` | Distance of the close from its EMA(50), in ATR, ignoring direction. | How stretched price is from its recent average. |
| 13 | `er16` | Efficiency ratio over the last 16 bars. | Straight runs and choppy ranges behave differently next. |
| 14 | `er96` | Efficiency ratio over the last 96 bars (one day). | The same over a full day. |
| 15 | `tod_sin` | Time of day of the bar on the New York + 7 clock, as the sine of its position on a 24-hour circle. | Volatility follows the clock: market opens and data releases are at fixed times. Sine and cosine together place the time on a circle, so 23:45 sits next to 00:00. |
| 16 | `tod_cos` | The same, as the cosine. | See tod_sin. |
| 17 | `weekday` | Day of the week, Monday 0 to Friday 4. | Some days are busier than others. |
| 18 | `bars_since_break` | Bars since a gap of more than 2 hours, such as the daily pause or the weekend, counted up to 500. | The first bars after a break behave differently. |
| 19 | `tick_ratio` | Tick volume of the bar divided by its average over the last 50 bars. | Unusual activity often comes before bigger moves. |
| 20 | `h1_atr14_50` | ATR(14) divided by ATR(50) on the last closed H1 bar. | The same regime question on hourly bars. |
| 21 | `d1_atr14_50` | ATR(14) divided by ATR(50) on the last closed D1 bar. | The regime over weeks. |
| 22 | `d1_atr_m15` | Daily ATR(14) divided by the M15 ATR(14). | How big a normal day is compared to a normal 15 minutes right now. |
| 23 | `day_range` | High minus low of the current day so far (the day on the New York + 7 clock), in daily ATR. | How much of a normal day's range has already been used. |
| 24 | `prev_day_range` | High minus low of the previous day, in daily ATR. | Whether yesterday was quiet or wild. |
| 25 | `d1_range5` | Average high-minus-low of the last 5 completed days, in M15 ATR. | The weekly level of volatility, one of the three terms of the HAR model. |
| 26 | `d1_range22` | Average high-minus-low of the last 22 completed days (about a month), in M15 ATR. | The monthly level of volatility, the slowest HAR term. |
| 27 | `prof4` | How far price moved over the 4 bars after this same time of day, averaged over the last 28 calendar days (in logs, each day in its own ATR). | This market's own time-of-day pattern for the next hour, learned from its recent history. |
| 28 | `prof16` | The same for the 16 bars after this time of day. | The time-of-day pattern for the next 4 hours. |
