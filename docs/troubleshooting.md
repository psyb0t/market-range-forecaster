---
title: "Troubleshooting"
description: "Every error message the forecaster prints, for predict, check and train, what causes it and how to fix it, and what each exit code means."
nav_order: 10
---

# Troubleshooting

Every error goes to stderr with the reason, and the command exits with a code that says what kind of problem it was.

## Exit codes

| Exit code | Meaning |
| --- | --- |
| `0` | success |
| `1` | `check` failed: the model did not reproduce its stored examples, or the inputs changed when later bars were removed |
| `2` | the bars, the model directory, the training input or the output directory cannot be used |
| `3` | the model could not be downloaded or written |

Any other failure is a bug and ends with a Python traceback; please open an issue with it.

## Error messages

`predict` and `check`:

| Message | Cause |
| --- | --- |
| `<file>: no such file` | the path after `--m15`, `--h1` or `--d1` does not exist inside the mounted directory |
| `<file>: not a readable CSV file (...)` | an empty or broken file |
| `<file>: missing columns [...]` | the CSV lacks one of the six columns |
| `<file>: time must be Unix seconds (a whole number), not ...` | dates as text instead of Unix seconds |
| `unknown clock '...': use ny7, eu_dst, uk, us_eastern, sydney, utc or utc+N with whole hours` | bad `--clock` value (lowercase only) |
| `H1: ... bars give ... days; on clock '...' the daily bars are rebuilt from H1 bars, ...` | the clock is 2 hours or more from New York + 7, so the daily bars come from `h1.csv`: export about 1,000 days of hourly bars ([the clock](input-files.md#the-clock)) |
| `M15: 2000 bars given, at least 3001 needed` (or H1, D1) | not enough history |
| `D1: bars are usually 900 seconds apart, expected 86400: wrong file, timeframe or time unit?` | the files are swapped |
| `M15: tick_volume is zero on the last 50 bars; the model needs the tick count` | the export dropped tick volume |
| `H1 ends at ... but N M15 bars come after its last bar closed: refresh it, it must cover the same period` | the hourly or daily file is stale |
| `the last bar is missing inputs [...]: give more history or check the bars` | a gap or a bad bar near the end |
| `.../io_examples.json: no stored examples to check the model against` | `check` on a model directory without stored examples |
| `... model.json lists other inputs than this version of the code computes; use a model made with this version` | a model trained with another version of the code |
| `argument --last: must be 1 or more, not 0` | `--last` below 1 |
| `cannot download https://huggingface.co/...: ...` | no network, or Hugging Face unreachable |
| `cannot write ...: mount a writable directory for the model (in Docker, add --user ...)` | the model directory is not writable |
| `... holds a model you trained (model.json without .revision); download the published model into another directory` | Python `download_model` pointed at a self-trained model |

`train`:

| Message | Cause |
| --- | --- |
| `<dir>: no feed directories (<market>__<broker>/ with m15.csv, h1.csv, d1.csv)` | `--bars` has no feed subdirectories |
| any of the bar messages above, for one feed's files | a feed's files cannot be used |
| `no rows before the last 12 months: give more history` | every feed needs 1,000 daily bars before its first row and more than a year of 15-minute bars |
| `cannot write ...: in Docker, run with --user "$(id -u):$(id -g)" and a writable mount` | the output directory is not writable (or mounted read-only); checked before training starts |
| `the ONNX file does not match LightGBM (difference ...)` | the exported file gives other numbers than the trees; please open an issue |

## The numbers look wrong but there is no error

- **Wrong clock.** The time-of-day inputs carry most of the hour and 4-hour forecasts, so bars on another clock than `--clock` says give wrong numbers without any error. See [the clock](input-files.md#the-clock).
- **Daily bars on another day.** A daily file made on a different clock's day covers different 24 hours than the model learned from. See [the clock](input-files.md#the-clock).
- **A forecast marked `untested`.** Its window runs into the weekend; the model was never trained or scored on such windows. See [Forecasts](forecasts.md#what-you-get-back).
