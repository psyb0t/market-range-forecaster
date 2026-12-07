# Generated from the training code the published model was trained with. Do not edit by hand.
"""ONNX export: the six fits merged into one graph that returns ranges in ATR. Each fit picks its
inputs and, if it has one, computes its HAR line in the graph before its trees. The tree
operators are ai.onnx.ml 1; the HAR line needs ai.onnx 13.

The same code the published model was trained with.
"""

from __future__ import annotations

import numpy as np
import onnx
import onnxmltools
from onnx import TensorProto, compose, helper, numpy_helper
from onnxmltools.convert.common.data_types import FloatTensorType

from . import model as recipe
from .features import FEATURES

RANGE_ORDER = ["range4_mean", "range4_q90", "range16_mean", "range16_q90", "range96_mean", "range96_q90"]


OPSET = 15


def _convert(model, n: int) -> onnx.ModelProto:
    return onnxmltools.convert_lightgbm(
        model, initial_types=[("features", FloatTensorType([None, n]))], target_opset=OPSET
    )


BASE_OPSET = 13


def _base_nodes(i: int, base, nodes: list, inits: list) -> str:
    """The pooled HAR line in the graph: logs of the clipped base inputs, the profile with missing values
    filled, times the coefficients, plus the intercept. Returns the name of its [n, 1] output."""
    p = f"m{i}_base_"
    inits.extend(
        [
            numpy_helper.from_array(np.array(base.inputs, np.int64), p + "idx"),
            numpy_helper.from_array(np.array([base.profile], np.int64), p + "pidx"),
            numpy_helper.from_array(np.array(recipe.BASE_CLIP, np.float32), p + "clip"),
            numpy_helper.from_array(np.array([[base.fill]], np.float32), p + "fill"),
            numpy_helper.from_array(base.coef.reshape(-1, 1).astype(np.float32), p + "coef"),
            numpy_helper.from_array(np.array([base.intercept], np.float32), p + "intercept"),
        ]
    )
    nodes.extend(
        [
            helper.make_node("Gather", ["features", p + "idx"], [p + "x"], axis=1),
            helper.make_node("Clip", [p + "x", p + "clip"], [p + "xc"]),
            helper.make_node("Log", [p + "xc"], [p + "logx"]),
            helper.make_node("Gather", ["features", p + "pidx"], [p + "prof"], axis=1),
            helper.make_node("IsNaN", [p + "prof"], [p + "nan"]),
            helper.make_node("Where", [p + "nan", p + "fill", p + "prof"], [p + "proff"]),
            helper.make_node("Concat", [p + "logx", p + "proff"], [p + "row"], axis=1),
            helper.make_node("MatMul", [p + "row", p + "coef"], [p + "dot"]),
            helper.make_node("Add", [p + "dot", p + "intercept"], [p + "out"]),
        ]
    )
    return p + "out"


def merge_ranges(models: dict) -> onnx.ModelProto:
    """Six RangeModels side by side: each picks its inputs, adds its HAR base if it has one, then the limit
    shifts and exp."""
    n = len(FEATURES)
    nodes: list = []
    inits: list = []
    opsets: dict[str, int] = {}
    outs = []
    for i, task in enumerate(RANGE_ORDER):
        rm = models[task]
        m = compose.add_prefix(_convert(rm.lgbm, len(rm.index)), prefix=f"m{i}_")
        g = m.graph
        if rm.index == list(range(n)):
            nodes.append(helper.make_node("Identity", ["features"], [g.input[0].name]))
        else:
            inits.append(numpy_helper.from_array(np.array(rm.index, np.int64), f"m{i}_cols"))
            nodes.append(helper.make_node("Gather", ["features", f"m{i}_cols"], [g.input[0].name], axis=1))
        nodes.extend(g.node)
        inits.extend(g.initializer)
        out = g.output[0].name
        if rm.base is not None:
            nodes.append(helper.make_node("Add", [out, _base_nodes(i, rm.base, nodes, inits)], [f"m{i}_with_base"]))
            out = f"m{i}_with_base"
            opsets[""] = max(opsets.get("", 0), BASE_OPSET)
        outs.append(out)
        for o in m.opset_import:
            opsets[o.domain] = max(opsets.get(o.domain, 0), o.version)
    nodes.append(helper.make_node("Concat", outs, ["log_range_raw"], axis=1))
    offsets = np.array([[getattr(models[t], "limit_offset", 0.0) for t in RANGE_ORDER]], dtype=np.float32)
    inits.append(numpy_helper.from_array(offsets, "limit_offsets"))
    nodes.append(helper.make_node("Add", ["log_range_raw", "limit_offsets"], ["log_range"]))
    nodes.append(helper.make_node("Exp", ["log_range"], ["range_atr"]))
    graph = helper.make_graph(
        nodes,
        "market_range_forecaster",
        [helper.make_tensor_value_info("features", TensorProto.FLOAT, [None, n])],
        [helper.make_tensor_value_info("range_atr", TensorProto.FLOAT, [None, len(RANGE_ORDER)])],
        initializer=inits,
    )
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid(d, v) for d, v in opsets.items()])
    model.ir_version = 8
    onnx.checker.check_model(model)
    return model
