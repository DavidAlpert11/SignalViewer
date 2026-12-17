"""ANC C2: the formula functions an analyst reaches for - each against a plain numpy reference, with missing samples
and uneven sample times handled as smooth_s() / lowpass() do (windows in seconds, never across a gap)."""
import numpy as np
import pytest

from svcore.formula import FUNCTION_NAMES, FormulaError, evaluate


def ev(expr, *sigs):
    return evaluate(expr, list(sigs), lambda tt, ts, ys: np.interp(tt, ts, ys))


NEW = ["shift", "unwrap", "demean", "detrend", "bandpass", "movmin", "movmax", "movstd", "deadband", "ratelimit",
       "hyst", "zcr", "envelope", "hypot", "norm3", "dot", "angle3", "cross_x", "cross_y", "cross_z"]


def test_listed():
    assert set(NEW) <= set(FUNCTION_NAMES)


def test_shift_moves_later():
    t = np.arange(0, 10, 0.01)
    y = np.sin(t)
    _, r = ev("shift(v0, 0.5)", (t, y))
    k = t >= 0.5 + 1e-9
    assert np.allclose(r[k], np.sin(t[k] - 0.5), atol=1e-4)
    assert np.isnan(r[t < 0.49]).all()                         # before the record: missing
    _, r2 = ev("shift(v0, -0.5)", (t, y))
    assert np.allclose(r2[t <= 9.0], np.sin(t[t <= 9.0] + 0.5), atol=1e-4)


def test_unwrap_degrees_and_radians_with_a_gap():
    t = np.arange(0, 20, 0.1)
    ang = (t * 40.0 + 180) % 360 - 180
    ang[50] = np.nan
    _, r = ev("unwrap(v0)", (t, ang))
    ok = np.isfinite(r)
    assert np.allclose(np.diff(r[ok][60:]), 4.0, atol=1e-9)
    assert np.isnan(r[50])
    _, rr = ev("unwrap(v0, 2*pi)", (t, np.radians(ang)))
    assert np.allclose(rr[ok], np.radians(r[ok]), atol=1e-9)
    with pytest.raises(FormulaError, match="unwrap"):
        ev("unwrap(v0, 0)", (t, ang))


def test_demean_detrend():
    t = np.linspace(0, 10, 501) ** 1.3                         # uneven sample times
    y = 3.0 + 2.0 * t + np.sin(5 * t)
    y[7] = np.nan
    _, r = ev("detrend(v0)", (t, y))
    ok = np.isfinite(y)
    coef = np.polyfit(t[ok], y[ok], 1)
    assert np.allclose(r[ok], y[ok] - np.polyval(coef, t[ok]), atol=1e-9)
    assert np.isnan(r[7])
    _, m = ev("demean(v0)", (t, y))
    assert np.nanmean(m) == pytest.approx(0.0, abs=1e-12)


def test_bandpass_keeps_the_band():
    t = np.arange(0, 20, 0.001)
    lo, mid, hi = np.sin(2 * np.pi * 0.2 * t), np.sin(2 * np.pi * 5 * t), np.sin(2 * np.pi * 100 * t)
    _, r = ev("bandpass(v0, 2, 20)", (t, lo + mid + hi))
    core = (t > 3) & (t < 17)
    assert np.sqrt(np.mean((r[core] - mid[core]) ** 2)) < 0.05
    with pytest.raises(FormulaError, match="bandpass"):
        ev("bandpass(v0, 20, 2)", (t, mid))


def _ref_window(t, y, s, fn):
    out = np.full(len(y), np.nan)
    for i in range(len(t)):
        w = (t >= t[i] - s / 2 - 1e-9) & (t <= t[i] + s / 2 + 1e-9) & np.isfinite(y)
        if np.isfinite(y[i]) and w.any():
            out[i] = fn(y[w])
    return out


@pytest.mark.parametrize("name,fn", [("movmin", np.min), ("movmax", np.max), ("movstd", np.std)])
def test_moving_windows_against_a_loop(name, fn):
    rng = np.random.default_rng(3)
    t = np.cumsum(rng.uniform(0.005, 0.02, 600))               # uneven steps
    y = rng.normal(size=600) * 10 + 1000
    y[[40, 41, 300]] = np.nan
    _, r = ev(f"{name}(v0, 0.3)", (t, y))
    assert np.allclose(r, _ref_window(t, y, 0.3, fn), equal_nan=True, rtol=1e-9, atol=1e-7)
    with pytest.raises(FormulaError, match=name):
        ev(f"{name}(v0, 0)", (t, y))


def test_windows_do_not_reach_across_a_gap():
    t = np.r_[np.arange(0, 5, 0.01), np.arange(15, 20, 0.01)]
    y = np.r_[np.zeros(500), np.full(500, 100.0)]
    _, r = ev("movmax(v0, 30)", (t, y))
    assert np.all(r[:500] == 0) and np.all(r[500:] == 100)


def test_deadband_ratelimit_hyst():
    t = np.arange(0, 10, 0.01)
    x = np.linspace(-5, 5, len(t))
    _, d = ev("deadband(v0, 2)", (t, x))
    assert np.allclose(d, np.where(np.abs(x) <= 2, 0, x - np.sign(x) * 2))
    step = np.where(t >= 1, 10.0, 0.0)
    _, r = ev("ratelimit(v0, 2)", (t, step))
    assert np.max(np.abs(np.diff(r) / np.diff(t))) <= 2 + 1e-9
    assert r[np.searchsorted(t, 3.5)] == pytest.approx(5.0, abs=0.03)
    assert r[-1] == pytest.approx(10.0)
    s = np.sin(2 * np.pi * 0.5 * t)
    _, h = ev("hyst(v0, -0.5, 0.5)", (t, s))
    assert set(np.unique(h)) == {0.0, 1.0}
    up, down = int(np.argmax(s > 0.5)), int(np.argmax(s < -0.5))    # 1 from the rise above 0.5 to the fall below -0.5
    assert h[up - 1] == 0 and np.all(h[up:down] == 1) and h[down] == 0


def test_zero_crossings_per_second():
    t = np.arange(0, 20, 0.001)
    _, r = ev("zcr(v0, 4)", (t, np.sin(2 * np.pi * 3 * t + 0.1)))
    mid = (t > 3) & (t < 17)
    assert np.allclose(r[mid], 6.0, atol=0.3)                  # 3 Hz: six crossings a second


def test_envelope_of_an_am_signal():
    t = np.arange(0, 10, 0.001)
    env = 1 + 0.5 * np.sin(2 * np.pi * 0.3 * t)
    _, r = ev("envelope(v0)", (t, env * np.sin(2 * np.pi * 50 * t)))
    mid = (t > 1) & (t < 9)
    assert np.max(np.abs(r[mid] - env[mid])) < 0.03


def test_vectors_by_components():
    rng = np.random.default_rng(0)
    t = np.arange(0, 1, 0.01)
    a, b = rng.normal(size=(3, 100)), rng.normal(size=(3, 100))
    sigs = [(t, v) for v in (*a, *b)]
    _, d = ev("dot(v0, v1, v2, v3, v4, v5)", *sigs)
    assert np.allclose(d, np.sum(a * b, axis=0))
    c = np.cross(a.T, b.T).T
    for k, ax in enumerate("xyz"):
        assert np.allclose(ev(f"cross_{ax}(v0, v1, v2, v3, v4, v5)", *sigs)[1], c[k])
    cosang = np.sum(a * b, axis=0) / np.linalg.norm(a, axis=0) / np.linalg.norm(b, axis=0)
    # through the cosine (well conditioned), not against acos (which is not, near 0 and 180)
    assert np.allclose(np.cos(np.radians(ev("angle3(v0, v1, v2, v3, v4, v5)", *sigs)[1])), cosang, atol=1e-12)
    assert np.allclose(ev("norm3(v0, v1, v2)", *sigs)[1], np.linalg.norm(a, axis=0))
    assert np.allclose(ev("hypot(v0, v1)", *sigs)[1], np.hypot(a[0], a[1]))
    assert np.allclose(np.cos(np.radians(ev("angle3(1, 0, 0, v0, v1, v2)", *sigs)[1])), a[0] / np.linalg.norm(a, axis=0), atol=1e-12)
