---
title: "Command line"
description: "Every market-range-forecaster command and option: predict, check and train, the model directory, the environment variables and the exit codes."
nav_order: 5
---

# Command line

The image's entry point is the `market-range-forecaster` command, with three subcommands: `predict`, `check` and `train`. `market-range-forecaster --version` prints the version; `--help` on any subcommand prints its options.

## predict

```bash
mkdir -p model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  -v "$PWD/bars:/bars:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 /bars/m15.csv --h1 /bars/h1.csv --d1 /bars/d1.csv --clock ny7
```

| Option | Meaning |
| --- | --- |
| `--m15`, `--h1`, `--d1` | the three files, as paths inside the container: `/bars/...` when your bars directory is mounted at `/bars` |
| `--clock` | the bars' server clock, see [the clock](input-files.md#the-clock) (default `ny7`); 2 hours or more from New York + 7, the daily bars are built from `--h1` and `--d1` is not read |
| `--last N` | forecast the last N closed bars instead of only the last one (N is 1 or more; bars older than the newest that lack an input are skipped, so fewer rows can come back) |
| `--drop-last` | the 15-minute file ends with the bar still forming |
| `--json` | one JSON object per forecast instead of a text line |
| `--model-dir` | another model directory inside the container, for example one you trained and mounted at `/my-model` |

## check

```bash
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  psyb0t/market-range-forecaster \
  check
```

It runs the model on its six stored examples and compares the outputs, then builds the inputs of a synthetic market twice (with and without the later bars) and requires identical values, so the inputs look only at the past. It exits non-zero if either fails.

| Option | Meaning |
| --- | --- |
| `--model-dir` | another model directory, for example one you trained (it has to hold `io_examples.json`) |

## train

Trains a model on your own bars with the same recipe as the published one. [Training](training.md) has the details.

| Option | Meaning |
| --- | --- |
| `--bars` | a directory with one subdirectory per feed, `<market>__<broker>/` holding `m15.csv`, `h1.csv` and `d1.csv` |
| `--out` | the directory to write the model to |
| `--clock` | the bars' server clock, one rule for every feed (default `ny7`) |

## The model directory

The image holds the code only. On first use it downloads `model.json`, `io_examples.json` and the ONNX file from [Hugging Face](https://huggingface.co/psyb0t/market-range-forecaster) into `/model`, as plain files, with a `.revision` file naming the model version. Mount a directory there and later runs reuse the files and need no network. Without the mount, every run downloads again.

- `--user "$(id -u):$(id -g)"` lets the container write into the mounted directory as you.
- A new release of the code can pin a new model version; the directory then gets the new files on the next run.
- A directory that holds `model.json` but no `.revision` (a model you trained) is used as it is and never overwritten.

## Environment variables

| Variable | Meaning |
| --- | --- |
| `MARKET_RANGE_FORECASTER_MODEL_DIR` | the default model directory (`/model` in the image) |
| `HF_TOKEN` | a Hugging Face token, sent with the model download when set; not needed for the public model |

## Exit codes

`0` success, `1` `check` failed, `2` the bars, the model directory, the training input or the output directory cannot be used, `3` the model could not be downloaded or written. [Troubleshooting](troubleshooting.md) lists every message.
