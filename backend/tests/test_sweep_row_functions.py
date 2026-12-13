"""SX4: the new row functions of the one whitelist - angles, units, several columns at once."""
import math

import numpy as np
import pandas as pd
import pytest

from svcore.sweep.derived import DerivedError, row_formula

DF = pd.DataFrame({"a": [0.0, 90.0, 190.0, np.nan], "b": [3.0, 1.0, -350.0, 2.0], "c": [4.0, 2.0, 0.0, 1.0],
                   "name": ["x", "y", "z", "w"]})


def f(expr):
    return row_formula(DF, expr)


def test_angles():
    assert np.allclose(f("deg2rad(a)")[:3], [0, math.pi / 2, 190 * math.pi / 180])
    assert np.allclose(f("rad2deg(deg2rad(a))")[:3], [0, 90, 190])
    assert np.allclose(f("wrap180(a)")[:3], [0, 90, -170]) and np.allclose(f("wrap180(b)")[2], 10)
    assert np.allclose(f("wrappi(deg2rad(a))")[2], np.deg2rad(-170))
    assert np.isnan(f("deg2rad(a)")[3]) and np.isnan(f("wrap180(a)")[3])


def test_several_columns():
    assert np.allclose(f("mean(b, c)"), [3.5, 1.5, -175, 1.5])
    assert np.allclose(f("mean(a, b, c)")[:3], [7 / 3, 31, -160 / 3]) and np.isnan(f("mean(a, b)")[3])   # missing: missing
    assert np.allclose(f("sum(b, c)"), [7, 3, -350, 3])
    assert np.allclose(f("min(a, b, c)"), [0, 1, -350, 1])        # min / max skip a missing value
    assert np.allclose(f("max(a, b, c)"), [4, 90, 190, 2])
    assert np.allclose(f("hypot(b, c)"), [5, math.sqrt(5), 350, math.sqrt(5)])
    assert np.allclose(f("pow(c, 2)"), [16, 4, 0, 1])


def test_text_and_arity_say_what_to_do():
    with pytest.raises(DerivedError, match="numbers, not text"):
        f("mean(a, name)")
    with pytest.raises(DerivedError, match="two or more"):
        f("min(a)")
