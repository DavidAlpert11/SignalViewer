"""An input that a design choice has not (kp of a PID is empty for an LQR) is a value like any other: such a combination is found again - it
could not be chosen (HTTP 400 "No combination ... was run"), and *What if* the wind is another said that none of them had a result there."""
import numpy as np
import pandas as pd
import pytest

from svcore.sweep.conclusion import conclusion, decide, find_set, what_if
from svcore.sweep.evaluate import answer, prepare


def rows():
    out = []
    for wind in (0, 5, 10):
        out += [["PID", kp, np.nan, "none", wind, 3 + kp / 10 + wind / 10] for kp in (1.0, 2.0, 3.0)]
        out += [["LQR", np.nan, r, None, wind, 2 + r + wind / 10] for r in (0.1, 0.2, 0.4)]
    return pd.DataFrame(out, columns=["controller", "kp", "r", "filter", "wind", "energy"])


Q = {"roles": {"controller": "param", "kp": "param", "r": "param", "filter": "param", "wind": "hold", "energy": "output"}, "goal": {"column": "energy", "direction": "min"},
     "conditions": [{"column": "energy", "op": "<=", "value": 9}]}


@pytest.mark.parametrize("assume", [{}, {"wind": 5}])
def test_every_combination_can_be_chosen_and_asked_about(assume):
    q = {**Q, "assume": assume}
    p = prepare(rows(), q)
    a = answer(p, q)
    c = conclusion(p, a, q)
    assert c["best"]["values"]["controller"] == "LQR"
    for i in range(p.n_sets):
        values = {k: None if v is None or v != v else v for k, v in ((k, a["data"][k][i]) for k in p.params)}      # as the page sends it: null
        assert find_set(p, a, values) == i
        assert decide(p, a, q, values)["goal"] == pytest.approx(a["data"]["#goal"][i])
    if assume:
        for wind in (0, 10):
            w = what_if(p, a, q, "wind", wind)
            assert w["said"]["code"] != "assume_unrun" and all(x["run"] for x in w["values"][0]["places"]), w
