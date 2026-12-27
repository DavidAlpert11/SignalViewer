"""The largest value so far (svcore/operations/cummax.py)."""
import numpy as np

from svcore.analysis import compute
from svcore.derived_units import infer_unit


def test_the_largest_so_far_with_a_missing_sample():
    y = np.array([1, 3, 2, np.nan, 2.5, 7, 0])
    t, r = compute("cummax", [(np.arange(7.0), y)], {})
    assert np.array_equal(r, [1, 3, 3, np.nan, 3, 7, 7], equal_nan=True)
    assert infer_unit("cummax", {}, ["m/s"]) == "m/s"
