"""One value is written one way: in a sentence, on the page (frontend/src/sweeps/scales.test.ts has the same cases) and in the report's tables. 18.715 was 18.71
in the headline and 18.72 in the list beside it; 4682.5 was 4683 on the screen and 4682 in the report."""
import random

import numpy as np
import pytest

from app.reportparts_base import fmt_column
from svcore.sweep.numbers import fixed, number

WRITTEN = [(18.715, "18.72"), (4682.5, "4683"), (2.5, "2.5"), (0.12345, "0.1235"), (-18.715, "-18.72"), (18.7149, "18.71"), (28583.4, "28583"), (1234567.5, "1234568"), (4.565, "4.565"), (1.0005, "1.001"), (99995, "99995"), (9.9995, "10"), (0.0010005, "0.001001")]


@pytest.mark.parametrize("v,want", WRITTEN)
def test_a_value_is_written_one_way(v, want):
    assert number(v) == want and number(float(np.float32(v))) == want


def test_the_report_rounds_as_the_screen_does():
    assert fmt_column([4682.5]) == ["4682.5"] or fmt_column([4682.5]) == ["4683"]
    assert fmt_column([4682.5, 4700.25, 4711.7])[0] == "4683" and fixed(18.715, 2) == "18.72"
    g = random.Random(3)
    for _ in range(3000):                                  # half of a last digit, where two roundings part
        d = g.choice([1, 2, 3])
        v = (g.randint(10 ** 3, 10 ** 4 - 1) + .5) / 10 ** d
        assert float(fixed(v, d)) == pytest.approx(float(number(v)), abs=1e-12), v
