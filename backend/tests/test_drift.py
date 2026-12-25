"""An error that left its place slowly and did not come back (svcore/drift.py) - found in what a recording has against its
reference, said as a fact in the one list; and quiet where nothing of the kind happened."""
import os
import sys

import numpy as np
import pytest

from app.departures import departures, text_of
from app.store import Store

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))


def _open(tmp_path, k, planted):
    import variants
    ax, t0, t1, size, df = variants.slow_drift(k, planted)
    f = tmp_path / ("run%d_%d.csv" % (k, planted))
    df.iloc[::2].to_csv(f, index=False, float_format="%.7f")
    s = Store()
    r = s.open_file(str(f)).id
    return ax, t0, t1, size, departures(s, r)["items"]


@pytest.mark.parametrize("k", [104, 113, 122])
def test_a_slow_drift_is_said_first_with_its_numbers(tmp_path, k):
    ax, t0, t1, size, items = _open(tmp_path, k, True)
    assert items and items[0]["kind"] == "left" and items[0]["stage"] == "navigation"
    assert items[0]["id"].startswith("left:%s:" % {"n": "north", "e": "east", "h": "up"}[ax])
    assert t0 - 5 <= items[0]["t0"] <= t1
    assert "stayed there" in text_of(items[0]) and "doubt" not in text_of(items[0])


@pytest.mark.parametrize("k", [104, 113, 122])
def test_the_same_flight_without_it_says_nothing(tmp_path, k):
    assert not [q for q in _open(tmp_path, k, False)[-1] if q["kind"] == "left"]


def test_what_leaves_and_what_only_wanders():
    from svcore.drift import left_and_stayed
    r = np.random.default_rng(3)
    t = np.arange(0, 200, 0.05)
    noise = r.normal(0, 0.2, len(t))
    ramp = np.clip((t - 60) / 20, 0, 1) * 10
    q = left_and_stayed(t, noise + ramp)
    assert q and 55 < q["t0"] < 66 and 74 < q["t1"] < 84 and abs(q["after"] - 10) < 0.5
    assert left_and_stayed(t, noise + ramp - np.clip((t - 120) / 10, 0, 1) * 10) is None      # it came back
    assert left_and_stayed(t, noise + 0.05 * t) is None                                      # it never was calm
    q = left_and_stayed(t, noise + np.clip((t - 120) * 0.2, 0, None))
    assert q and q["still"] and q["t1"] > 199 and q["after"] > 14                            # it left, and was still going at the end
    assert left_and_stayed(t, noise + 3 * np.sin(t / 15)) is None                            # a wave
    walk = [np.cumsum(np.random.default_rng(i).normal(0, 0.05, len(t))) for i in range(60)]
    assert sum(left_and_stayed(t, w) is not None for w in walk) <= 6


def test_a_drift_in_metres_from_a_corner_nobody_placed(tmp_path):
    """What is wrong does not depend on where the place is: local metres with no origin written, their height leaving the truth's."""
    import pandas as pd
    rng = np.random.default_rng(5)
    t = np.arange(0, 220, 0.05)
    c = {"time": t}
    for k, y in (("n", 400 * np.sin(t / 30)), ("e", 400 * np.cos(t / 30)), ("u", 60 + 10 * np.sin(t / 25))):
        c["true_pos_%s_m" % k] = y
        c["est_pos_%s_m" % k] = y + rng.normal(0, 0.05, len(t)) + (np.clip((t - 90) / 20, 0, 1) * 9 if k == "u" else 0)
    f = tmp_path / "range.csv"
    pd.DataFrame(c).to_csv(f, index=False)
    s = Store()
    items = departures(s, s.open_file(str(f)).id)["items"]
    assert items and items[0]["id"] == "left:up:est", items
