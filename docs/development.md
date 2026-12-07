---
title: "Development"
description: "Change and release market-range-forecaster: repository layout, Make targets, tests, generated modules, the model pin, the documentation site and the release pipeline."
nav_order: 12
---

# Development

Everything runs in Docker through Make; the host needs Docker, Make and Git. `make help` lists every operation.

## Layout

| Path | Content |
| --- | --- |
| [`src/market_range_forecaster/`](https://github.com/psyb0t/market-range-forecaster/tree/main/src/market_range_forecaster) | the package: CLI, bar loading, model download, forecasting, checks, training |
| [`tests/`](https://github.com/psyb0t/market-range-forecaster/tree/main/tests) | unit tests on a synthetic market; `image_smoke.py` runs a built image |
| [`examples/bars/`](https://github.com/psyb0t/market-range-forecaster/tree/main/examples/bars) | a synthetic set of bar files |
| [`docs/`](https://github.com/psyb0t/market-range-forecaster/tree/main/docs) | these pages |
| [`website/`](https://github.com/psyb0t/market-range-forecaster/tree/main/website) | the Docusaurus build of these pages |
| [`.agents/`](https://github.com/psyb0t/market-range-forecaster/tree/main/.agents) | the agent skill, plugin manifests and contributor rules |
| `Dockerfile`, `Dockerfile.dev` | the runtime image (code only) and the image with the development tools |

## Commands

```bash
make lint            # ruff format check, ruff, mypy
make test            # unit tests
make test-coverage   # tests with the coverage threshold, writes coverage-percent.txt
make sec             # bandit, writes sec.sarif
make build           # the runtime image
make test-image      # build, then run check and predict in the image
make docs-build      # build this site into website/build
make dep             # refresh uv.lock
make docs-lock       # refresh website/pnpm-lock.yaml
```

`make test-image MODEL_FROM=<model directory>` tests the image against a local model directory instead of downloading the published one.

## Generated modules

`calib.py`, `clock.py`, `export.py`, `features.py`, `har.py`, `labels.py` and `model.py` are generated from the code the published model was trained with and carry a header saying so. Do not edit them here: a change to the inputs, labels or recipe needs a retrained model. After regenerating them, run `make format`. [`docs/inputs.md`](inputs.md) is generated the same way.

## The model pin

`MODEL_REVISION` in [`hub.py`](https://github.com/psyb0t/market-range-forecaster/blob/main/src/market_range_forecaster/hub.py) is the Hugging Face commit the code downloads. It is the only place the pin lives. A model update changes it, and `make test-image` must pass against it.

## Dependencies

Python dependencies are locked in `uv.lock` with a release-age gate (`exclude-newer` in `pyproject.toml`); the documentation site's in `website/pnpm-lock.yaml` with `minimumReleaseAge`. Base images are pinned by digest.

## Releases

A push to `main` runs lint, the tests with coverage and the security scan, then builds and pushes the image as `:latest` and `:sha-<commit>`. A `v*` tag promotes that image to the release tag, cuts the GitHub release and publishes the skill to ClawHub. The documentation site builds on every push and pull request and deploys from `main`.
