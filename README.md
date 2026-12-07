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
- [Try it on the example bars](#try-it-on-the-example-bars)
- [Your own bars](#your-own-bars)
- [Documentation](#documentation)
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

`range4`, `range16` and `range96` are the next 4, 16 and 96 bars (hour, 4 hours, day); `_mean` is the likely range and `_q90` the limit. The values are in the 15-minute ATR(14) and in price. `untested` lists the windows that run into the weekend, which the model was never trained or scored on.

## Try it on the example bars

[`examples/bars/`](examples/bars) holds a synthetic set of 15-minute, hourly and daily bars (a made-up market):

```bash
mkdir -p model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  -v "$PWD/examples/bars:/data:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 m15.csv --h1 h1.csv --d1 d1.csv
```

## Your own bars

Three CSV files of one market with the columns `time,open,high,low,close,tick_volume`, `time` in Unix seconds on the broker's server clock: more than 3,000 15-minute bars, 1,000 hourly and 1,000 daily. Set `--clock` to your server's clock (`ny7`, `eu_dst`, `utc`, `utc+2`, ...): a wrong clock gives wrong numbers without an error. [Input files](https://psyb0t.github.io/market-range-forecaster/input-files/) has an example of each file, a MetaTrader 5 export script and the clock table.

## Documentation

The full documentation is at **[psyb0t.github.io/market-range-forecaster](https://psyb0t.github.io/market-range-forecaster/)**:

| Page | What it covers |
| --- | --- |
| [Getting started](https://psyb0t.github.io/market-range-forecaster/getting-started/) | first forecast, keeping the model, checking the install |
| [Input files](https://psyb0t.github.io/market-range-forecaster/input-files/) | the three files, history, MetaTrader 5 export, the clock |
| [Forecasts](https://psyb0t.github.io/market-range-forecaster/forecasts/) | every output field, how to read it, stops and targets |
| [Command line](https://psyb0t.github.io/market-range-forecaster/command-line/) | `predict`, `check`, `train`, options, exit codes |
| [Python](https://psyb0t.github.io/market-range-forecaster/python/) | `pip install`, the API, running the ONNX file directly |
| [Training](https://psyb0t.github.io/market-range-forecaster/training/) | training on your own bars |
| [How it works](https://psyb0t.github.io/market-range-forecaster/how-it-works/) | the model, the data, the results |
| [Model inputs](https://psyb0t.github.io/market-range-forecaster/inputs/) | the 28 inputs |
| [Troubleshooting](https://psyb0t.github.io/market-range-forecaster/troubleshooting/) | every error message |
| [Development](https://psyb0t.github.io/market-range-forecaster/development/) | layout, Make targets, releases |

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

Everything runs in Docker through Make: `make help` lists the operations, `make lint` and `make test` check a change. [Development](https://psyb0t.github.io/market-range-forecaster/development/) has the layout, the generated modules and the release pipeline.

## Sponsor

[Sponsor on GitHub](https://github.com/sponsors/psyb0t)

<a href="https://www.buymeacoffee.com/psyb0t"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-blue.png" alt="Buy Me a Coffee" height="60" width="217"></a>

## License

WTFPL, see [LICENSE](LICENSE). Changes: [CHANGELOG.md](CHANGELOG.md).
