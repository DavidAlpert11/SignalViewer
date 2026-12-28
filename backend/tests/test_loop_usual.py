"""GEN 2 (owner, 2026-12-25): a loop is judged by what it usually does in the recording - a late answer to a step is none, whatever
the loop: slow, fast, damped or not, at its largest rate (svcore/loop_usual.py)."""
import numpy as np
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import loop_usual as lu

T = np.arange(0, 200, 0.05)


def _answer(c, w, z, rate=np.inf, dt=0.05):
    y, v, out = float(c[0]), 0.0, np.empty(len(c))
    for i, u in enumerate(c):
        for _ in range(5):
            v = float(np.clip(v + dt / 5 * (w * w * (u - y) - 2 * z * w * v), -rate, rate))
            y += dt / 5 * v
        out[i] = y
    return out


def _loops(n, seed):
    for k in range(n):
        r = np.random.default_rng(seed + k)
        c = np.repeat(r.uniform(-30, 30, 14), 286)[: len(T)] if k % 2 else 20 * np.sin(T / r.uniform(4, 12)) + 6 * np.sin(T / r.uniform(1.5, 3))
        c = np.r_[c, np.full(len(T) - len(c), c[-1])]
        yield r, k, c, _answer(c, float(np.exp(r.uniform(np.log(0.8), np.log(8)))), float(r.uniform(0.5, 1.6)), float(r.choice([np.inf, 12.0]))) + r.normal(0, 0.15, len(T))


def test_a_loop_that_works_is_never_away():
    wrong = [(k, lu.judge(T, c, y)["episodes"]) for _r, k, c, y in _loops(40, 0)]
    assert sum(bool(e) for _k, e in wrong) <= 1, [q for q in wrong if q[1]]


def test_one_that_left_is_found_where_it_did():
    hits = 0
    for r, k, c, y in _loops(40, 100):
        t0, d = float(r.uniform(40, 150)), float(r.uniform(8, 30))
        far = (T >= t0) & (T < t0 + d)
        y = np.where(far, y + float(r.choice([-1, 1])) * r.uniform(10, 18), y)
        e = lu.judge(T, c, y)["episodes"]
        hits += bool(e and abs(max(e, key=lambda q: q["times"])["t0"] - t0) < 1.5)
    assert hits >= 36, hits


def test_angles_a_command_not_given_and_a_loop_that_never_follows():
    c = np.repeat([350.0, 10.0, 80.0, 200.0, 359.0, 5.0, 90.0, 180.0], 500)
    u = np.unwrap(c, period=360)
    y = _answer(u, 1.5, 1.0) % 360
    assert lu.judge(T, c, y, 360.0)["episodes"] == [] and lu.judge(T, c, y, 360.0)["follows"]
    c2 = np.where((T > 60) & (T < 100), np.nan, c)
    y2 = np.where((T > 60) & (T < 100), 200 + 30 * np.sin(T), y)
    assert not [e for e in lu.judge(T, c2, y2, 360.0)["episodes"] if 60 < e["t0"] < 99]              # nobody asked for anything then
    r = np.random.default_rng(1)
    j = lu.judge(T, c / 10, r.normal(0, 5, len(T)))
    assert not j["follows"] and j["off"] and not j["episodes"]
    assert lu.judge(T, np.full(len(T), np.nan), y)["episodes"] == []


def test_a_spike_between_the_steps_of_the_clock_counts():
    t = np.arange(0, 200, 0.004)                         # 50,000 samples, judged on fewer: the largest of each step
    c = 20 * np.sin(t / 6)
    y = c + np.random.default_rng(2).normal(0, 0.05, len(t))
    y[(t > 100) & (t < 101.2)] += 6
    e = lu.judge(t, c, y)["episodes"]
    assert len(e) == 1 and e[0]["t0"] == pytest.approx(100, abs=0.2) and e[0]["off"] == pytest.approx(6, abs=0.4)
