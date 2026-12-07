from market_range_forecaster.check import LOOKAHEAD_TOLERANCE, examples_difference, lookahead_difference
from market_range_forecaster.forecast import Model


def test_inputs_look_only_at_the_past():
    assert lookahead_difference() <= LOOKAHEAD_TOLERANCE


def test_trained_model_reproduces_its_examples(trained):
    diff, rows = examples_difference(Model(trained[0]))
    assert diff < 1e-5
    assert len(rows) == 6 and len(rows[0]["range_atr"]) == 6
