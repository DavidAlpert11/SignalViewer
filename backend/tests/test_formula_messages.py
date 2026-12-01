"""RV11 (review B8): a formula's syntax error at its real place, an unknown function named with the closest one."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore.formula import FormulaError, parse, syntax_message_for  # noqa: E402


def _msg(expr):
    with pytest.raises(FormulaError) as e:
        parse(expr, 1)
    return str(e.value)


def test_a_formula_that_ends_too_early_says_so():
    assert "ends too early" in _msg("v0 +") and "'v0 +'" in _msg("v0 +")
    assert "ends too early" in _msg("sqrt(v0")
    assert "position 0" not in _msg("v0 **")


def test_a_syntax_error_in_the_middle_gives_its_character():
    m = _msg("v0 + )")
    assert "character 6" in m and "'v0 + )'" in m


def test_an_unknown_function_is_named_with_the_closest():
    assert _msg("sqrtt(v0)") == "Unknown function: sqrtt() - did you mean sqrt()?"
    assert _msg("zzzq(v0)").startswith("Unknown function: zzzq().")


def test_the_message_points_into_the_text_as_typed():
    assert "'{ATT.Roll} +'" in syntax_message_for("{ATT.Roll} +")
    assert "character 14" in syntax_message_for("{ATT.Roll} + )")
    assert syntax_message_for("2 ^ {A}") is None


def test_an_empty_or_single_sample_signal_is_said():
    """AUTO-6: an empty signal was an IndexError; a single sample said "do not overlap"."""
    import numpy as np
    from svcore.analysis import align_to
    from svcore.formula import FormulaError, evaluate
    al = lambda t, ts, ys: align_to(t, ts, ys, "linear")      # noqa: E731
    t = np.arange(5.0)
    with pytest.raises(FormulaError, match="no samples"):
        evaluate("v0 + v1", [(t, t), (np.array([]), np.array([]))], al)
    with pytest.raises(FormulaError, match="single sample"):
        evaluate("v0 + v1", [(t, t), (np.array([2.0]), np.array([1.0]))], al)
    tt, y = evaluate("v0 + v1", [(t, t), (np.array([2.0]), np.array([1.0]))], al, holds=[False, True])   # a state: held
    assert list(tt) == [2.0, 3.0, 4.0] and list(y) == [3.0, 4.0, 5.0]


def test_glance_max_time_is_where_the_finite_max_is():
    import numpy as np
    from svcore.windowstats import glance_value
    t = np.arange(5.0)
    assert glance_value(t, np.array([1, 3, np.inf, 2, 1.0]), "max") == {"value": 3.0, "t": 1.0}
    assert glance_value(t, np.array([1, -np.inf, 0, 2, 1.0]), "min") == {"value": 0.0, "t": 2.0}
