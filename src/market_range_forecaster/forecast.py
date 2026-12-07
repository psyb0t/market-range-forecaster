"""Running the model on bars."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
import pandas as pd

from .bars import untested_windows
from .features import FEATURES, WARMUP_M15, build_from_frames


class MissingInputsError(ValueError):
    """The bar to forecast is missing inputs."""


class Model:
    """The ONNX model and its model.json, from a model directory."""

    def __init__(self, model_dir: str | Path):
        self.dir = Path(model_dir)
        self.meta = json.loads((self.dir / "model.json").read_text())
        if self.meta["features"] != FEATURES:
            raise ValueError(f"{self.dir}: model.json lists other inputs than this version of the code computes")
        self.session = ort.InferenceSession(str(self.dir / self.meta["onnx"]))
        self.output = self.meta["output"]["name"]
        self.columns = self.meta["output"]["columns"]

    def run(self, x: np.ndarray) -> np.ndarray:
        return self.session.run([self.output], {"features": x.astype(np.float32)})[0]


def forecast(model: Model, m15: pd.DataFrame, h1: pd.DataFrame, d1: pd.DataFrame, last: int = 1) -> pd.DataFrame:
    """Forecasts for the last `last` closed M15 bars: one row per bar with the six outputs in ATR, the ATR, the
    same six in price, and the windows that run into the weekend."""
    feats = build_from_frames(m15, h1, d1).iloc[WARMUP_M15:].tail(last)
    newest = feats.iloc[-1]
    missing = [f for f in FEATURES if pd.isna(newest[f])]
    if missing:
        raise MissingInputsError(f"the last bar is missing inputs {missing}: give more history or check the bars")
    feats = feats.dropna(subset=FEATURES)
    out = pd.DataFrame(model.run(feats[FEATURES].to_numpy()), columns=model.columns, index=feats.index)
    out.insert(0, "time", feats["server_time"].to_numpy())
    out["atr"] = feats["_atr14"].to_numpy()
    for c in model.columns:
        out[f"{c}_price"] = out[c] * out["atr"]
    out["untested"] = [",".join(untested_windows(int(t))) for t in out["time"]]
    return out.reset_index(drop=True)
