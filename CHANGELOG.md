# Changelog

## v0.1.8 (2026-12-08)

- On a server clock 2 hours or more from New York + 7 (`utc`, most fixed offsets and the new regional clocks), `predict` and `train` build the daily bars from the hourly file, cut at New York + 7's midnight, and no longer read `d1.csv`. A broker's own daily bars on those clocks cover a different 24 hours than the model learned, and FX gets a short extra bar every Sunday evening, which pulled the daily inputs down. The hourly file then needs about 1,000 days of bars; a shorter one stops with a message saying so.
- `--clock` takes `uk` (London time), `us_eastern` (New York time) and `sydney` (Sydney time).
- Python: `bars.load_frames` reads the three files with the daily rebuild; `needs_daily_rebuild` and `daily_from_hourly` are the pieces it uses.

## v0.1.7 (2026-12-08)

- Documentation: every `docker run` example mounts your bars at `/bars` and a model you trained at `/my-model`, and passes those absolute paths (`--m15 /bars/m15.csv`, `train --bars /bars --out /my-model`, `--model-dir /my-model`), instead of paths relative to the container's working directory.

## v0.1.6 (2026-12-08)

- Documentation: the README quick start and the documentation home page say what the three bar files hold (OHLC bars with tick volume) and that the tool computes the model's inputs from them itself.

## v0.1.5 (2026-12-07)

- Documentation: running the ONNX file directly or porting the inputs to another language now says that bar times must be converted to New York + 7, the clock the model was trained on, and the daily bars cut on it; a wrong clock gives wrong forecasts with no error. The Python examples pass the clock to `load_bars` and link to the clock table.
- Documentation: the `predict` and `train` examples say that `--clock` is the clock of your bar files, not the model's, and link to the clock table.

## v0.1.4 (2026-12-07)

- The weekend note follows when the market trades on a normal Friday, learned from your bars, so markets that close early on Friday get their last windows marked; a window ending exactly at the close is now marked too.
- Clear errors instead of Python tracebacks for a missing or unreadable bar file, a read-only or unwritable model or output directory, a model made with another version of the code, `--last` below 1, and `check` on a model without stored examples.
- `train` checks that it can write its output directory before training, and writes `io_examples.json` so `check --model-dir` works on your own model. In Python, `download_model` never overwrites a model you trained.
- The image's `/model` directory is writable by any user, so a run with `--user` and no model mount works (it downloads the model every time).
- `examples/bars/d1.csv` no longer ends with a day still forming.
- Documentation: troubleshooting lists every error message of `predict`, `check` and `train`; the forecasts page shows the text output and when the windows start; examples use a mid-week bar; corrections across the pages and the agent skill.

## v0.1.3 (2026-12-07)

- Added the documentation site at https://psyb0t.github.io/market-range-forecaster/: getting started, input files with a MetaTrader 5 export script, forecasts, command line, Python API, training, how it works, the 28 model inputs, troubleshooting, agent integrations and development.
- The README keeps the quick start and links to the site for the details.
- Release builds now publish the coverage badge from the build they promote.

## v0.1.2 (2026-12-07)

- Added `examples/bars/`, a synthetic set of 15-minute, hourly and daily bars to try `predict` on, and example rows of all three files in the README and the agent skill.
- Added a Contents list to the README.

## v0.1.1 (2026-12-07)

- Added sponsorship links: GitHub Sponsors and Buy Me a Coffee in the README, and the repository's funding file.

## v0.1.0 (2026-12-07)

- First version: a CLI-only Docker image that forecasts the range of the next hour, 4 hours and day from 15-minute bars (`predict`), checks the installed model and its inputs (`check`), and trains a model on your own bars (`train`). The image holds the code only and downloads the model from Hugging Face as plain files into a mounted directory on first use. The package also installs with pip from GitHub for use in Python code. An agent skill (`.agents/skills/market-range-forecaster`) teaches Claude Code, Codex and OpenClaw to use it.
