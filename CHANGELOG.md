# Changelog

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
