"""F2: statistics of the visible window - equal to numpy on the window's samples, fast on big signals.
R48-I1: the mean is the time mean, ops.compute_signal_stats with the window as a mask (the Runs matrix's)."""
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store
from svcore.ops import compute_signal_stats
from svcore.summary import take
from svcore.windowstats import BLOCK, glance_value, window_stats

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean():
    yield
    for rid in list(store.order):
        store.remove(rid)


def ref(t, y, a, b):
    seg = y[(t >= a) & (t <= b)]
    seg = seg[np.isfinite(seg)]
    return (len(seg), seg.min(), seg.max(), seg.mean()) if len(seg) else (0, None, None, None)


@pytest.mark.parametrize("a,b", [(0.0, 1e9), (12.3, 12.31), (100.0, 4000.0), (3.3, 9999.0), (-5, 0.0)])
def test_equals_numpy_on_the_window(a, b):
    rng = np.random.default_rng(1)
    t = np.cumsum(rng.uniform(0.01, 0.2, 200_000))
    y = rng.normal(size=len(t)) * 3 + np.sin(t)
    y[rng.integers(0, len(y), 500)] = np.nan
    y[150_000:150_000 + 3 * BLOCK] = np.nan                                     # whole blocks of NaN
    s = window_stats(t, y, a, b)
    n, lo, hi, mean = ref(t, y, a, b)
    if n == 0:
        assert s == {}
        return
    assert s["n"] == n and s["min"] == lo and s["max"] == hi
    # uneven stamps: the time mean of the window, as the Inspector weighs a selection of the signal
    tw = compute_signal_stats(t, y, mask=(t >= a) & (t <= b))
    assert tw.get("weighting") == "time" and s["mean"] == pytest.approx(tw["mean"], rel=1e-9, abs=1e-12)
    assert s["mean"] != pytest.approx(mean, rel=1e-6)


def test_uneven_sampling_mean_by_hand():
    """10 for 1 s sampled at 1 kHz, then 0 for 99 s sampled at 1 Hz: the plain mean is about 9.1, the time
    mean about 0.1 - by hand with the midpoint rule (half the step to each neighbour)."""
    t = np.concatenate([np.arange(1000) * 1e-3, 1.0 + np.arange(100) * 1.0])     # 0 .. 0.999, then 1 .. 100
    y = np.concatenate([np.full(1000, 10.0), np.zeros(100)])
    # weights: the 10s stand for 0.999 s (the 1 ms steps) plus half the 1 ms step to the first 0 = 0.9995 s;
    # the whole span is 100 s, so the mean is 10 * 0.9995 / 100
    by_hand = 10.0 * 0.9995 / 100.0
    s = window_stats(t, y, None, None)
    assert s["mean"] == pytest.approx(by_hand, rel=1e-12)
    assert float(y.mean()) == pytest.approx(9.0909, rel=1e-4)                   # what it used to show
    assert glance_value(t, y, "mean")["value"] == pytest.approx(by_hand, rel=1e-12)
    assert take(t, y, "mean") == pytest.approx(by_hand, rel=1e-12)              # the Runs matrix's: one answer
    # a window that sees only the fast part: all 10, either way
    assert window_stats(t, y, 0.1, 0.5)["mean"] == pytest.approx(10.0)
    assert window_stats(t, y, 0.1, 0.5)["n"] == 401 and s["n"] == 1100 and s["min"] == 0.0 and s["max"] == 10.0


def test_even_sampling_keeps_the_plain_mean():
    rng = np.random.default_rng(3)
    t = np.arange(300_000) * 0.01 + 5.0
    t += rng.uniform(-0.002, 0.002, len(t))                                      # timestamp jitter, still even
    y = rng.normal(size=len(t)) + 2.0
    for a, b in ((None, None), (100.0, 2500.0), (7.0, 7.3)):
        s = window_stats(t, y, a, b)
        sel = y[(t >= (a if a is not None else -np.inf)) & (t <= (b if b is not None else np.inf))]
        assert s["mean"] == pytest.approx(float(sel.mean()), rel=1e-9)
    assert glance_value(t, y, "mean")["value"] == pytest.approx(float(y.mean()), rel=1e-9)


def test_nan_single_sample_and_repeated_stamps():
    # a NaN sample: its time goes to its neighbours (compute_signal_stats' convention) - never a NaN mean
    t = np.array([0.0, 1.0, 2.0, 3.0, 10.0, 11.0])
    y = np.array([1.0, np.nan, 3.0, 4.0, 5.0, 6.0])
    s = window_stats(t, y, None, None)
    assert np.isfinite(s["mean"]) and s["n"] == 5
    assert s["mean"] == pytest.approx(compute_signal_stats(t, y)["mean"])
    assert glance_value(t, y, "mean")["value"] == pytest.approx(s["mean"])
    # one sample: its value
    assert window_stats(t, y, 2.5, 3.5) == {"n": 1, "min": 4.0, "max": 4.0, "mean": 4.0, "t0": 3.0, "t1": 3.0}
    assert glance_value(np.array([2.0]), np.array([7.5]), "mean") == {"value": 7.5, "t": None}
    # all NaN: nothing
    assert window_stats(t, np.full(6, np.nan), None, None) == {} and glance_value(t, np.full(6, np.nan), "mean") is None
    # repeated stamps (a burst written with one time): steps of 0 carry no time, as compute_signal_stats
    t2 = np.array([0.0, 0.0, 0.0, 1.0, 2.0, 3.0, 4.0, 10.0])
    y2 = np.array([9.0, 9.0, 9.0, 1.0, 1.0, 1.0, 1.0, 2.0])
    assert window_stats(t2, y2, None, None)["mean"] == pytest.approx(compute_signal_stats(t2, y2)["mean"])


def test_endpoint_applies_offsets_and_skips_states(tmp_path):
    p = tmp_path / "r.csv"
    t = np.arange(0, 100, 0.01)
    np.savetxt(p, np.column_stack([t, t * 2, (t > 50).astype(int)]), delimiter=",", header="Time,A,Mode", comments="", fmt="%.6g")
    info = client.post("/api/files/open", json={"paths": [str(p)]}).json()["opened"][0]
    ids = {s["name"]: s["id"] for s in info["signals"]}
    store.set_time_offset(info["id"], 10.0)
    off = 10.0
    r = client.post("/api/stats/window", json={"signals": [ids["A"], ids["Mode"], "gone/x"], "t0": 20 + off, "t1": 30 + off}).json()["stats"]
    a = r[ids["A"]]
    assert a["min"] == pytest.approx(40) and a["max"] == pytest.approx(60) and a["mean"] == pytest.approx(50)
    assert a["t0"] == pytest.approx(20 + off) and a["n"] == 1001
    assert ids["Mode"] not in r and "gone/x" not in r


def test_a_big_signal_answers_fast_after_the_first_time():
    n = 20_000_000
    t = np.arange(n, dtype=np.float64) * 1e-3
    y = np.sin(t).astype(np.float32)
    window_stats(t, y, 0, 1)                                                      # small: read directly
    window_stats(t, y, 10.0, n * 1e-3)                                            # the blocks once
    t0 = time.perf_counter()
    for k in range(50):
        window_stats(t, y, 100.0 + k, 15000.0 - k)
    per = (time.perf_counter() - t0) / 50
    assert per < 0.005, f"{per * 1000:.2f} ms per window"
