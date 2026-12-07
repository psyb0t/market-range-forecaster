# market-range-forecaster

A CLI-only Docker image that forecasts how far a market moves in the next hour, 4 hours and day from 15-minute bars: for each window a likely range and a limit the range stays under 9 times in 10, in ATR and in price.

The model (an ONNX file) is trained elsewhere and published on Hugging Face as `psyb0t/market-range-forecaster`; this repository holds the code that turns bars into model inputs, downloads and runs the model, checks it and retrains it, and builds the image (code only; the model is downloaded at first use).

## Architecture

- `bars.py`: loads the three CSV files (15-minute, 1-hour, daily), moves times to New York + 7 (`clock.py`), checks length, spacing and that they end together.
- `features.py`: the 28 model inputs from closed bars only.
- `hub.py`: downloads the model files from Hugging Face as plain files into the model directory at `MODEL_REVISION`, once.
- `forecast.py`: loads `model.json` and the ONNX file, runs the model, adds price distances and the weekend note.
- `check.py`: reproduces the model's stored examples (`io_examples.json`) and rebuilds inputs from the past alone (look-ahead check) on a synthetic market.
- `train.py`: retrains on your own bars with the same recipe (`model.py`, `labels.py`, `calib.py`, `har.py`) and exports through `export.py`.
- `cli.py`: the `predict`, `check` and `train` commands; the image's entry point.

Data flow: CSV files -> `bars.load_bars` / `check_bars` -> `features.build_from_frames` -> ONNX model -> forecasts.

## Stack

- Python 3.12; numpy, pandas, onnxruntime; lightgbm, scikit-learn, onnx and onnxmltools for `train`.
- uv with `uv.lock` (age gate: `exclude-newer` in `pyproject.toml`).
- Docker: `Dockerfile` (runtime image, code only, model directory `/model`), `Dockerfile.dev` (tools).
- CI: `.github/workflows/pipeline.yml` (code-workflow with lint, coverage and the security scan; the image on the default branch as `:latest` and `:sha-<commit>`; a `v*` tag promotes that image and cuts the release; badges), `docs.yml` (the documentation site), `mirror-and-archive.yml` (Codeberg and GitLab mirrors, Wayback), `issue-pull.yml`, `collaborators-only.yml`.

## Layout

- `src/market_range_forecaster/`: the package.
- `tests/`: unit tests on a synthetic market (`conftest.py` trains a small model once per session); `tests/image_smoke.py` runs a built image.
- `examples/bars/`: a synthetic set of bar files for trying the image.
- `docs/`: the documentation pages; `website/`: their Docusaurus build, published to https://psyb0t.github.io/market-range-forecaster/ by `.github/workflows/docs.yml`.

## Dev workflow

```bash
make help                     # every operation
make lint                     # ruff format check, ruff, mypy
make test-coverage            # tests, coverage threshold, coverage-percent.txt
make sec                      # bandit, writes sec.sarif
make build                    # runtime image (code only)
make test-image               # build, then run check and predict in the image; MODEL_FROM=<dir> uses a local model
make docs-build               # build the documentation site into website/build
```

All tools run in the dev image; the host needs Docker, Make and Git.

## Project-specific landmines

- The generated modules must not be edited here (`.agents/rules/generated-code.md`).
- The model pin lives only in `hub.MODEL_REVISION` (`.agents/rules/model-release.md`). Downloads need the Hugging Face repository to be public, or `HF_TOKEN` set.
- Times are server times on New York + 7. A wrong `--clock` gives wrong forecasts without any error, because the time-of-day inputs carry most of the hour and 4-hour forecast.
- lightgbm 4.7 warns that `eval_set` is deprecated in `RangeModel.fit`; it still works.

## Rules

Rules for every change: `.agents/rules/`.

| File | Read before touching |
| --- | --- |
| `generated-code.md` | `src/market_range_forecaster/` |
| `model-release.md` | `hub.py`, model updates |
| `docs.md` | `docs/`, `website/`, `README.md` |
