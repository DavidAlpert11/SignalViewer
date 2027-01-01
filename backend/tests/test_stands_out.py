"""What leaves a signal's own movement and comes back (svcore/stands_out.py, read by svcore/overview.py), and when a wave is
news. Small and seeded; the 300 + 300 recordings of docs/dev/ACCURACY.md row 12 are tools/accuracy.py's."""
import os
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


def _log(r, a, b):
    return float(np.exp(r.uniform(np.log(a), np.log(b))))


def _answer(u, zeta, period):
    u, w, k = np.maximum(u, 0), 2 * np.pi / period, np.sqrt(1 - zeta * zeta)
    return 1 - np.exp(-zeta * w * u) * (np.cos(w * k * u) + zeta / k * np.sin(w * k * u))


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
    if kind == "answer":                                       # 10 -> 110 and it stays, by a second-order system
        return _answer(T - r.uniform(8, 50), r.uniform(0.2, 0.7), _log(r, 0.1, 5)) * 100 + 10 + 0.5 * e
    if kind == "two answers":
        a, z, p = r.uniform(8, 40), r.uniform(0.2, 0.7), _log(r, 0.1, 5)
        return 100 * (_answer(T - a, z, p) + r.choice([-0.6, 0.8]) * _answer(T - a - r.uniform(0.3, 12), z, p)) + 0.5 * e
    if kind == "start-up":
        u = np.maximum(T - 4, 0)
        return 100 * (1 - np.exp(-u) * np.cos(2 * np.pi * u / _log(r, 0.4, 2))) * (u > 0) + 0.5 * e
    if kind == "swing that ends":
        return np.where(T < r.uniform(15, 45), np.sin(2 * np.pi * _log(r, 0.7, 4) * T), 0) + 0.05 * e
    if kind == "strokes":
        return sum(20 * np.exp(-0.5 * ((T - c) / 0.24) ** 2) for c in (np.arange(3) + r.uniform(0.3, 0.7, 3)) * 18 + 3) + 0.2 * e
    if kind == "transients":
        return 20 * np.exp(-T / 0.5) + 20 * np.maximum(T - 58.5, 0) + 0.2 * e
    return e * np.where(T < 27, 0.3, 2.0)                      # the noise of another phase


@pytest.mark.parametrize("kind", ["noise", "walk", "wave", "steps", "square", "ramps", "chirp", "pwm", "quantised", "telegraph",
                                  "drift", "transients", "phases", "answer", "two answers", "start-up", "swing that ends", "strokes"])
def test_a_quiet_signal_has_no_event(kind):
    """An ordinary answer to a step was "jumped to 91.2 and back" in every recording of one kind (100 Hz, zeta 0.6)."""
    for seed in range(12 if kind in ("answer", "two answers", "start-up", "swing that ends", "strokes") else 4):
        assert _found(_quiet(kind, np.random.default_rng(seed))) == [], seed


@pytest.mark.parametrize("times,length", [(3, 50), (4, 50), (3, 1), (12, 1), (12, 40)])
def test_what_comes_again_and_again_is_said_with_how_often(times, length):
    """Three faults of a second, and nine glitches of a sample, were nothing: they hid each other."""
    for seed in range(4):
        r = np.random.default_rng(seed)
        y = 5 + r.standard_normal(len(T))
        at = np.linspace(260, 2600, times).astype(int) + r.integers(0, 100, times)
        for a in at:
            y[a:a + length] += 30
        got = _found(y)
        assert {f["times"] for f in got} == {times} and got[0]["a"] == T[at[0]] and len(got) == min(times, 5), (seed, got)


def test_the_time_between_two_faults_is_no_fault():
    """Three of a second and a half, forty samples between the last two: the time between was the event, it is the shorter."""
    for seed in range(4):
        y = 5 + np.random.default_rng(seed).standard_normal(len(T))
        at = (700, 1500, 1615)
        for a in at:
            y[a:a + 75] -= 20
        got = _found(y)
        assert [f["a"] for f in got] == [T[a] for a in at] and all(f["times"] == 3 and f["value"] < 0 for f in got), (seed, got)


def test_a_glitch_in_noise_that_comes_and_goes_is_judged_by_the_noise_around_it():
    """15 times the noise where it is: the noise of its loud stretches counted twice, once as theirs and once as the signal's tails."""
    t = np.arange(6000) / 50.0
    for seed in range(12):
        r = np.random.default_rng(seed)
        y = r.standard_normal(len(t)) * (1 + 0.8 * np.sin(4 * np.pi * t / 120))
        assert _found_at(t, y) == [], seed
        a = int(r.integers(600, 5400))
        y[a] += 27
        assert [f["a"] for f in _found_at(t, y)] == [t[a]], seed


def test_more_glitches_than_are_kept_are_counted():
    r = np.random.default_rng(1)
    y = r.standard_normal(400_000)
    y[np.arange(900) * 400 + 20_000 + r.integers(0, 300, 900)] += 30
    got = stands_out.events(y)
    assert got[0]["times"] == 900 and len(got) <= stands_out.MOST


@pytest.mark.parametrize("length", [1, 50])
def test_a_fault_on_a_signal_whose_level_changes_is_found(length):
    for seed in range(4):
        r = np.random.default_rng(seed)
        y = 0.3 * r.standard_normal(len(T)) + np.select([T < 14, T < 30, T < 47], [0.0, 12.0, 3.0], -5.0)
        y[1100:1100 + length] += 4.5
        assert [f["a"] for f in _found(y)] == [T[1100]], seed


@pytest.mark.parametrize("n", [300, 600, 1200])
def test_a_fault_is_found_in_a_short_recording(n):
    """Of 5 % of its length and more, 15 times the noise: none was, under 1800 samples."""
    for share in (0.05, 0.1, 0.15):
        for seed in range(4):
            r = np.random.default_rng(seed)
            y, a = 5 + r.standard_normal(n), int(r.integers(0.1 * n, 0.7 * n))
            y[a:a + int(share * n)] += 15
            got = [f for f in scan("x", T[:n], y, False) if f["kind"] in ("dip", "spike")]
            assert len(got) == 1 and got[0]["a"] == T[a], (share, seed, got)


def test_the_rows_of_a_table_are_no_moments():
    """A sweep's table opened as a file: its first column (a gain, a wind) is no time, and a run beside another no jump."""
    r = np.random.default_rng(2)
    y = 30 + r.standard_normal(600)
    y[300] = 133.0
    assert _found_at(np.repeat(np.arange(6.0), 100), y) == [] and len(_found_at(np.arange(600) / 10.0, y)) == 1


def _found_at(t, y):
    return [f for f in scan("x", t, y, False) if f["kind"] in ("dip", "spike")]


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


@pytest.mark.parametrize("a,b", [(0, 30), (0, 22), (20, 45), (25, 35), (30, 60)])
def test_a_swing_is_said_where_it_swings(a, b):
    """One that ended at 30 s was said "at 30 s", over the thirty seconds after it."""
    y = 0.05 * np.random.default_rng(1).standard_normal(len(T)) + np.where((T >= a) & (T < b), np.sin(2 * np.pi * 0.7 * T), 0.0)
    got = oscillation("x", T, y, {"anyOsc": 30.0})
    assert got["spans"][0] == pytest.approx([a, b], abs=0.7) and got["t"] == got["spans"][0][0], got
    assert got["vals"]["pp"] == pytest.approx(2.0, rel=0.1)                # its size there, not spread over the whole recording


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


def test_the_quick_ways_say_what_the_slow_ones_do():
    """Middles and quartiles worked in place are numpy's own, and "surely nothing here" is never said where there is something."""
    for seed in range(60):
        r = np.random.default_rng(seed)
        v = [r.standard_normal, r.standard_cauchy, lambda n: np.round(r.standard_normal(n))][seed % 3](int(r.integers(64, 900)))
        assert stands_out._middle(v.copy()) == np.median(v) and stands_out._quarter(v.copy()) == pytest.approx(np.quantile(v, 0.25), rel=1e-12, abs=1e-15)
        k, step = int(r.integers(20, 60)), int(r.integers(1, 4))
        want = [np.quantile(v[a:a + k:step], 0.25) for a in range(0, max(1, len(v) - k // 2), k)]
        assert stands_out._quarters(v, k, step) == pytest.approx(want, rel=1e-12, abs=1e-15)
        mid = np.median(v)
        off = np.abs(v - mid)
        if stands_out._nothing(v, v, 0.5, 6.0):
            assert off.max() < max(0.5, 6.0 * 1.4826 * np.median(off)), seed


def test_looking_at_a_recording_brings_no_library_in():
    """Half a second of processor went on loading scipy for a branch that no width ever reached: the line of every first file waited for it."""
    import subprocess
    import sys
    code = ("import sys, numpy as np; from svcore.overview import scan; n = 4000; y = np.random.default_rng(1).standard_normal(n); y[2000:2050] += 20; "
            "assert scan('x', np.arange(n) / 50, y, False); assert 'scipy' not in sys.modules")
    got = subprocess.run([sys.executable, "-c", code], cwd=os.path.join(os.path.dirname(__file__), ".."), capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr


def test_weights_made_twice_never_take_the_stretches_of_others():
    """Two requests at a time made the same weights twice; the pair that was let go left its stretches to whatever came to its place in memory
    (GitHub, 2027-01-01: an example that opened with an error)."""
    y = np.random.default_rng(1).normal(size=400)
    for k in list(range(8, 40)) * 3:
        w = stands_out._box.__wrapped__(0, k, 2 * k + k % 3)                     # (made anew, as the second of two requests did)
        assert np.allclose(stands_out._apply(y, w), np.correlate(y, w, "valid")), k
        del w
