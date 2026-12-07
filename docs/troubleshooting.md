---
title: "Troubleshooting"
description: "Every error message the forecaster prints, what causes it and how to fix it, and what each exit code means."
nav_order: 10
---

# Troubleshooting

Every error goes to stderr with the reason, and the command exits with a code that says what kind of problem it was.

## Exit codes

| Exit code | Meaning |
| --- | --- |
| `0` | success |
| `1` | `check` failed |
| `2` | the bars, or the training input, cannot be used |
| `3` | the model could not be downloaded or written |

## Error messages

| Message | Cause |
| --- | --- |
| `<file>: missing columns [...]` | the CSV lacks one of the six columns |
| `<file>: time must be Unix seconds (a whole number), not ...` | dates as text instead of Unix seconds |
| `unknown clock '...': use ny7, eu_dst, utc or utc+N with whole hours` | bad `--clock` value |
| `M15: 2000 bars given, at least 3001 needed` (or H1, D1) | not enough history |
| `D1: bars are usually 900 seconds apart, expected 86400: wrong file, timeframe or time unit?` | the files are swapped |
| `M15: tick_volume is zero on the last 50 bars; the model needs the tick count` | the export dropped tick volume |
| `H1 ends at ... but N M15 bars come after its last bar closed: refresh it, it must cover the same period` | the hourly or daily file is stale |
| `the last bar is missing inputs [...]: give more history or check the bars` | a gap or a bad bar near the end |
| `cannot download https://huggingface.co/...: ...` | no network, or Hugging Face unreachable |
| `cannot write ...: mount a writable directory for the model (in Docker, add --user ...)` | the model directory is not writable |

## The numbers look wrong but there is no error

- **Wrong clock.** The time-of-day inputs carry most of the hour and 4-hour forecasts, so bars on another clock than `--clock` says give wrong numbers without any error. See [the clock](input-files.md#the-clock).
- **Daily bars on another day.** A daily file made on a different clock's day covers different 24 hours than the model learned from. See [the clock](input-files.md#the-clock).
- **A forecast marked `untested`.** Its window runs into the weekend; the model was never trained or scored on such windows. See [Forecasts](forecasts.md#what-you-get-back).
