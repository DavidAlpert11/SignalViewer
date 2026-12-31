"""NC-3: a level that changed and stayed, and one quantity in two units: found when planted, silent on what is neither."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import units as U  # noqa: E402
from svcore.worth_knowing import level_change, two_units  # noqa: E402


def test_a_level_that_changed_and_stayed():
    r = np.random.default_rng(1)
    found = 0
    for k in range(120):
        n = int(r.choice([300, 3000, 12000]))
        t, a = np.arange(n) * 0.1, int(r.uniform(0.08, 0.9) * n)
        y = 50 + r.normal(size=n) + r.uniform(15, 60) * (1 if k % 2 else -1) * np.clip((np.arange(n) - a) / max(1, 0.004 * n), 0, 1)
        g = level_change(t, y)
        found += bool(g) and abs(g["t"] - t[a]) < 0.012 * t[-1]
    assert found >= 112, found


def test_no_level_change_in_what_has_none():
    r = np.random.default_rng(2)
    for _k in range(60):
        n = int(r.choice([600, 3000, 12000]))
        x, w = np.arange(n) / n, r.normal(size=n)
        for name, y in {"noise": w, "walk": np.cumsum(w), "wave": np.sin(x * r.uniform(5, 300)) + 0.05 * w, "drift": 5 * x + 0.2 * w,
                        "dip": np.where(abs(x - 0.5) < 0.05, -20, 0) + w, "two steps": (x > 0.3) * 20.0 + (x > 0.6) * r.uniform(8, 20) + w,
                        "up and back": ((x > 0.3) & (x < 0.7)) * 20.0 + w, "a third of the way": 20 * np.clip((x - 0.3) / 0.35, 0, 1) + 0.2 * w,
                        "a set point": np.where(x > 0.5, 5.0, 0.0), "one step of a coarse reading": np.round(31.2 + 0.1 * x, 1)}.items():
            assert level_change(x * 100, y) is None, name


def test_a_level_that_took_its_time_is_said_from_when_until_when():
    """A tank that drained in 25 minutes of eight hours was not noted (this file had it among those that have none)."""
    r = np.random.default_rng(4)
    for k in range(40):
        n = int(r.choice([1000, 6000, 30000]))
        x, a, w = np.arange(n) / n, r.uniform(0.1, 0.7), r.uniform(0.03, 0.15)
        g = level_change(x * 100, 8 - 4.9 * np.clip((x - a) / w, 0, 1) + 0.05 * r.normal(size=n))
        assert g and abs(g["t"] / 100 - a) < 0.015 and abs(g["until"] / 100 - a - w) < 0.015 and abs(g["after"] - 3.1) < 0.1, (k, a, w, g)


def test_one_quantity_in_two_units():
    r = np.random.default_rng(3)
    pairs = [("C", "F"), ("bar", "psi"), ("m", "ft"), ("m/s", "km/h"), ("kPa", "bar")]
    t = np.arange(2000) * 0.5
    found = false = 0
    for k in range(300):
        ua, ub = pairs[k % 5]
        s, o = U.conversion(ua, ub)
        a = 20 + np.cumsum(r.normal(size=2000)) * 0.05 + r.normal(0, 0.02, 2000)
        other = 20 + 3 * np.sin(t * r.uniform(0.001, 0.1)) + r.normal(0, 0.1, 2000)        # at the same level: the hardest
        found += bool(two_units([("a", ua, t, a), ("b", ub, t, (a + 0.05 * np.ptp(a)) * s + o)]))
        false += bool(two_units([("a", ua, t, a), ("b", ub, t, other * s + o)]))
    assert found >= 285 and false <= 3, (found, false)
    assert two_units([("a", "C", t, a), ("b", "C", t, a)]) == [] and two_units([("a", "C", t, a), ("b", "bar", t, a)]) == []
