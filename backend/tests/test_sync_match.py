"""ACCURACY row 8: the signals' match of *Align time* to half a sample, on signals faster than the old 20 Hz grid; and no
number where two signals have no clear match."""
import numpy as np
import pytest

from app.store import Store
from svcore import sync


def _broadband(rng, fs, k=60):
    hz, ph = rng.uniform(0.02, fs / 20, k), rng.uniform(0, 2 * np.pi, k)
    return lambda t: sum(np.sin(2 * np.pi * f * t + p) for f, p in zip(hz, ph)) / np.sqrt(k / 2)


@pytest.mark.parametrize("fs, late, n", [(1000.0, 40.0, 6000), (1000.0, 0.25, 6000), (100.0, 10.75, 6000),
                                         (1000.0, 2.5, 400_000)])       # longer than the search's own grid
def test_the_match_is_within_half_a_sample(fs, late, n):
    rng = np.random.default_rng(8)
    f = _broadband(rng, fs)
    t = np.arange(n) / fs
    a = f(t) + 0.05 * rng.standard_normal(n)
    b = f(t - late / fs) + 0.05 * rng.standard_normal(n)
    info = {}
    d, r = sync._xcorr_delta(t, a, t, b, info=info)
    assert abs(d + late / fs) * fs < 0.5 and r > 0.9 and not info["repeats"]


def _two(tmp_path, ya, yb, t):
    s = Store()
    out = []
    for name, y in (("a", ya), ("b", yb)):
        p = tmp_path / f"{name}.csv"
        np.savetxt(p, np.c_[t, y], delimiter=",", header="time,y", comments="", fmt="%.6f")
        out.append(s.open_file(str(p)).run)
    return out


def test_no_clear_match_is_said_instead_of_a_number(tmp_path):
    rng = np.random.default_rng(3)
    t = np.arange(0, 60, 0.01)
    a, b = _two(tmp_path, rng.standard_normal(len(t)), rng.standard_normal(len(t)), t)
    got = sync.suggest(a, b, "y", "y")[0]
    assert got["error"] == "noMatch" and got["quality"] == "low"


def test_a_repeating_signal_is_said_and_a_search_range_settles_it(tmp_path):
    t = np.arange(0, 40, 0.01)
    a, b = _two(tmp_path, np.sin(2 * np.pi * t / 2), np.sin(2 * np.pi * (t - 0.3) / 2), t)
    assert sync.suggest(a, b, "y", "y")[0]["error"] == "repeats"
    got = sync.suggest(a, b, "y", "y", max_lag=0.6)[0]
    assert "error" not in got and got["delta"] == pytest.approx(-0.3, abs=0.01)
