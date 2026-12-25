"""NC-2: a sensor that froze is found wherever it froze and whatever it measures; noise, walks, waves, steps, integers,
commands that are held, limits and coarse readings have none (docs/dev/WOW_APP.md, THE RULE)."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import overview as ov  # noqa: E402
from svcore.frozen import frozen  # noqa: E402
from svcore.quality import run_quality  # noqa: E402


def _quiet(r, n):
    t, w = np.arange(n) * 0.1, r.normal(size=n)
    yield "noise", w
    for q in (0.1, 0.5, 1, 2):
        yield "noise read to %g" % q, np.round(w / q) * q
    walk = np.cumsum(w)
    yield "walk", walk
    for q in (0.5, 1, 3):
        yield "walk read to %g" % q, np.round(walk / q) * q
    yield "wave", np.sin(2 * np.pi * r.uniform(0.01, 2) * t)
    yield "wave that fits its samples", np.sin(2 * np.pi * np.arange(n) / r.integers(4, 38))
    steps = np.repeat(r.normal(size=n // 200 + 1), 200)[:n]
    yield "steps", steps
    yield "steps and noise", steps + 0.02 * w
    yield "integer steps", np.round(steps * 5)
    yield "integer sensor", np.round(100 + 2 * w)
    yield "counter", np.cumsum(r.integers(0, 3, n)).astype(float)
    yield "a ramp that arrived", np.minimum(t / t[-1] * r.uniform(1.2, 3), 1.0)
    e = np.exp(-t / (t[-1] / 15))
    yield "settles", np.round(e * 100 + e * 3 * w)
    yield "stops at zero", np.where(np.arange(n) < n * r.uniform(0.4, 0.9), 5 + w, 0.0)
    yield "stands at its limits", np.clip(walk * 0.2, -3, 3)


def test_no_false_alarm():
    r = np.random.default_rng(1)
    for _k in range(40):
        n = int(r.choice([600, 3000, 12000]))
        for name, y in _quiet(r, n):
            assert frozen(np.arange(n) * 0.1, y) == [], name


def test_a_planted_freeze_is_found_where_it_began():
    r = np.random.default_rng(2)
    found = 0
    for k in range(200):
        n = int(r.choice([600, 3000, 12000]))
        t, w = np.arange(n) * 0.1, r.normal(size=n)
        y = [w, np.cumsum(w) * 0.1 + 0.05 * w, np.sin(t * 0.3) + 0.05 * w, np.round(100 + 3 * w), np.round(20 + np.sin(t * 0.01) + 0.1 * w, 1)][k % 5].copy()
        a = int(r.uniform(0.2, 0.85) * n)
        b = n if k % 2 else min(n, a + max(80, int(r.uniform(0.03, 0.5) * n)))
        p = int(r.integers(2, 30)) if k % 3 == 0 and b - a > 200 else 0
        y[a:b] = np.resize(y[a - p:a], b - a) if p else y[a - 1]
        g = frozen(t, y)
        found += bool(g) and abs(g[0]["i"] - a) <= 5 + 2 * p and g[0]["end"] == (b == n)
    assert found >= 190, found


def test_the_strip_and_the_data_quality_say_it():
    r = np.random.default_rng(3)
    t = 1793697300 + np.arange(3600) * 0.5
    y = np.round(0.8 + r.normal(0, 0.1, 3600), 3)
    y[2600:] = 0.821
    f = ov.scan("Vibration", t, y, False)
    assert [(x["kind"], x["a"], x["end"], x["value"]) for x in f] == [("stuck", t[2600], True, 0.821)]
    q = run_quality([("Vibration", t, y, False), ("P", t, r.normal(size=3600), False)])
    assert q["withIssues"] == 1 and q["count"]["frozen"] == 1 and q["signals"][0]["frozen"][0]["a"] == t[2600]


def test_what_happens_at_one_moment_is_one_event():
    f = [{"kind": "dip", "signal": s, "a": a, "b": b, "score": k} for k, (s, a, b) in enumerate([("p", 10, 16), ("q", 10.2, 16.1), ("p", 40, 46), ("r", 12, 60)])]
    e = {(x["signal"], x["a"]): x["event"] for x in ov.together(f)}
    assert e[("p", 10)] == e[("q", 10.2)] and len(set(e.values())) == 3
