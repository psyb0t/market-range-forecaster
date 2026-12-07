# Model download

- **MOD1**: The code downloads the model from Hugging Face at `hub.MODEL_REVISION` in `src/market_range_forecaster/hub.py`. That line is the only place the pin lives; every release pins a commit hash, never a branch.
- **MOD2**: A model update changes `MODEL_REVISION`, and `make test-image` must pass against it (`check` reproduces `io_examples.json` and finds no look-ahead; `predict` runs on mounted bars; the second run does not download again).
- **MOD3**: `make test-image MODEL_FROM=<model directory>` tests a model that is not on Hugging Face yet. The image never contains a model.
