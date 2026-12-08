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

Put three CSV files of one market's closed bars in a directory: 15-minute, hourly and daily OHLC bars with the columns `time,open,high,low,close,tick_volume`, oldest first, with at least 3,000 15-minute bars and 1,000 of each of the others. That is all the tool needs: it computes the model's 28 inputs from these bars itself. Then run:

```bash
mkdir -p model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  -v "$PWD/bars:/bars:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 /bars/m15.csv --h1 /bars/h1.csv --d1 /bars/d1.csv --clock ny7
```

`--clock` is the clock of your bar files, your broker's server clock, not the model's: the tool moves the times to New York + 7, the clock the model was trained on, and `ny7` means they are already on it. [The clock](https://psyb0t.github.io/market-range-forecaster/input-files/#the-clock) has a table to find yours.

The first run downloads the model (about 9 MB) into `model/` as plain files; later runs use them and need no network. `--user` lets the container write there as you. Without the `model` mount it downloads again on every run.

It prints one line per forecast:

```
2026-12-02 16:30:00 (New York + 7) range4_mean=2.68 ATR (0.0020213 in price), range4_q90=4.29 ATR (0.0032407 in price), ...
```

`range4`, `range16` and `range96` are the next hour, 4 hours and day; `_mean` is the likely range and `_q90` the limit. `--json` gives one JSON object per forecast for a program to read. [Forecasts](https://psyb0t.github.io/market-range-forecaster/forecasts/) explains every field.

## Try it on the example bars

[`examples/bars/`](examples/bars) holds a synthetic set of 15-minute, hourly and daily bars (a made-up market):

```bash
mkdir -p model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  -v "$PWD/examples/bars:/bars:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 /bars/m15.csv --h1 /bars/h1.csv --d1 /bars/d1.csv
```

## Your own bars

Export three CSV files (15-minute, hourly and daily bars) of one market and pass the broker's server clock with `--clock`: a wrong clock gives wrong numbers without an error. [Input files](https://psyb0t.github.io/market-range-forecaster/input-files/) has the format, how much history, a MetaTrader 5 export script and the clock table.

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
| [Agent integrations](https://psyb0t.github.io/market-range-forecaster/agent-integrations/) | the skill for Claude Code, Codex and OpenClaw |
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
