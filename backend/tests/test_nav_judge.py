"""The navigation's one rule (svcore/nav_judge.py), and what it was measured at: a healthy receiver judged by the other half
of its own flight, and errors planted by size - the numbers the report's method line states (app/reportparts_method.MEASURED).
Tuned on other seeds than these."""
import numpy as np
from scipy.signal import lfilter

from svcore import nav_judge as nj


def _slow(r, n, dt, tau):
    a = np.exp(-dt / tau)
    return lfilter([np.sqrt(1 - a * a)], [1, -a], r.normal(0, 1, n + int(8 * tau / dt)))[-n:]


def _receiver(seed):
    """5 to 40 minutes of a healthy receiver's error (m, along the ground): part white, part wandering for up to a minute."""
    r = np.random.default_rng(seed)
    dt = 1 / r.choice([1, 2, 5, 10])
    n = int(r.uniform(300, 2400) / dt)
    s, w, tau = 10 ** r.uniform(-1.5, 1), r.uniform(0.1, 0.9), np.exp(r.uniform(0, np.log(60)))
    e = [s * (np.sqrt(w) * r.normal(0, 1, n) + np.sqrt(1 - w) * _slow(r, n, dt, tau)) for _ in range(2)]
    return r, np.arange(n) * dt, np.hypot(*e)


def test_a_healthy_receiver_is_in_doubt_less_than_once_in_twenty():
    flagged = 0
    for s in range(600):
        _r, t, d = _receiver([2, s])
        h = len(t) // 2
        flagged += nj.judge(t[h:], d[h:], float(np.median(d[:h])))["verdict"] == "doubt"
    assert flagged == 10                                      # 1.7 % (the method line); at most 5 %


def _found(size, lasts, runs=100):
    hit = 0
    for s in range(runs):
        r, t, d = _receiver([4, s])
        base = float(np.median(d))
        dt = t[1] - t[0]
        a, b = (0.6 * base / 1.177 * _slow(r, len(t), dt, 20) for _ in range(2))
        at, th = r.uniform(0.2, 0.6) * t[-1], r.uniform(0, 2 * np.pi)
        e = size * base * ((t >= at) & (t < at + lasts))
        hit += nj.judge(t, np.hypot(a + e * np.cos(th), b + e * np.sin(th)), base)["verdict"] == "doubt"
    return hit


def test_the_smallest_error_found():
    assert _found(3, 60) == 98 and _found(3.5, 60) == 100 and _found(0, 60) == 0
    assert _found(8, 2) == 0                                  # shorter than half the window: a glitch, no doubt


def test_an_error_written_to_a_step_and_too_few_samples():
    t = np.arange(0, 100, 0.1)
    assert nj.judge(t, np.full(len(t), 0.02), 0.001, step=0.011)["verdict"] == "ok"
    assert nj.judge(t[:10], np.ones(10), 0.001)["verdict"] is None
    j = nj.judge(t, np.where(t > 50, 9.0, 0.1))
    assert j["verdict"] is None and j["max"] == 9.0 and j["spans"] == []


def test_two_losses_a_moment_apart_are_one_and_an_end_in_a_loss_says_nothing_of_the_return():
    assert nj.joined([(10, 20), (21, 30), (50, 51)]) == [(10, 30)]
    t = np.arange(0, 100, 0.1)
    lost = nj.judge(t, np.where(t > 80, t - 80, 0.1), 1.0, [(80.0, 99.9)])
    assert lost["verdict"] == "ok" and lost["lost"][0]["back"] is None and lost["lost"][0]["grew"] > 19


def test_the_run_unlike_the_others():
    assert nj.unlike([1, 2, 3, 2], [False, False, True, False]) == [False, False, True, False]
    assert not any(nj.unlike([5, 6, 7, 6], [True, True, True, False]))
    assert nj.unlike([1.0, 1.1, 0.9, 1.05, 9.0], [False] * 5) == [False] * 4 + [True]
