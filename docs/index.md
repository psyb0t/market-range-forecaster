---
title: "Home"
description: "market-range-forecaster forecasts how far a market moves in the next hour, 4 hours and day from 15-minute bars: a likely range and a 90% limit."
nav_order: 1
---

# market-range-forecaster

market-range-forecaster forecasts how far a market will move over the next hour, the next 4 hours and the next day, from 15-minute price bars. For each window it gives a likely range (high minus low) and a limit set so the range stays under it 9 times out of 10, in price and in ATR. It does not say which direction.

You give it three CSV files of one market's OHLC bars (15-minute, hourly and daily); it computes the model's inputs from them itself.

It ships as a command-line Docker image. The model, an ONNX file, is published on [Hugging Face](https://huggingface.co/psyb0t/market-range-forecaster) with how it was built and tested and how it scored; the image downloads it on first use.

```bash
mkdir -p model
docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "$PWD/model:/model" \
  -v "$PWD/bars:/bars:ro" \
  psyb0t/market-range-forecaster \
  predict --m15 /bars/m15.csv --h1 /bars/h1.csv --d1 /bars/d1.csv --clock ny7
```

`--clock` is the clock of your bar files, your broker's server clock, not the model's: the tool moves the times to New York + 7, the clock the model was trained on, and `ny7` means they are already on it. [The clock](input-files.md#the-clock) has a table to find yours.

| You want to | Read |
| --- | --- |
| run it for the first time | [Getting started](getting-started.md) |
| prepare the bar files and set the clock | [Input files](input-files.md) |
| understand what it prints | [Forecasts](forecasts.md) |
| see every command and option | [Command line](command-line.md) |
| use it from Python | [Python](python.md) |
| train a model on your own bars | [Training](training.md) |
| know how the model works | [How it works](how-it-works.md) |
| see the scores and the weak spots | [model card](https://huggingface.co/psyb0t/market-range-forecaster) |
| see what the model reads | [Model inputs](inputs.md) |
| fix an error | [Troubleshooting](troubleshooting.md) |
| let an AI agent use it | [Agent integrations](agent-integrations.md) |
| change the code | [Development](development.md) |
