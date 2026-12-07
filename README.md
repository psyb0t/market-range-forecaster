# market-range-forecaster

[![CI](https://github.com/psyb0t/market-range-forecaster/actions/workflows/pipeline.yml/badge.svg?branch=main)](https://github.com/psyb0t/market-range-forecaster/actions/workflows/pipeline.yml)
[![coverage](https://raw.githubusercontent.com/psyb0t/market-range-forecaster/badges/coverage.svg)](https://github.com/psyb0t/market-range-forecaster/actions/workflows/pipeline.yml)
[![version](https://raw.githubusercontent.com/psyb0t/market-range-forecaster/badges/version.svg)](https://github.com/psyb0t/market-range-forecaster/releases)
[![license](https://raw.githubusercontent.com/psyb0t/market-range-forecaster/badges/license.svg)](LICENSE)
[![Docker Pulls](https://img.shields.io/docker/pulls/psyb0t/market-range-forecaster?style=flat-square)](https://hub.docker.com/r/psyb0t/market-range-forecaster)

A command-line Docker image that forecasts how far a market will move over the next hour, the next 4 hours and the next day, from 15-minute price bars. For each window it gives a likely range (high minus low) and a limit the range stays under 9 times out of 10. It does not say which direction.

The model is published on Hugging Face as [psyb0t/market-range-forecaster](https://huggingface.co/psyb0t/market-range-forecaster), with how it was built and tested and how it scored. The image holds the code only: on first use it downloads the model files from there into a directory you mount, and reuses them after that.

## Contents

- [Quick start](#quick-start)
- [Input files](#input-files)
- [The clock](#the-clock)
- [Check the install](#check-the-install)
- [Train your own](#train-your-own)
- [Use it from Python](#use-it-from-python)
- [Agent integrations](#agent-integrations)
- [Development](#development)
- [Sponsor](#sponsor)
- [License](#license)

## Quick start

Put three CSV files of closed bars in a directory (15-minute, 1-hour and daily bars of one market, oldest first) and run:

```bash
mkdir -p model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  -v "$PWD/bars:/data:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 m15.csv --h1 h1.csv --d1 d1.csv --clock utc+2
```

The first run downloads the model (about 9 MB) into `model/` as plain files; later runs use them and need no network. `--user` lets the container write there as you. Without the `model` mount it downloads again on every run.

```
2026-12-04 23:45:00 (New York + 7) range4_mean=0.96 ATR (0.00043845 in price), range4_q90=1.60 ATR (0.00073356 in price), ...
```

Add `--json` for one JSON object per forecast, for a bot to read:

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

`range4`, `range16` and `range96` are the next 4, 16 and 96 bars (hour, 4 hours, day); `_mean` is the likely range and `_q90` the limit. The values are in ATR, the size of a normal 15-minute bar at that moment, and in price. `untested` lists the windows that run into the weekend, which the model was never trained or scored on.

## Input files

Three CSV files of one market, oldest first, with the columns `time,open,high,low,close,tick_volume`. `time` is when the bar opened, in Unix seconds on the broker's server clock; `tick_volume` is the number of price updates in the bar. Rows from one set, with the same hour in all three files:

`m15.csv`, 15-minute bars (here the four bars of one hour):

```csv
time,open,high,low,close,tick_volume
1577847600,1.36224,1.36249,1.36098,1.36123,255
1577848500,1.36123,1.36163,1.36075,1.36116,405
1577849400,1.36116,1.36159,1.36071,1.36115,191
1577850300,1.36115,1.36178,1.36085,1.36147,171
```

`h1.csv`, hourly bars (the same hour: first open, highest high, lowest low, last close, summed tick volume):

```csv
time,open,high,low,close,tick_volume
1577847600,1.36224,1.36249,1.36071,1.36147,1022
```

`d1.csv`, daily bars (the day that hour belongs to):

```csv
time,open,high,low,close,tick_volume
1577836800,1.36253,1.36332,1.36035,1.36077,7228
```

Give more than 3,000 15-minute bars (about 6 weeks), 1,000 hourly bars (about 8 weeks) and 1,000 daily bars (3 to 4 years). Use closed bars only; if the 15-minute file ends with the bar still forming, add `--drop-last`. `predict` refuses files that are too short, have the wrong spacing, or do not end together.

[`examples/bars/`](examples/bars) holds a complete synthetic set (a made-up market, not real prices) with just over those minimums. Try the image on it:

```bash
mkdir -p model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  -v "$PWD/examples/bars:/data:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 m15.csv --h1 h1.csv --d1 d1.csv
```

## The clock

The model expects server times on New York time + 7 hours (a common MetaTrader broker clock, on which 8:30 New York is 15:30). Tell it which clock your bars use with `--clock`. Check your server's offset from UTC in January, between the second and the last Sunday of March, and in July:

| January | Mid-March | July | `--clock` |
| --- | --- | --- | --- |
| UTC+2 | UTC+3 | UTC+3 | `ny7` (default) |
| UTC+2 | UTC+2 | UTC+3 | `eu_dst` |
| UTC+2 | UTC+2 | UTC+2 | `utc+2` |
| UTC+3 | UTC+3 | UTC+3 | `utc+3` |
| UTC | UTC | UTC | `utc` |

A wrong clock gives wrong numbers without any error: the time of day carries most of the hour and 4-hour forecast.

## Check the install

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  psyb0t/market-range-forecaster \
  check
```

It runs the model on its stored examples and, on a synthetic market, checks that the inputs at a bar do not change when the later bars are removed. It exits non-zero if either fails.

## Train your own

```bash
mkdir -p my-model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/my-bars:/data/bars:ro" \
  -v "$PWD/my-model:/data/model" \
  psyb0t/market-range-forecaster \
  train --bars bars --out model --clock ny7
```

`my-bars/` holds one directory per feed, named `<market>__<broker>`, each with `m15.csv`, `h1.csv` and `d1.csv`. It trains the same recipe as the published model, keeps the last 12 months aside and scores them against the HAR-D benchmark, and writes the model to `my-model/`. `--user` lets it write there as you. Forecast with your model:

```bash
docker run --rm \
  -v "$PWD/bars:/data/bars:ro" \
  -v "$PWD/my-model:/data/model:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 bars/m15.csv --h1 bars/h1.csv --d1 bars/d1.csv --model-dir model
```

## Use it from Python

The package installs with pip from this repository (Python 3.12 or newer) and downloads the model from Hugging Face the same way the image does:

```bash
pip install git+https://github.com/psyb0t/market-range-forecaster
```

```python
from market_range_forecaster.bars import check_bars, load_bars
from market_range_forecaster.forecast import Model, forecast
from market_range_forecaster.hub import download_model

model = Model(download_model("model"))  # plain files in ./model, downloaded once

m15, h1, d1 = (load_bars(f, clock="ny7") for f in ("m15.csv", "h1.csv", "d1.csv"))
check_bars(m15, h1, d1)  # raises BarsError with the reason
row = forecast(model, m15, h1, d1, last=1).iloc[-1]
print("next 4 hours: likely", row["range16_mean_price"], "limit", row["range16_q90_price"])
```

`forecast` returns one row per bar with the same fields as `predict --json`.

## Agent integrations

The [market-range-forecaster skill](https://github.com/psyb0t/market-range-forecaster/tree/main/.agents/skills/market-range-forecaster) teaches agents to prepare the bar files, pick the clock, run `predict`, `check` and `train`, and read the forecasts. Claude Code:

```bash
claude plugin marketplace add psyb0t/agents
claude plugin install market-range-forecaster@psyb0t
```

Codex:

```bash
codex plugin marketplace add psyb0t/agents
codex plugin add market-range-forecaster@psyb0t
```

OpenClaw, from ClawHub:

```bash
openclaw skills install @psyb0t/market-range-forecaster
```

## Development

Everything runs in Docker; the host needs Docker, Make and Git.

```bash
make help            # every operation
make lint            # ruff and mypy
make test-coverage   # tests with the coverage threshold
make build           # the image, model from Hugging Face
make test-image      # build, then run check and predict in the image
```

Layout: `src/market_range_forecaster/` (the package; the model's input, label and training code is generated from the code the published model was trained with), `tests/`.

## Sponsor

[Sponsor on GitHub](https://github.com/sponsors/psyb0t)

<a href="https://www.buymeacoffee.com/psyb0t"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-blue.png" alt="Buy Me a Coffee" height="60" width="217"></a>

## License

WTFPL, see [LICENSE](LICENSE). Changes: [CHANGELOG.md](CHANGELOG.md).
