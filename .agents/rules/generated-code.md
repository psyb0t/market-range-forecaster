# Generated modules

- **GEN1**: `calib.py`, `clock.py`, `export.py`, `features.py`, `har.py`, `labels.py` and `model.py` in `src/market_range_forecaster/` start with the header "Generated from the training code the published model was trained with. Do not edit by hand." They are the exact code the published model was trained with. Do not edit them here: change the training code, regenerate them, then run `make format`.
- **GEN2**: Everything else in `src/market_range_forecaster/` (`bars.py`, `forecast.py`, `check.py`, `train.py`, `cli.py`) is written here and may use the generated modules but must not copy logic out of them.
- **GEN3**: `features.FEATURES` must equal the `features` list in the model's `model.json`; `forecast.Model` refuses a model whose inputs differ. A change to the inputs needs a retrained model.
