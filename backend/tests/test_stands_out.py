"""What leaves a signal's own movement and comes back (svcore/stands_out.py, read by svcore/overview.py), and when a wave is
news. Small and seeded; the 300 + 300 recordings of docs/dev/ACCURACY.md row 12 are tools/accuracy.py's."""
import tracemalloc

import numpy as np
import pytest

from svcore import stands_out
from svcore.alongside import beside
from svcore.autocheck import oscillation
from svcore.overview import scan

T = np.arange(3000) / 50.0


def _signal(kind, r, s=0.5):
    if kind == "noise":
        return 7 + s * r.standard_normal(len(T))
    if kind == "walk":
        return np.cumsum(s * r.standard_normal(len(T)))
    return 20 * s * np.sin(2 * np.pi * 0.6 * T) + s * r.standard_normal(len(T))


def _found(y):
    return [f for f in scan("x", T, y, False) if f["kind"] in ("dip", "spike")]


@pytest.mark.parametrize("kind", ["noise", "walk", "wave"])
@pytest.mark.parametrize("length", [1, 7, 40, 150, 300])
def test_a_planted_fault_is_found_at_every_length(kind, length):
    r = np.random.default_rng(length)
    y = _signal(kind, r)
    a = int(r.integers(200, 2500))
    y[a:a + length] += 12 * 0.5
    got = _found(y)
    assert any(T[a] - 1 <= f["a"] <= T[a + length - 1] + 1 for f in got), got


def _quiet(kind, r):
    e = r.standard_normal(len(T))
    if kind in ("noise", "walk", "wave"):
        return _signal(kind, r)
    if kind == "steps":
        return np.select([T < 12, T < 31, T < 44], [0.0, 8.0, -3.0], 5.0)
    if kind == "square":
        return 5 * np.sign(np.sin(2 * np.pi * 0.3 * T)) + 0.2 * e
    if kind == "ramps":
        return np.interp(T, [0, 9, 17, 30, 41, 60], [0, 9, -4, -4, 8, 2]) + 0.2 * e
    if kind == "chirp":
        return 10 * np.sin(2 * np.pi * (0.1 + 0.02 * T) * T) + 0.3 * e
    if kind == "pwm":
        return np.where((T * 2.3) % 1 < 0.3, 12.0, 0.0)
    if kind == "quantised":
        return np.round(np.cumsum(0.15 * e) + 0.5 * e)
    if kind == "telegraph":
        return 6.0 * (np.cumsum(r.random(len(T)) < 0.02) % 2) + 0.1 * e
    if kind == "drift":
        return 30 * (T / 60) ** 2 + 0.5 * e
    if kind == "transients":
        return 20 * np.exp(-T / 0.5) + 20 * np.maximum(T - 58.5, 0) + 0.2 * e
    return e * np.where(T < 27, 0.3, 2.0)                      # the noise of another phase


@pytest.mark.parametrize("kind", ["noise", "walk", "wave", "steps", "square", "ramps", "chirp", "pwm", "quantised", "telegraph",
                                  "drift", "transients", "phases"])
def test_a_quiet_signal_has_no_event(kind):
    for seed in range(4):
        assert _found(_quiet(kind, np.random.default_rng(seed))) == [], seed


def test_a_long_signal_is_read_in_blocks_and_says_the_same():
    r = np.random.default_rng(3)
    y = r.standard_normal(3 * stands_out.BLOCK * 3)            # over eight blocks: two lengths at once, too
    a = stands_out.BLOCK - 3                                   # across a block's edge
    y[a:a + 8] += 15
    got = stands_out.events(y)
    assert [(q["i"], q["j"]) for q in got] == [(a, a + 7)], got


def test_a_wave_is_news_when_it_changes_not_when_it_goes_on():
    r = np.random.default_rng(1)
    wave = np.sin(2 * np.pi * 0.7 * T) + 0.05 * r.standard_normal(len(T))
    steady = oscillation("x", T, wave)
    assert steady and steady["vals"]["steady"] == 1 and steady["t"] == 0.0
    late = 0.05 * r.standard_normal(len(T)) + np.where(T > 30, np.sin(2 * np.pi * 0.7 * T), 0.0)
    begins = oscillation("x", T, late, {"anyOsc": 30.0})
    assert begins and "steady" not in begins["vals"] and 25 <= begins["t"] <= 35, begins


def test_a_long_signal_is_not_held_several_times_over():
    """20 million samples x 6 took 2.9 GB to say their line: the scan and the look beside a finding copied whole signals."""
    n = 1_000_000
    t, y = np.arange(n) / 1000, 10 + np.random.default_rng(5).standard_normal(n)
    for read, most in ((lambda: scan("x", t, y, False), 3.0), (lambda: beside(t, y, 100.0, 102.0), 2.0)):
        tracemalloc.start()
        try:
            read()
            assert tracemalloc.get_traced_memory()[1] < most * y.nbytes
        finally:
            tracemalloc.stop()
