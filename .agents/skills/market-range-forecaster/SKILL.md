---
name: market-range-forecaster
description: Forecasts how far a market will move over the next hour, 4 hours and day from 15-minute OHLC bars, with a CLI-only Docker image. For each window it returns a likely range (high minus low) and a limit the range stays under 9 times in 10, in ATR and in price, as text or JSON. Also checks the installed model and retrains it on your own bars. Use when sizing stops, targets or position size to the coming volatility, or when asked how far price is likely to move (not which direction).
homepage: https://github.com/psyb0t/market-range-forecaster
user-invocable: true
permissions:
  network: "Pulls the psyb0t/market-range-forecaster image from Docker Hub, and on first use downloads the model files (about 9 MB) from huggingface.co over HTTPS into the mounted model directory. Market data never leaves the machine."
  shell: "Runs docker run on the local host."
  filesystem: "Mounts a directory of bar CSV files into the container read-only, and a model directory the container writes the downloaded model into; train writes a model into a directory you mount."
metadata:
  { "openclaw": { "emoji": "📏", "requires": { "bins": ["docker"] } } }
---

# market-range-forecaster

A command-line Docker image that forecasts the range of the next 4, 16 and 96 fifteen-minute bars (the next hour, 4 hours and day) of one market from three CSV files of closed bars. It does not predict direction.

The image holds the code only; on first use it downloads the model from Hugging Face into the mounted `/model` directory and reuses it after that. The model card, with how it was built and tested and its scores, is on Hugging Face: [psyb0t/market-range-forecaster](https://huggingface.co/psyb0t/market-range-forecaster). For file preparation, the clock, MetaTrader export and error messages, see [references/setup.md](references/setup.md).

## Security & safety

- The image runs locally; no market data leaves the machine. The only network use is downloading the model files from huggingface.co into the mounted model directory; once they are there, `predict` and `check` also run with `--network none`.
- Mount the bars directory read-only (`:ro`) and a dedicated `model` directory for the download. `train` needs one writable output directory too; mount directories created for the task, never a home directory.
- The forecasts are volatility estimates, not trade signals or financial advice. The limit breaks about 1 time in 10 by design, more often around surprise news.

## When to use

- How far is price likely to move in the next hour, 4 hours or day, and what range is very unlikely to be exceeded.
- Placing a stop or target, or sizing a position, by the coming volatility instead of a fixed ATR multiple.
- Comparing quiet and busy periods ahead (night vs the London and New York sessions).
- Retraining the same recipe on other markets or brokers (`train`).

## When NOT to use

- Predicting direction (up or down). The model gives a range only.
- Timeframes other than 15-minute bars, or windows other than 4, 16 and 96 bars.
- Forecasts whose window runs into the weekend: the output marks them in `untested`; they were never trained or scored.
- Trading decisions on their own: the model has no entry signal and was never tested with costs.

## Inputs

Three CSV files of one market, oldest first, columns `time,open,high,low,close,tick_volume`; `time` is the bar's open in Unix seconds on the broker's server clock:

- `m15.csv`: more than 3,000 bars (about 6 weeks);
- `h1.csv`: at least 1,000 bars;
- `d1.csv`: at least 1,000 bars (3 to 4 years), all covering the same period.

Closed bars only; if the 15-minute file ends with the bar still forming, add `--drop-last`. A 15-minute file starts like this:

```csv
time,open,high,low,close,tick_volume
1577847600,1.36224,1.36249,1.36098,1.36123,255
1577848500,1.36123,1.36163,1.36075,1.36116,405
```

A complete synthetic set to test with is in the repository's [`examples/bars/`](https://github.com/psyb0t/market-range-forecaster/tree/main/examples/bars).

## Predict

```bash
mkdir -p model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  -v "$PWD/bars:/data:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 m15.csv --h1 h1.csv --d1 d1.csv --clock ny7 --json
```

The first run downloads the model into `model/` (plain files); keep that mount so later runs reuse it.

One JSON object per forecast bar (`--last N` for the last N bars, default 1):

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

How to read it:

- `range4`, `range16`, `range96`: the next hour, 4 hours and day. `time` is the forecast bar's open on New York + 7.
- `_mean`: the likely range, a middle guess. `_q90`: the limit, which the range stayed under about 90% of the time in testing.
- Values without `_price` are in ATR (the size of a normal 15-minute bar at that moment); `_price` values are the same distances in price.
- A range is high minus low in no direction: a 4-hour range of 20 pips can be 12 up and 8 down. A move from the entry in one direction is at most the whole range.

## The clock (required)

`--clock` tells the tool which server clock the bar times use; a wrong clock gives wrong numbers with no error. Pick it from the server's offset to UTC in January, mid-March (between the second and the last Sunday) and July:

| January | Mid-March | July | `--clock` |
| --- | --- | --- | --- |
| UTC+2 | UTC+3 | UTC+3 | `ny7` |
| UTC+2 | UTC+2 | UTC+3 | `eu_dst` |
| UTC+2 | UTC+2 | UTC+2 | `utc+2` |
| UTC | UTC | UTC | `utc` |

Any fixed offset is `utc+N` with whole hours. If the clock is unknown, ask the user rather than guessing.

## Check the install

```bash
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/model:/model" psyb0t/market-range-forecaster check
```

Exit 0 when the model reproduces its stored examples and the inputs pass the look-ahead test.

## Train your own

```bash
mkdir -p my-model
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD/my-bars:/data/bars:ro" \
  -v "$PWD/my-model:/data/model" \
  psyb0t/market-range-forecaster \
  train --bars bars --out model --clock ny7
```

`my-bars/` holds one directory per feed, named `<market>__<broker>`, each with `m15.csv`, `h1.csv` and `d1.csv`. Forecast with it by mounting the model and passing `--model-dir model` to `predict` (see [references/setup.md](references/setup.md#train-your-own)).

## Exit codes

`0` success, `1` `check` failed, `2` the bars or the training input are unusable, `3` the model could not be downloaded or written (the message on stderr says why).
