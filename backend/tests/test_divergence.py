"""IV5: Where did the runs part - two runs lined up, the signals ranked by when A - B left its threshold, the chain,
the heat map's data (every sample counted), the ranges (whole, span, event) and the ways of lining up."""
import os

import numpy as np
import pytest

from svcore import divergence as dv
from svcore.example_data import make_param_change as mp

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "param_change"))
RNG = np.random.default_rng(11)


def _lag1(x, tau, dt):
    y = np.zeros_like(x)
    for i in range(1, len(x)):
        y[i] = y[i - 1] + (x[i - 1] - y[i - 1]) * dt / tau    # explicit Euler: one sample later
    return y


# ------------------------------------------------------------------ the analysis itself
def _th(ya, yb, floor=0.0):
    th = dv.threshold(ya, yb, ya, yb, ya - yb, None, 4.0, floor)
    return th["thr"], float(th["thr"].max()), th["noise"], th["range"], th["by"], th["regime"]


def test_the_threshold_comes_from_the_noise_or_from_how_finely_the_values_are_written():
    t = np.arange(0, 10, 0.01)
    quiet = np.sin(t)                                          # computed in memory: no noise, float64's precision
    thr, top, noise, _, by, regime = _th(quiet, quiet)
    assert regime == "noiseFree" and noise < 1e-12 and top < 1e-12 and by in ("noise", "resolution")
    four = np.round(quiet, 4)                                  # written with 4 decimals: steps of 1e-4
    m = np.array([0.003, 0.03, 0.3])
    assert np.allclose(dv._res_at(dv.resolution(four), m), 1e-4)            # fixed decimals: one step at any size
    thr, top, noise, _, by, regime = _th(four, four)
    # its rounding reads as a little white noise (0.29 step each): k x that or 1.5 steps, whichever is larger
    assert regime == "noiseFree" and top == pytest.approx(max(1.5e-4, 4 * noise)) and top < 2.5e-4
    sig = np.array([float(f"{v:.6g}") for v in 300 * quiet])  # 6 significant digits: finer where the value is small
    assert np.allclose(dv._res_at(dv.resolution(sig), np.array([250.0, 25.0, 2.5])), [1e-3, 1e-4, 1e-5])
    lv = dv.resolution(np.where(t > 5, 3.0, 1.0))                            # levels: exact, one level apart is real
    assert not len(lv[0]) and dv._res_at(lv, np.array([3.0]))[0] < 1e-6       # only the float's own precision
    f32 = quiet.astype(np.float32)
    assert dv.resolution(f32)[2] == pytest.approx(np.finfo(np.float32).eps)
    na, nb = np.sin(t) + RNG.normal(0, 0.1, len(t)), np.sin(t) + RNG.normal(0, 0.1, len(t))
    thr, top, noise, _, by, regime = _th(na, nb)
    assert regime == "measured" and by == "noise" and noise == pytest.approx(0.1 * np.sqrt(2), rel=0.2)
    assert 4 * noise <= top <= 1.6 * 4 * noise        # the local noise: never below the usual, here about it
    thr, top, _, rng, by, _ = _th(quiet, quiet, 0.01)                                     # the user's own knob
    assert by == "sensitivity" and top == pytest.approx(0.01 * rng)


def test_a_value_the_signal_rests_on_does_not_coarsen_its_step():
    """Manager's repro 1: a signal written with 4 decimals that reaches 10.0000 - the many samples at exactly 10 read
    "whole at 10" and made the step at that size 10 (threshold 20): a spike of 1.0 there was *same*. Distinct values,
    and a decade with too few of them inherits its step from the format: here 1e-4 at every size."""
    t = np.arange(0, 2000, 0.01)
    b = np.round(10 * np.sin(t / 37), 4)
    a = b.copy()
    i = int(np.searchsorted(t, 1234.57))
    a[i:i + 5] += 1.0
    assert np.allclose(dv._res_at(dv.resolution(b), np.array([0.5, 5.0, 10.0])), 1e-4)
    x = dv.divergence([("x", (t, a), (t, b))], 0, float(t[-1]), cols=200)["ranked"][0]
    assert x["t"] == pytest.approx(t[i], abs=1e-9) and x["threshold"] == pytest.approx(1.5e-4)
    heat = [v or 0 for v in x["heat"]]
    assert int(np.argmax(heat)) == int(t[i] / t[-1] * 200) and max(heat) > 1e3


def test_a_saturated_signal_keeps_its_written_step_at_every_size():
    """Manager's repro 2: 3 decimals, saturating at 0 and 100 (the threshold read 200). It stays 1.5 x 0.001 at every
    size, and the runs part where |A - B| first passes it."""
    t = np.arange(0, 2000, 0.01)

    def sig(g):
        return np.round(np.clip(g * 60 * np.sin(t / 50) + 60, 0, 100), 3)
    a, b = sig(1.01), sig(1.0)
    assert np.allclose(dv._res_at(dv.resolution(b), np.array([0.5, 5.0, 50.0, 100.0])), 1e-3)
    x = dv.divergence([("y", (t, a), (t, b))], 0, float(t[-1]), cols=50)["ranked"][0]
    assert x["threshold"] == pytest.approx(1.5e-3)
    over = np.abs(a - b) > 1.5e-3                              # two steps or more: more than rounding alone
    first = int(np.flatnonzero(over[:-2] & over[1:-1] & over[2:])[0])
    assert x["t"] == pytest.approx(t[first], abs=1e-9)


@pytest.mark.parametrize("rest", [0.0, 1.0, 100.0])
def test_resting_on_a_round_value_for_long_stretches(rest):
    t = np.arange(0, 600, 0.01)
    live = rest + 3 * np.sin(t / 7) * (np.sin(t / 60) > 0.3)          # rests on `rest` most of the time
    y = np.round(live, 4)
    assert np.allclose(dv._res_at(dv.resolution(y), np.array([abs(rest) + 0.5, max(abs(rest), 1.0)])), 1e-4)


def test_an_integer_signal_is_written_in_steps_of_one():
    rng = np.random.default_rng(1)
    counts = np.cumsum(rng.integers(-3, 4, 20000)).astype(float) + 500.0     # many distinct integers, some round
    assert np.allclose(dv._res_at(dv.resolution(counts), np.array([10.0, 100.0, 500.0])), 1.0)


def test_a_signal_flat_at_its_limit_most_of_the_run_is_read_where_it_lives():
    """A measured sensor saturated at its limit (exactly 1.0) for 90 % of the run, alive (noise 0.01) for 10 %: the
    noise, the regime and the usual scatter are read on the live part - nothing parts; a real step there is found."""
    t = np.arange(0, 60, 0.001)
    base = np.where(t < 54, 1.2, 1.2 - 0.1 * (t - 54)) + 0.1 * np.sin(3 * t) * (t >= 54)
    for adc in (False, True):
        rng = np.random.default_rng(7)

        def run(step):
            y = np.clip(base + rng.normal(0, 0.01, len(t)) + step * (t >= 57), None, 1.0)
            return np.round(y / 0.005) * 0.005 if adc else y
        a, b = run(0.0), run(0.0)
        r = dv.divergence([("x", (t, a), (t, b))], 0, 60, cols=20)
        assert not r["ranked"] and r["same"][0]["regime"] == "measured", adc
        a2 = a + 0.1 * (t >= 57)
        x = dv.divergence([("x", (t, a2), (t, b))], 0, 60, cols=20)["ranked"][0]
        assert abs(x["t"] - 57.0) <= x["tUncertainty"] + 0.01, adc
    # an ADC resting on one code (its noise under half a code: a flicker now and then) for 90 % of the run
    flick = np.where(t < 54, 0.5, 0.5 + 0.3 * np.sin(3 * (t - 54)))
    rng = np.random.default_rng(2)
    a, b = [np.round((flick + rng.normal(0, 0.003, len(t))) / 0.01) * 0.01 for _ in range(2)]
    assert not dv.divergence([("x", (t, a), (t, b))], 0, 60, cols=20)["ranked"]


def _owner_case(g, dt=0.01):
    """The owner's case (manager's review): a noise-free cascade - x = g u (a step at 2 s plus 0.2 sin 0.7 t), y lags x
    (0.5 s), pos = 50 x the integral of y, z lags pos (0.2 s); explicit Euler, each block one sample after the one before."""
    t = np.round(np.arange(0, 30, dt), 6)
    x = g * (np.where(t >= 2, 1.0, 0.0) + 0.2 * np.sin(0.7 * t))
    y, pos, z = np.zeros_like(t), np.zeros_like(t), np.zeros_like(t)
    for i in range(1, len(t)):
        y[i] = y[i - 1] + (x[i - 1] - y[i - 1]) * dt / 0.5
        pos[i] = pos[i - 1] + 50 * y[i - 1] * dt
        z[i] = z[i - 1] + (pos[i - 1] - z[i - 1]) * dt / 0.2
    return t, {"x": x, "y": y, "pos": pos, "z": z}


@pytest.mark.parametrize("g", [1.003, 1.05])
def test_a_noise_free_cascade_parts_where_it_truly_parts_in_its_order(g):
    """A 0.3 % change was *same* everywhere with a 1 % floor, and a 5 % one made pos part seconds after y (its range set
    the time). Noise-free, any difference is real: each signal parts at its first nonzero difference - x one sample
    after the start (sin 0 = 0), each next block one sample later - one group each (their order is the answer)."""
    t, a = _owner_case(g)
    _, b = _owner_case(1.0)
    r = dv.divergence([(n, (t, a[n]), (t, b[n])) for n in ("z", "pos", "y", "x")], 0, float(t[-1]), cols=100)
    true = {n: float(t[np.flatnonzero(a[n] != b[n])[0]]) for n in a}
    assert true == pytest.approx({"x": 0.01, "y": 0.02, "pos": 0.03, "z": 0.04})
    assert [x["name"] for x in r["ranked"]] == ["x", "y", "pos", "z"] and not r["same"]
    for x in r["ranked"]:
        assert x["t"] == pytest.approx(true[x["name"]], abs=1e-9)
    assert [x["group"] for x in r["ranked"]] == [0, 1, 2, 3]
    assert all(x["regime"] == "noiseFree" and x["tUncertainty"] == 0 for x in r["ranked"])
    by = {x["name"]: x for x in r["ranked"]}
    # x -> y keeps a lag (a step through a lag: one shift fits); pos -> z is a ramp on a ramp (any shift fits): the
    # order only, no lag; y -> pos goes through an integrator (another shape): no edge
    assert by["y"]["follows"]["name"] == "x" and by["y"]["follows"]["lag"] == pytest.approx(0.4, abs=0.1)
    assert by["z"]["follows"] == {"name": "pos", "lag": None, "r": pytest.approx(1.0, abs=1e-3)}
    assert "follows" not in by["pos"]
    assert max(r["ranked"][0]["heat"]) >= 1e3                 # noise-free: the ratio goes far past 1 (capped, finite)
    assert all(v is None or v <= dv.RATIO_CAP for x in r["ranked"] for v in x["heat"])


def test_a_difference_crossing_zero_at_the_spans_start_is_still_already_apart():
    t = np.arange(0, 20, 0.01)
    b = np.cos(3 * t)
    a = b + 5 * np.sin(t) + RNG.normal(0, 0.01, len(t))        # apart from the start; A - B crosses 0 at pi
    b = b + RNG.normal(0, 0.01, len(t))
    r = dv.divergence([("x", (t, a), (t, b))], 0, 20, span0=np.pi, cols=10)
    assert [x["name"] for x in r["already"]] == ["x"] and r["already"][0]["t"] < 0.5 and not r["ranked"]
    gone = np.where(t < 2, a, b + RNG.normal(0, 0.01, len(t)))   # apart only before 2 s, then the same: it came back
    r = dv.divergence([("x", (t, gone), (t, b))], 0, 20, span0=np.pi, cols=10)
    assert not r["already"] and [x["name"] for x in r["same"]] == ["x"]


# ------------------------------------------------------------------ measured recordings (manager's review, round 3)
def _measured(kind, seed=3, amp=0.05):
    """The same system recorded twice (dt 1 ms, 60 s), each run its own noise; nothing really different unless asked."""
    from scipy.signal import butter, lfilter
    rng = np.random.default_rng(seed)
    t = np.arange(0, 60, 0.001)
    base = np.sin(t / 3) + 0.3 * np.sin(2.1 * t)
    n = len(t)
    bb, aa = butter(2, 0.02)

    def col():
        return lfilter(bb, aa, rng.normal(0, 0.05, n))
    if kind == "white":
        a, b = base + rng.normal(0, 0.01, n), base + rng.normal(0, 0.01, n)
    elif kind == "drift":
        a, b = [base + np.cumsum(rng.normal(0, 2e-4, n)) + rng.normal(0, 0.002, n) for _ in range(2)]
    elif kind == "adc":
        a, b = [np.round((base + rng.normal(0, 0.004, n)) / 0.01) * 0.01 for _ in range(2)]
    elif kind == "phase":                                       # a noisier phase (20 - 35 s) in both runs alike
        sd = np.where((t > 20) & (t < 35), 0.03, 0.01)
        a, b = base + rng.normal(0, 1, n) * sd, base + rng.normal(0, 1, n) * sd
    elif kind == "oscillation":                                 # a vibration in A from 10 s (`amp`; the noise 0.01)
        a, b = base + rng.normal(0, 0.01, n) + amp * np.sin(8 * t) * (t > 10), base + rng.normal(0, 0.01, n)
    else:
        a, b = base + col(), base + col()
        if kind == "step":
            a = a + 0.05 * (t >= 30)
        elif kind == "ramp":
            a = a + 0.02 * np.clip((t - 20) / 10, 0, None)
    return dv.divergence([(kind, (t, a), (t, b))], 0, 60, cols=20)


@pytest.mark.parametrize("kind", ["white", "coloured", "adc"])
def test_a_measured_pair_with_nothing_different_stays_the_same(kind):
    """White noise, low-passed noise (an oversampled sensor) and an ADC's steps (its noise below one code): the noise is
    read from A - B itself, so none of them parts."""
    r = _measured(kind)
    assert not r["ranked"] and r["same"][0]["regime"] == "measured"


def test_no_false_spread_and_no_false_parting_over_eight_seeds():
    """Nothing different - white, low-passed and ADC noise, a noisier phase in both runs alike - never parts; two drifting
    sensors part by their level (a wander is not a vibration), never by the spread rule."""
    for seed in range(8):
        for kind in ("white", "coloured", "adc", "phase", "drift"):
            r = _measured(kind, seed)
            assert all(x.get("by") != "spread" for x in r["ranked"]), (kind, seed)
            if kind != "drift":
                assert not r["ranked"], (kind, seed, r["ranked"][0]["by"])


def test_a_vibration_in_one_run_parts_by_its_spread_where_it_starts():
    """5 x a run's noise, slower than the level's window (the running median follows it) and under 2 x the threshold
    (no spike): the spread rule finds it, at 10 s within its stated uncertainty."""
    x = _measured("oscillation", 5)["ranked"][0]
    assert x["by"] == "spread" and abs(x["t"] - 10.0) <= x["tUncertainty"] and 0.2 <= x["tUncertainty"] <= 0.5
    heat = x["heat"]                                            # 20 columns of 3 s: quiet before 10 s, past 1 after
    assert max(heat[:3]) < 1.0 and min(heat[4:]) > 1.0
    assert _measured("oscillation", 5, amp=0.03)["ranked"][0]["by"] == "spread"      # 3 x the noise: found
    assert not _measured("oscillation", 5, amp=0.01)["ranked"]                      # 1 x: not (not required)


def test_the_same_vibration_noise_free_parts_at_its_first_sample():
    t = np.arange(0, 60, 0.001)
    b = np.sin(t / 3) + 0.3 * np.sin(2.1 * t)
    a = b + 0.05 * np.sin(8 * t) * (t > 10)
    x = dv.divergence([("x", (t, a), (t, b))], 0, 60, cols=20)["ranked"][0]
    assert x["regime"] == "noiseFree" and x["t"] == pytest.approx(t[t > 10][0], abs=1e-9) and x["tUncertainty"] == 0


def test_a_real_step_in_coloured_noise_parts_at_it():
    for seed in range(8):
        x = _measured("step", seed)["ranked"][0]
        assert abs(x["t"] - 30.0) <= max(x["tUncertainty"], 0.01) and x["tUncertainty"] < 2.0 and x["up"], seed


def _noisy_with_the_signal(seed, step=0.0):
    """Noise that grows with the signal (multiplicative: 0.5 % of a value that swings 0.2 .. 10, plus a little white),
    the same system in both runs; optionally a real step of `step` in A at 40 s, where the noise is large."""
    rng = np.random.default_rng(seed)
    t = np.arange(0, 60, 0.001)
    y = 5.1 + 4.9 * np.sin(2 * np.pi * t / 30)
    a = y * (1 + 0.005 * rng.normal(size=len(t))) + rng.normal(0, 0.001, len(t)) + step * (t >= 40)
    b = y * (1 + 0.005 * rng.normal(size=len(t))) + rng.normal(0, 0.001, len(t))
    return dv.divergence([("x", (t, a), (t, b))], 0, 60, cols=20)


def test_noise_that_grows_with_the_signal_is_judged_where_it_is():
    """The usual noise is the calm stretch's (the signal near 0.2); the local noise follows it up to 25 x - nothing
    parts over 8 seeds, and a step of 6 x the large local noise, where it is large, is found there."""
    for seed in range(8):
        r = _noisy_with_the_signal(seed)
        assert not r["ranked"], (seed, r["ranked"][0]["by"], r["ranked"][0]["t"])
        x = _noisy_with_the_signal(seed, step=0.3)["ranked"][0]
        assert abs(x["t"] - 40.0) <= max(x["tUncertainty"], 0.01), seed


def test_a_slow_ramp_in_coloured_noise_is_found_after_it_starts_with_its_slowness_as_the_uncertainty():
    x = _measured("ramp")["ranked"][0]
    assert x["by"] == "level" and 20 < x["t"] < 40 and x["t"] - x["tUncertainty"] <= 25 and x["stay"] > 0.5


def test_two_drifting_sensors_part_but_not_at_a_confident_moment():
    """Two sensors that drift apart (a random walk each) do part; when is set by chance - the stated uncertainty says
    so (the level crept up from the start), it is no sharp event."""
    x = _measured("drift")["ranked"][0]
    assert x["by"] == "level" and x["tUncertainty"] >= 1.0          # a step's is about 0.15 s (half the window)


def test_partings_closer_than_their_uncertainty_are_one_group():
    r = dv.divergence([], 0, 1)
    assert r["groups"] == []
    ranked = [{"name": "a", "t": 1.0, "rate": 100.0, "tUncertainty": 0.0},
              {"name": "b", "t": 1.3, "rate": 100.0, "tUncertainty": 0.5},
              {"name": "c", "t": 2.0, "rate": 100.0, "tUncertainty": 0.1}]
    assert [g["names"] for g in dv.ties(ranked)] == [["a", "b"], ["c"]]


def test_one_vague_signal_does_not_tie_the_others():
    """WCH-1: a 1 Hz signal known to 12 .. 28 s made 19.99 .. 20.01 and 20.05 .. 21.23 "their order cannot be told"."""
    ranked = [{"name": "slow", "t": 20.0, "rate": 1.0, "tUncertainty": 8.0}, {"name": "cause", "t": 20.0, "rate": 100.0, "tUncertainty": 0.01},
              {"name": "effect", "t": 20.64, "rate": 100.0, "tUncertainty": 0.59}]
    assert [(g["names"], g.get("vague")) for g in dv.ties(ranked)] == [(["cause"], None), (["effect"], None), (["slow"], True)]
    assert ranked[0]["vague"] and [x["group"] for x in ranked] == [2, 0, 1]
    # noise free: the 1 Hz one is known to its own second only
    ranked = [{"name": "slow", "t": 20.0, "rate": 1.0}, {"name": "cause", "t": 20.0, "rate": 100.0}, {"name": "effect", "t": 20.41, "rate": 100.0}]
    assert [g["names"] for g in dv.ties(ranked)] == [["cause"], ["effect"], ["slow"]]
    # two that overlap alone are a tie, however wide one is: nothing says which was first
    ranked = [{"name": "slow", "t": 20.0, "rate": 1.0, "tUncertainty": 8.0}, {"name": "cause", "t": 20.0, "rate": 100.0, "tUncertainty": 0.01}]
    assert [g["names"] for g in dv.ties(ranked)] == [["slow", "cause"]]


def _sig6(a):
    return np.array([float(f"{v:.6g}") for v in a])


def test_rounding_to_six_digits_alone_never_parts_and_a_real_change_still_does():
    t, exact = _owner_case(1.0)
    r = dv.divergence([(n, (t, _sig6(v)), (t, v)) for n, v in exact.items()], 0, float(t[-1]), cols=20)
    assert not r["ranked"] and len(r["same"]) == 4 and all(x["thresholdFrom"] == "resolution" for x in r["same"])
    _, a = _owner_case(1.003)                                  # both written with 6 digits: the 0.3 % shows, in order
    r = dv.divergence([(n, (t, _sig6(a[n])), (t, _sig6(v))) for n, v in exact.items()], 0, float(t[-1]), cols=20)
    assert [x["name"] for x in r["ranked"]] == ["x", "y", "pos", "z"]
    assert r["ranked"][0]["t"] < 0.1 and r["ranked"][-1]["t"] < 2.0


def test_a_cascade_parts_in_its_order_ties_are_grouped_and_the_chain_follows_it():
    dt = 0.01
    t = np.arange(0, 30, dt)
    u = np.where(t >= 2, 1.0, 0.0)
    a, b = {"x": 1.1 * u}, {"x": u}
    a["y"], b["y"] = _lag1(a["x"], 0.5, dt), _lag1(b["x"], 0.5, dt)
    a["z"], b["z"] = _lag1(a["y"], 1.0, dt), _lag1(b["y"], 1.0, dt)
    a["x2"], b["x2"] = 2 * a["x"], 2 * b["x"]                 # parts with x: a tie
    a["w"] = b["w"] = np.cos(t)                               # the same in both
    pairs = [(n, (t, a[n]), (t, b[n])) for n in ("z", "w", "x2", "y", "x")]
    r = dv.divergence(pairs, 0, 30, cols=60)
    names = [x["name"] for x in r["ranked"]]
    assert names[:2] == ["x", "x2"] and names[2:] == ["y", "z"]
    assert r["ranked"][0]["t"] == pytest.approx(2.0, abs=0.011)
    assert r["ranked"][0]["group"] == r["ranked"][1]["group"] != r["ranked"][2]["group"]
    assert [x["name"] for x in r["same"]] == ["w"]
    by = {x["name"]: x for x in r["ranked"]}
    assert by["z"]["follows"]["name"] == "y" and by["z"]["follows"]["lag"] > 0
    assert by["y"]["follows"]["name"] in ("x", "x2")
    assert all(len(x["heat"]) == 60 for x in r["ranked"])
    assert by["x"]["up"] and by["x"]["atEnd"]["d"] == pytest.approx(0.1, rel=1e-3)
    assert "_diff" not in by["x"]


def test_the_needle_one_short_spike_in_a_long_run_is_found_and_in_the_heat_map():
    n = 1_000_000
    t = np.arange(n) * 1e-3                                   # 1000 s at 1 kHz
    base = np.sin(t / 50.0)
    b = base + RNG.normal(0, 0.01, n)
    a = base + RNG.normal(0, 0.01, n)
    at = 731_234
    a[at:at + 4] += 1.0                                       # four samples apart, in a million
    a[200_001] += 0.8                                         # one sample alone: not parted (persist 3), still drawn
    r = dv.divergence([("x [m]", (t, a), (t, b))], 0.0, float(t[-1]), cols=500)
    x = r["ranked"][0]
    assert x["t"] == pytest.approx(t[at], abs=1e-9) and x["stay"] < 1e-4
    heat = np.array([np.nan if v is None else v for v in x["heat"]])
    col = lambda s: int(s / t[-1] * 500)                      # noqa: E731
    assert x["regime"] == "measured" and x["by"] == "spike" and x["tUncertainty"] == 0
    assert heat[col(t[at])] > 5 and heat[col(t[200_001])] > 5
    others = np.delete(heat, [col(t[at]), col(t[200_001])])
    assert np.nanmax(others) < 1.0          # 1 = a rule fires: the noise alone never reaches it
    assert x["peak"]["t"] == pytest.approx(t[at], abs=0.005)
    # the A-over-B picture keeps the spike too (min / max per bucket)
    assert max(v for v in x["sparkA"]["y"] if v is not None) > 1.5 > max(v for v in x["sparkB"]["y"] if v is not None)


def test_the_needle_in_a_noise_free_run_too():
    n = 1_000_000
    t = np.arange(n) * 1e-3
    b = np.sin(t / 50.0) + 0.1 * np.sin(t)
    a = b.copy()
    at = 731_234
    a[at:at + 4] += 1e-6                                      # four samples, a millionth apart
    r = dv.divergence([("x", (t, a), (t, b))], 0.0, float(t[-1]), cols=500)
    x = r["ranked"][0]
    assert x["regime"] == "noiseFree" and x["t"] == pytest.approx(t[at], abs=1e-9) and x["tUncertainty"] == 0
    heat = np.array([np.nan if v is None else v for v in x["heat"]])
    assert np.nanargmax(heat) == int(t[at] / t[-1] * 500) and np.nanmax(np.delete(heat, np.nanargmax(heat))) < 1.0


def test_an_angle_is_compared_the_short_way_round():
    t = np.arange(0, 20, 0.02)
    yb = np.mod(60 * t + 30 * np.sin(t), 360)                # 0 .. 360 against -180 .. 180: the same angles
    ya = np.where(yb > 180, yb - 360, yb)
    r = dv.divergence([("ATT.Yaw [deg]", (t, ya), (t, yb))], 0, 20, cols=10)
    assert [x["name"] for x in r["same"]] == ["ATT.Yaw [deg]"] and r["same"][0]["period"] == 360


def test_constants_and_clocks_are_left_out_with_the_reason():
    t = np.arange(0, 10, 0.1)
    r = dv.divergence([("v", (t, np.full(len(t), 5.0)), (t, np.full(len(t), 5.0))),
                       ("kp", (t, np.full(len(t), 2.0)), (t, np.full(len(t), 2.5))),
                       ("clock", (t, t.copy()), (t, t.copy()))], 0, 10, cols=5)
    sk = {x["name"]: x for x in r["skipped"]}
    assert sk["v"]["skip"] == "constant" and sk["clock"]["skip"] == "counter"
    assert sk["kp"]["skip"] == "constantDiffers" and sk["kp"]["a"] == pytest.approx(2.0) and sk["kp"]["b"] == pytest.approx(2.5)
    assert not r["ranked"] and not r["same"]


# ------------------------------------------------------------------ noise both runs share (the manager's probe)
SHARED_N = 50000
SHARED_T = np.arange(SHARED_N) * 0.01


def _walk(seed):
    """A noisy-looking signal, written with 6 decimals: a random walk of steps 0.01 (its own white noise reads ~0.005)."""
    return np.round(np.cumsum(np.random.default_rng(seed).normal(0, 1, SHARED_N)) * 0.01, 6)


def _one(a, b):
    r = dv.divergence([("s", (SHARED_T, a), (SHARED_T, b))], 0, float(SHARED_T[-1]), cols=20)
    return (r["ranked"] + r["same"])[0]


@pytest.mark.parametrize("gain", [1.01, 1.001])
def test_two_runs_with_the_same_noise_and_a_gain_part_at_their_first_samples(gain):
    """B = A x gain, exactly, on a noisy-looking signal (a seeded noise model, one parameter changed) was *same*: the
    threshold was 4 x sqrt(nA^2 + nB^2) = 0.030 as if the noises were independent, above all of A - B. The noise that
    counts is A - B's: the shared noise cancels, and what is left of it (A x (1 - gain)) is the gain on it - a real
    difference. B - A = (gain - 1) A, which passes 1.5 rounding steps as soon as |A| does 1.5e-6 / (gain - 1): at the
    very first samples (A starts within a step or two of 0.01 from 0) - parts there, exactly, every seed."""
    for seed in range(8):
        a = _walk(seed)
        b = np.round(gain * a, 6)
        x = _one(a, b)
        d = np.abs(a - b) > 1.5e-6 * (1 + 1e-6)
        true = next(i for i in range(len(d)) if d[i:i + 3].all())
        assert x["status"] == "parted" and x["regime"] == "noiseFree", (seed, x["status"], x["regime"])
        assert x["t"] == pytest.approx(SHARED_T[true], abs=1e-9) and x["t"] <= 0.05 and x["tUncertainty"] == 0, seed
        assert x["noise"] < 1e-6                                # the rounding of A - B, not the runs' 0.005


def test_shared_noise_and_a_real_step_in_one_run_parts_at_the_step():
    """The same noise in both runs (white about a sine; a random walk) and a step of 0.05 in B at 300 s: A - B is the
    step and nothing else - it parts at its sample, with no uncertainty."""
    base = np.sin(2 * np.pi * SHARED_T / 60)
    for seed in range(8):
        noisy = np.round(base + np.random.default_rng(100 + seed).normal(0, 0.05, SHARED_N), 6)
        for a in (noisy, _walk(seed)):
            x = _one(a, np.round(a + 0.05 * (SHARED_T >= 300), 6))
            assert x["status"] == "parted" and x["t"] == pytest.approx(300.0, abs=1e-9) and x["tUncertainty"] == 0, seed


def test_shared_noise_and_nothing_different_stays_the_same():
    """B = A exactly, or A written again with fewer digits (4, 3): the same."""
    base = np.sin(2 * np.pi * SHARED_T / 60)
    for seed in range(8):
        noisy = np.round(base + np.random.default_rng(100 + seed).normal(0, 0.05, SHARED_N), 6)
        for a in (noisy, _walk(seed)):
            for b in (a.copy(), np.round(a, 4), np.round(a, 3)):
                assert _one(a, b)["status"] == "same", seed


@pytest.mark.parametrize("shared, own", [(1.0, 0.1), (0.1, 1.0)])
def test_partly_shared_noise_is_judged_by_the_part_that_is_not(shared, own):
    """Each run = shared noise + its own independent noise (a tenth of it; and the reverse): nothing different is the
    same over 8 seeds; a step of 6 x the independent part of A - B (sqrt 2 x a run's own) is found at it - with the old
    threshold from the runs' whole noise it was under the noise when the shared part dominates."""
    base = np.sin(2 * np.pi * SHARED_T / 60)
    own_d = own * 0.05 * np.sqrt(2)
    for seed in range(8):
        rng = np.random.default_rng(200 + seed)
        c = shared * rng.normal(0, 0.05, SHARED_N)
        a, b = base + c + own * rng.normal(0, 0.05, SHARED_N), base + c + own * rng.normal(0, 0.05, SHARED_N)
        assert _one(a, b)["status"] == "same", seed
        x = _one(a + 6 * own_d * (SHARED_T >= 300), b)
        assert x["status"] == "parted" and abs(x["t"] - 300.0) <= max(x["tUncertainty"], 0.01), seed


def test_independent_noise_reads_the_same_from_a_minus_b():
    """The rule is one: A - B's own white noise is sqrt(nA^2 + nB^2) when the runs' noises are independent (the k-th
    differences of two independent noises add their variances) - within the estimate's chance of the old value."""
    rng = np.random.default_rng(7)
    t = np.arange(0, 60, 0.001)
    base = np.sin(t / 3)
    a, b = base + rng.normal(0, 0.01, len(t)), base + rng.normal(0, 0.03, len(t))
    wd, _ = dv.d_noise(a, b, a, b, a - b, dv._noise(a), dv._noise(b))
    assert wd == pytest.approx(float(np.hypot(dv._noise(a), dv._noise(b))), rel=0.02)
    assert wd == pytest.approx(np.hypot(0.01, 0.03), rel=0.03)
    # a measurement against its noise-free model on one grid: nothing is shared (their fast variations do not
    # correlate), so the measurement's noise is all of A - B's - no gain is taken out, nothing parts
    for seed in range(8):
        noisy = base + np.random.default_rng(seed).normal(0, 0.01, len(t))
        x = dv.divergence([("m", (t, noisy), (t, base))], 0, 60, cols=20)["same"][0]
        assert x["regime"] == "measured" and x["noise"] == pytest.approx(0.01, rel=0.05), seed


# ------------------------------------------------------------------ the example and the route
def test_the_example_is_what_its_generator_writes(tmp_path):
    mp.main(str(tmp_path))
    for f in mp.FILES:
        assert (tmp_path / f).read_bytes() == open(os.path.join(EX, f), "rb").read()


def _post(body):
    from fastapi.testclient import TestClient
    from app.main import app
    return TestClient(app).post("/api/divergence", json=body)


@pytest.fixture
def pair():
    from app.store import store
    ra = store.open_file(os.path.join(EX, "pump_kt055.csv"), {}).id
    rb = store.open_file(os.path.join(EX, "pump_kt050.csv"), {}).id
    yield ra, rb
    store.remove(ra)
    store.remove(rb)


def _bare(n):
    return n.split(" [")[0]


def test_the_example_the_signal_nearest_the_parameter_first_the_chain_in_the_models_order(pair):
    ra, rb = pair
    r = _post({"runsA": [ra], "runsB": [rb], "cols": 200}).json()
    assert r["shift"] == pytest.approx(0) and r["range"]["kind"] == "whole"
    assert [_bare(x["name"]) for x in r["ranked"]] == mp.ORDER
    assert r["ranked"][0]["t"] == pytest.approx(3.0, abs=0.021) and r["ranked"][0]["up"]
    ts = [x["t"] for x in r["ranked"]]
    gs = [x["group"] for x in r["ranked"]]
    assert ts == sorted(ts) and gs == sorted(gs)
    # each one follows the one before it in the model (with its lag where the lag is one number)
    for p, q in zip(r["ranked"], r["ranked"][1:]):
        assert q["follows"]["name"] == p["name"] and (q["follows"]["lag"] is None or q["follows"]["lag"] > 0)
    # the measured ones rise slowly through their threshold: an uncertain time, and ties where they overlap
    assert all(y["tUncertainty"] > 0.3 for y in r["ranked"][1:]) and len(set(gs)) >= 2
    # WCH-1: the order is told pair by pair - two of one group have windows that overlap, and a new group begins only with one
    # whose window begins after another's of the group before it ended (three groups were told here, of windows that overlapped)
    win = lambda x: (x["t"] - x["tUncertainty"], x["t"] + x["tUncertainty"])                                 # noqa: E731
    for i, p in enumerate(r["ranked"]):
        for q in r["ranked"][i + 1:]:
            if q["group"] == p["group"]:
                assert win(q)[0] <= win(p)[1], (p["name"], q["name"])
    for g in set(gs) - {0}:
        first = next(x for x in r["ranked"] if x["group"] == g)
        assert any(win(first)[0] > win(p)[1] for p in r["ranked"] if p["group"] == g - 1)
    assert {_bare(x["name"]) for x in r["same"]} == {"cmd.current", "ambient.temp"}
    sk = {_bare(x["name"]): x["skip"] for x in r["skipped"]}
    assert sk == {"supply.voltage": "constant", "param.kt": "constantDiffers"}
    x = r["ranked"][0]
    assert x["idA"] == f"{ra}/{x['name']}" and x["idB"] == f"{rb}/{x['name']}"
    assert len(x["heat"]) == 200 and x["sparkA"]["t"] and x["sparkB"]["y"]
    # the torque is computed (no noise): its written digits set its threshold; the measured ones by their noise
    assert x["thresholdFrom"] == "resolution" and {y["thresholdFrom"] for y in r["ranked"][1:]} == {"noise"}
    assert x["regime"] == "noiseFree" and x["tUncertainty"] == 0 and {y["regime"] for y in r["ranked"][1:]} == {"measured"}
    assert r["settings"]["floor"] == 0 and r["heatScale"] == {"log": True, "lo": 0.1, "hi": 1000.0, "cap": dv.RATIO_CAP}
    assert r["onlyA"] == [] and r["onlyB"] == []


def test_a_span_lists_the_ones_already_apart_at_its_start(pair):
    ra, rb = pair
    whole = {x["name"]: x["t"] for x in _post({"runsA": [ra], "runsB": [rb]}).json()["ranked"]}
    r = _post({"runsA": [ra], "runsB": [rb], "range": "span", "t0": 5.0, "t1": 30.0, "cols": 50}).json()
    assert r["range"]["t0"] == pytest.approx(5.0) and r["range"]["t1"] == pytest.approx(30.0)
    already = [_bare(x["name"]) for x in r["already"]]
    assert already == ["motor.torque", "shaft.speed", "pump.flow"]
    assert all(x["t"] == pytest.approx(whole[x["name"]]) for x in r["already"])       # with when they parted
    assert [_bare(x["name"]) for x in r["ranked"]] == ["line.pressure", "tank.level"]


def test_an_event_ranks_only_what_parted_before_it(pair):
    ra, rb = pair
    r = _post({"runsA": [ra], "runsB": [rb], "range": "event", "event": 5.0}).json()
    assert [_bare(x["name"]) for x in r["ranked"]] == ["motor.torque", "shaft.speed", "pump.flow"]
    assert r["range"]["t1"] == pytest.approx(5.0) and r["range"]["eventA"] == pytest.approx(5.0)
    later = {_bare(x["name"]): x for x in r["same"]}
    assert {"line.pressure", "tank.level"} <= set(later)
    assert r["ranked"][0]["atEvent"]["ratio"] > 1 and later["cmd.current"]["atEvent"]["d"] == pytest.approx(0)


def _write(path, cols):
    names = list(cols)
    fmt = lambda v: v if isinstance(v, str) else f"{v:.6g}"   # noqa: E731
    rows = [",".join(names)] + [",".join(fmt(cols[n][i]) for n in names) for i in range(len(cols["time"]))]
    path.write_bytes(("\n".join(rows) + "\n").encode())
    return str(path)


@pytest.fixture
def late(tmp_path):
    """B as the example's kt = 0.050 run on a clock that starts at 100 s; A the kt = 0.055 run started 1 s late (one
    second of its idle state first) on a clock from 0. A phase column says when each one runs."""
    from app.store import store
    a, b = mp.run(0.055, 1), mp.run(0.050, 2)
    pad = 50                                                    # 1 s at 50 Hz
    a = {n: (np.r_[np.arange(pad) / mp.RATE, v + 1.0] if n == "time" else np.r_[np.full(pad, v[0]), v]) for n, v in a.items()}
    b["time"] = b["time"] + 100.0
    for c in (a, b):
        c["phase"] = np.where(c["cmd.current [A]"] > 0, "RUN", "IDLE")
    ra = store.open_file(_write(tmp_path / "a.csv", a), {}).id
    rb = store.open_file(_write(tmp_path / "b.csv", b), {}).id
    yield ra, rb
    store.remove(ra)
    store.remove(rb)


def test_the_ways_of_lining_up(late):
    ra, rb = late
    names = ["cmd.current [A]", "motor.torque [N*m]"]
    r = _post({"runsA": [ra], "runsB": [rb], "signals": names}).json()                 # from the start
    assert r["shift"] == pytest.approx(-100)
    assert {_bare(x["name"]) for x in r["ranked"]} == {"cmd.current", "motor.torque"}   # A is 1 s late: both part
    assert r["ranked"][0]["t"] == pytest.approx(103.0, abs=0.021)
    assert r["ranked"][0]["tA"] == pytest.approx(3.0, abs=0.021)
    r = _post({"runsA": [ra], "runsB": [rb], "signals": names, "align": "auto", "alignSignal": "cmd.current [A]"}).json()
    assert r["shift"] == pytest.approx(-99, abs=0.01) and r["alignSignal"] == "cmd.current [A]"
    assert [_bare(x["name"]) for x in r["ranked"]] == ["motor.torque"]                 # lined up: only kt shows
    assert [_bare(x["name"]) for x in r["same"]] == ["cmd.current"]
    r = _post({"runsA": [ra], "runsB": [rb], "signals": names, "align": "state", "state": "phase", "stateAt": 110}).json()
    assert r["shift"] == pytest.approx(-99, abs=0.021) and r["state"]["text"] == "RUN"
    assert [_bare(x["name"]) for x in r["ranked"]] == ["motor.torque"]
    r = _post({"runsA": [ra], "runsB": [rb], "signals": names, "align": "aligned"})        # as shown: no overlap
    assert r.status_code == 400 and "do not overlap" in r.json()["detail"]


def test_what_the_route_refuses(pair):
    ra, rb = pair
    assert _post({"runsA": [ra], "runsB": [rb], "range": "span", "t0": 5}).status_code == 400
    assert _post({"runsA": [ra], "runsB": [rb], "range": "event"}).status_code == 400
    assert _post({"runsA": [ra], "runsB": [rb], "align": "sideways"}).status_code == 400
    assert _post({"runsA": [ra], "runsB": ["nope"]}).status_code == 404
    assert _post({"runsA": [ra], "runsB": [rb], "signals": ["nothing"]}).status_code == 400


# ------------------------------------------------------------------ states compared by their texts
def test_a_state_is_compared_by_its_texts_not_its_codes():
    """Two files code the same texts differently (A: 0 = OK, 1 = DEGRADED; B: 0 = DEGRADED, 1 = OK, 2 = LOST): the same
    texts are *same*; a different text at 30 s parts there. And two files sharing codes for different texts part."""
    from svcore.investigate import Source
    from svcore.investigate_runs import PartedRequest, where_parted
    t = np.round(np.arange(0, 40, 0.01), 6)
    ok_a = (t >= 20).astype(float)                                  # A's codes: OK until 20, then DEGRADED
    ok_b = 1.0 - ok_a                                               # B's codes for the same texts
    la, lb = {0: "OK", 1: "DEGRADED"}, {0: "DEGRADED", 1: "OK", 2: "LOST"}

    def parted(ya, yb, la, lb):
        runs = {"a": {"mode": (t, ya), "x": (t, np.sin(t))}, "b": {"mode": (t, yb), "x": (t, np.sin(t))}}
        labels = {("a", "mode"): la, ("b", "mode"): lb}
        src = Source(signal=lambda sid: runs[sid.split("/")[0]][sid.split("/", 1)[1]],
                     signals=lambda rid: {n: labels.get((rid, n)) for n in runs[rid]} if rid in runs else None,
                     span=lambda rid: (0.0, float(t[-1])))
        return where_parted(src, PartedRequest(runsA=["a"], runsB=["b"]))
    r = parted(ok_a, ok_b, la, lb)
    assert not r["ranked"] and "mode" in [x["name"] for x in r["same"]]
    lost_b = np.where(t >= 30, 2.0, ok_b)                           # B is LOST from 30 s, A still DEGRADED
    r = parted(ok_a, lost_b, la, lb)
    assert [x["name"] for x in r["ranked"]] == ["mode"] and r["ranked"][0]["t"] == pytest.approx(30.0, abs=0.011)
    # the same codes for different texts: apart from the start
    r = parted(ok_a, ok_a, la, {0: "STANDBY", 1: "DEGRADED"})
    assert r["ranked"] and r["ranked"][0]["t"] == pytest.approx(0.0, abs=0.011)


# ------------------------------------------------------------------ the timing resolution of two grids
def _two_grids(delay=0.0, height=1.0, noise=0.0, seed=0):
    """One step command recorded on two grids (A every 2 ms, B every 10 ms; B's samples straddle the step): the same
    step, or B's `delay` s later, or of another `height`; optionally each run its own noise."""
    rng = np.random.default_rng(seed)
    ta, tb = np.round(np.arange(0, 5, 0.002), 6), np.round(np.arange(0.005, 5, 0.01), 6)
    a = np.where(ta >= 1.001, 1.0, 0.0) + 0.3 * np.sin(ta)
    b = np.where(tb >= 1.001 + delay, height, 0.0) + 0.3 * np.sin(tb)
    if noise:
        a, b = a + rng.normal(0, noise, len(ta)), b + rng.normal(0, noise, len(tb))
    return dv.divergence([("u", (ta, a), (tb, b))], 0.005, 4.995, cols=20)


def test_a_step_on_two_grids_is_no_parting_unless_its_time_or_height_differs():
    """Linear interpolation of the coarser grid ramps over the interval where the finer one has already stepped: the
    full step height for a few samples - the timing resolution of the recordings, not a difference."""
    for noise in (0.0, 0.01):
        r = _two_grids(noise=noise)
        assert not r["ranked"], (noise, r["ranked"][0]["t"], r["ranked"][0]["by"])
        x = _two_grids(delay=0.05, noise=noise)["ranked"][0]          # B steps 5 of its samples later
        assert abs(x["t"] - 1.002) <= max(x["tUncertainty"], 0.011), noise
        x = _two_grids(height=1.2, noise=noise)["ranked"][0]          # the same time, another height
        assert abs(x["t"] - 1.002) <= max(x["tUncertainty"], 0.011) and not x["up"], noise


def test_the_homework_pair_the_same_command_on_two_grids_and_its_answer_parts():
    from app.store import Store
    ex = os.path.join(os.path.dirname(EX), "homework")
    st = Store()
    ra, rb = st.open_file(os.path.join(ex, "step_sim.mat")).id, st.open_file(os.path.join(ex, "step_measured.csv")).id
    pairs = [(n, st.signal(f"{ra}/{n}"), st.signal(f"{rb}/{n}")) for n in ("u", "y")]
    r = dv.divergence(pairs, 0, 5, cols=20)
    assert [x["name"] for x in r["ranked"]] == ["y"] and [x["name"] for x in r["same"]] == ["u"]


# ------------------------------------------------------------------ the unknowns pass's findings (iv-fix-a)
def test_values_of_1e300_and_1e_300_part_without_a_numeric_warning():
    """U5: the float32 test and the decimal steps at 1e300 overflowed (a RuntimeWarning on every question); the shift's
    match squared such values. Scaled values part where they part, and nothing is printed."""
    import warnings
    t = np.round(np.arange(0, 60, 0.01), 9)
    for sc in (1e300, 1e-300):
        a = (np.sin(t) + np.random.default_rng(0).normal(0, 0.01, len(t))) * sc      # noisy: the measured rules too
        b = a.copy()
        b[3000:] *= 1.001
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            r = dv.divergence([("x", (t, a), (t, b))], 0, 60, cols=10)
            from svcore.time_shift import vote
            vote("x", (t, a), (t, np.roll(a, 7)))
        assert r["ranked"][0]["t"] == pytest.approx(30.0)


def test_float32_is_told_only_from_more_than_a_few_levels():
    """U6: two levels that happen to be float32-exact (1e6, 1000001) are no evidence of float32 storage: the other run's
    1000001.1 is a real difference (a float32 recording of many values is still read at float32's precision)."""
    t = np.round(np.arange(0, 60, 0.01), 9)
    assert dv.resolution(np.where(t >= 3, 1.0, 0.0) + 1e6)[2] == np.finfo(np.float64).eps
    assert dv.resolution((np.sin(t) * 1e3).astype(np.float32).astype(np.float64))[2] == np.finfo(np.float32).eps
    a, b = np.where(t >= 3, 1.0, 0.0) + 1e6, np.where(t >= 3, 1.1, 0.0) + 1e6
    assert dv.divergence([("x", (t, a), (t, b))], 0, 60, cols=10)["ranked"][0]["t"] == pytest.approx(3.0)


def test_a_gap_in_one_run_is_no_data_not_a_straight_line():
    """W10: 5 s with no samples in B (rows cut out) is no data for every rule, the noise and the heat map - never the
    straight line across it; the item says where (`gaps`); a real parting after the gap is still found where it is."""
    t = np.round(np.arange(0, 60, 0.01), 9)
    y = np.sin(t) + 0.5 * np.sin(7.3 * t)                      # it moves a lot inside the gap
    keep = (t < 30) | (t > 35)
    r = dv.divergence([("x", (t, y), (t[keep], y[keep]))], 0, 60, cols=60)
    x = r["same"][0]
    assert x["gaps"] == [{"run": "B", "t0": pytest.approx(29.99), "t1": pytest.approx(35.01)}]
    assert x["heat"][31:35] == [None] * 4 and x["heat"][29] is not None and x["heat"][36] is not None
    b = y + 0.2 * (t >= 40)
    x = dv.divergence([("x", (t, y), (t[keep], b[keep]))], 0, 60, cols=60)["ranked"][0]
    assert x["t"] == pytest.approx(40.0)
    rng = np.random.default_rng(2)                              # with noise: the noise is not read across the hole
    a, b = y + rng.normal(0, 0.01, len(t)), y + rng.normal(0, 0.01, len(t))
    assert not dv.divergence([("x", (t, a), (t[keep], b[keep]))], 0, 60, cols=10)["ranked"]


def test_what_is_a_gap_is_read_from_the_runs_own_sampling():
    """A hole is many of the run's usual steps AND twice its 99th-percentile step: one dropped sample, Poisson-like
    sampling, bursts with idle time between them are no gaps; 5 s without a sample at 100 Hz is."""
    rng = np.random.default_rng(0)
    t = np.round(np.arange(0, 60, 0.01), 9)
    assert not len(dv.gaps(np.delete(t, [100, 2000, 2001])))
    assert not len(dv.gaps(np.sort(rng.uniform(0, 60, 6000))))
    burst = np.concatenate([k * 0.01 + np.arange(10) * 8.7e-5 for k in range(3000)])
    assert not len(dv.gaps(burst))
    assert dv.gaps(t[(t < 30) | (t > 35)]).tolist() == [[pytest.approx(29.99), pytest.approx(35.01)]]


def _two_rates(fine, slow, b_extra=lambda t: 0.0, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    ta, tb = np.round(np.arange(0, 60, fine), 9), np.round(np.arange(0, 60, slow), 9)

    def f(t):
        return np.round(np.sin(2 * t) + 0.3 * np.sin(0.7 * t), 6)
    a = f(ta) + rng.normal(0, noise, len(ta)) if noise else f(ta)
    b = (f(tb) + rng.normal(0, noise, len(tb)) if noise else f(tb)) + b_extra(tb)
    return dv.divergence([("x", (ta, a), (tb, b))], 0, 60, cols=10)


def test_one_signal_at_two_rates_is_the_same_by_every_rule_and_a_real_change_still_parts():
    """W5: the two-grids rule holds for every rule. A curve a 5 Hz run cannot follow (sin 2t: 15 samples a period) is
    noise-free when read at the slow run's samples (`at_coarse`), compared there (between two of them the fast run shows
    what the slow one cannot); a measured pair's level compares the timed difference. A real step or gain change in the
    slow run parts at its sample."""
    for fine, slow in ((0.01, 0.2), (0.04, 0.4)):
        x = _two_rates(fine, slow)["same"][0]
        assert x["regime"] == "noiseFree"
        for seed in range(3):
            assert not _two_rates(fine, slow, noise=0.001, seed=seed)["ranked"], (fine, slow, seed)
    assert _two_rates(0.01, 0.2, lambda t: 0.5 * (t >= 30))["ranked"][0]["t"] == pytest.approx(30.0)
    # a gain change shows once it is beyond what one step of the fast run moves the curve (two recorders' moments are
    # not lined up closer): 5 % of sin 2t against 2 x 0.01 s of its slope
    assert _two_rates(0.01, 0.2, lambda t: 0.05 * np.sin(2 * t) * (t >= 30))["ranked"][0]["t"] == pytest.approx(30.2, abs=0.21)  # within 2 slow samples
    for seed in range(3):
        x = _two_rates(0.01, 0.2, lambda t: 0.1 * (t >= 30), noise=0.01, seed=seed)["ranked"][0]
        assert abs(x["t"] - 30.0) <= max(x["tUncertainty"], 0.2)


def test_a_corner_between_a_slow_runs_samples_is_allowed_for():
    """A commanded profile's corner between two samples of the slower run (slopes change at one moment): the line
    between its samples misses the corner by dd0 dd1 / (dd0 + dd1) <= the smaller second difference."""
    t, tt = np.round(np.arange(0, 2, 0.04), 9), np.round(np.arange(0, 2, 0.4), 9)
    y = np.where(t < 1.06, t, 2.12 - t)                          # a peak at 1.06, between 0.8 and 1.2
    lo, hi = dv._between(t, tt, np.where(tt < 1.06, tt, 2.12 - tt))
    assert np.all(y <= hi + 1e-12) and np.all(y >= lo - 1e-12)


def test_the_example_flights_at_25_and_5_hz_do_not_part_on_their_identical_commands():
    """copter_flight.bin (25 Hz) against folder_of_flights/X8-A_2026-09-02.bin (5 Hz): the same commanded profile -
    RATE.RDes, RATE.PDes, ATT.DesPitch, CTUN.CRt / DCRt, CTUN.ThO were 'parted' though equal at every slow sample."""
    from signalviewer.investigation import open_files
    from svcore.investigate_runs import PartedRequest, where_parted
    ex = os.path.normpath(os.path.join(EX, ".."))
    st, (ra, rb) = open_files([os.path.join(ex, "copter_flight.bin"), os.path.join(ex, "folder_of_flights", "X8-A_2026-09-02.bin")])
    names = ["RATE.RDes [deg/s]", "RATE.PDes [deg/s]", "ATT.DesPitch [deg]", "CTUN.CRt [m/s]", "CTUN.DCRt [m/s]", "CTUN.ThO"]
    res = where_parted(st._source(), PartedRequest(runsA=[ra._id], runsB=[rb._id], signals=names))
    assert not res["ranked"] and sorted(x["name"] for x in res["same"]) == sorted(names)


def test_runs_equal_while_they_move_are_noise_free_and_part_where_they_differ():
    """W4: values that jump by their whole range at every sample (bytes, ids) read as a noise as large as the signal,
    and the threshold went above the whole range (302 / 630 on bytes 0..255). Runs that carried the same values while
    they moved, for a fifth of the samples, have no noise of A - B: compared sample by sample, they part where they
    differ. Two runs that share no variation at all are said to be: `onlyNoise` when each is nothing but
    noise about one level, else `unrelated` - their 'same' is of level and spread, never left unsaid."""
    t = np.round(np.arange(0, 60, 0.01), 9)
    rng = np.random.default_rng(1)
    a = rng.integers(0, 256, len(t)).astype(float)
    b = a.copy()
    b[3000:] = rng.integers(0, 256, len(t) - 3000)
    x = dv.divergence([("byte", (t, a), (t, b))], 0, 60, cols=10)["ranked"][0]
    assert x["regime"] == "noiseFree" and x["t"] == pytest.approx(30.0) and x["threshold"] < 255
    floor = dv.divergence([("n", (t, rng.normal(0, 1, len(t))), (t, rng.normal(0, 1, len(t))))], 0, 60, cols=10)
    assert not floor["ranked"] and floor["same"][0]["onlyNoise"] and "unrelated" not in floor["same"][0]
    assert not {"unrelated", "onlyNoise"} & set(_measured("white")["same"][0])      # a course both runs share: neither word


@pytest.mark.parametrize("pair", [("channel", "link_run1.csv", "link_run2.csv"),
                                  ("serial_link", "link_tx_rx.csv", "link_tx_rx_day2.csv")])
def test_the_example_byte_streams_part_where_their_bytes_differ(pair):
    from signalviewer.investigation import open_files
    from svcore.investigate_runs import PartedRequest, where_parted
    folder = os.path.normpath(os.path.join(EX, "..", pair[0]))
    st, (ra, rb) = open_files([os.path.join(folder, pair[1]), os.path.join(folder, pair[2])])
    res = where_parted(st._source(), PartedRequest(runsA=[ra._id], runsB=[rb._id]))
    assert sorted(x["name"] for x in res["ranked"]) == ["rx_byte", "tx_byte"]
    assert all(x["threshold"] < 255 for x in res["ranked"])


# ------------------------------------------------------------------ a lasting level change far below the noise
_T6 = np.arange(0, 120, 0.01)
_B6 = 20 + 5 * np.sin(_T6 / 7) + np.sin(_T6 / 1.3)


@pytest.mark.parametrize("step,sigma", [(0.1, 0.02), (0.1, 0.05), (0.5, 0.05), (1.0, 0.1), (1.0, 0.4), (0.01, 0.02)])
def test_two_quantised_sensors_part_where_a_lasting_offset_of_three_steps_begins(step, sigma):
    """Two independent coarsely quantised sensors of one quantity (manager's probe 6): with nothing different nothing
    parts; B offset by 3 written steps from 60 s parts at 60 s, every seed. It was 'the same' in most seeds: A - B of
    two quantised runs is 0 or one step, its MAD 0 or one step x 1.48 (an RMS now), and the level was held to k x the
    noise of ONE sample - a mean of many is far surer (the mean rule)."""
    for seed in range(8):
        rng = np.random.default_rng(seed)

        def q(y):
            return np.round(y / step) * step
        a, b = q(_B6 + rng.normal(0, sigma, len(_T6))), q(_B6 + rng.normal(0, sigma, len(_T6)))
        assert not dv.divergence([("a", (_T6, a), (_T6, b))], 0, 120, cols=0)["ranked"], seed
        b2 = q(_B6 + rng.normal(0, sigma, len(_T6)) + 3 * step * (_T6 > 60))
        x = dv.divergence([("a", (_T6, a), (_T6, b2))], 0, 120, cols=0)["ranked"][0]
        assert abs(x["t"] - 60) <= 1.0 and abs(x["t"] - 60) <= max(x["tUncertainty"], 0.1) and x["by"] == "level", seed


def test_a_lasting_offset_below_the_noise_is_found_and_a_short_one_or_none_is_not():
    """The smallest lasting offset found: about 0.7 x the noise of A - B over 6000 samples (white noise); at 0.3 x
    nothing parts. An integer sensor read 0.3
    of a step higher (independent noise 0.1 of a step) shows only near each crossing of a step: it may stay the same."""
    s = 0.05
    sd = s * np.sqrt(2)
    for seed in range(8):
        rng = np.random.default_rng(seed)
        a = _B6 + rng.normal(0, s, len(_T6))
        b = _B6 + rng.normal(0, s, len(_T6))
        x = dv.divergence([("a", (_T6, a), (_T6, b + 0.7 * sd * (_T6 > 60)))], 0, 120, cols=0)["ranked"][0]
        assert abs(x["t"] - 60) <= max(x["tUncertainty"], 0.3), seed
        assert not dv.divergence([("a", (_T6, a), (_T6, b + 0.3 * sd * (_T6 > 60)))], 0, 120, cols=0)["ranked"], seed
    t = _T6
    rng = np.random.default_rng(3)
    temp = 30 + 10 * np.sin(t / 40)
    a, b = np.round(temp + rng.normal(0, 0.1, len(t))), np.round(temp + 0.3 + rng.normal(0, 0.1, len(t)))
    r = dv.divergence([("a", (t, a), (t, b))], 0, 120, cols=0)
    assert len(r["ranked"]) + len(r["same"]) == 1


def test_an_oscillation_in_one_run_that_lasts_most_of_the_run_is_found():
    """N-W1: the pair's noise was read from A - B, which is the oscillation: 50 x the noise from 5 s of 60 was 'the
    same'. The usual noise is read on the quietest windows too (a twentieth of the run), and the local noise never rises
    beyond what BOTH runs' own scatter explains there - a scatter in one run only is a difference."""
    t = np.round(np.arange(0, 60, 0.01), 9)
    f = np.sin(t / 3) + 0.3 * np.sin(2.1 * t)
    osc = np.sin(2 * np.pi * 3 * t)
    for seed in range(4):
        rng = np.random.default_rng(seed)
        a, b = f + rng.normal(0, 0.01, len(t)), f + rng.normal(0, 0.01, len(t))
        x = dv.divergence([("x", (t, a), (t, b + 0.5 * osc * (t >= 5)))], 0, 60, cols=0)["ranked"][0]
        assert abs(x["t"] - 5) <= max(x["tUncertainty"], 0.1), seed
    x = dv.divergence([("x", (t, np.round(f, 6)), (t, np.round(f + osc * (t >= 10), 6)))], 0, 60, cols=0)["ranked"][0]
    assert abs(x["t"] - 10) <= max(x["tUncertainty"], 0.02)
    for seed in range(4):                                       # down to about 7 x the noise of A - B (0.1 on 0.014)
        rng = np.random.default_rng(seed)
        a, b = f + rng.normal(0, 0.01, len(t)), f + rng.normal(0, 0.01, len(t))
        x = dv.divergence([("x", (t, a), (t, b + 0.1 * osc * (t >= 5)))], 0, 60, cols=0)["ranked"][0]
        assert abs(x["t"] - 5) <= max(x["tUncertainty"], 0.1), seed
    t30 = np.round(np.arange(0, 60, 1 / 30), 9)
    g = np.sin(t30 / 3) + 0.3 * np.sin(2.1 * t30)
    x = dv.divergence([("x", (t, np.round(f, 6)), (t30, np.round(g + np.sin(2 * np.pi * 3 * t30) * (t30 >= 45), 6)))],
                      0, 60, cols=0)["ranked"][0]
    assert abs(x["t"] - 45) <= max(x["tUncertainty"], 0.1) + 1e-9


def test_a_float32_level_signal_switching_on_a_sample_is_exact():
    """N-M3: copter_flight.bin against X8-A: XKF4[0].SH (nine float32 levels) first leaves 0.03 at 137.612 s - it was
    read at float64's precision, measured, and told 'between 134.8 and 141.2 s'; a float32 of a decimal is float32."""
    from signalviewer.investigation import open_files
    from svcore.investigate_runs import PartedRequest, where_parted
    ex = os.path.normpath(os.path.join(EX, ".."))
    st, (ra, rb) = open_files([os.path.join(ex, "copter_flight.bin"), os.path.join(ex, "folder_of_flights", "X8-A_2026-09-02.bin")])
    x = where_parted(st._source(), PartedRequest(runsA=[ra._id], runsB=[rb._id], signals=["XKF4[0].SH"]))["ranked"][0]
    assert x["t"] == pytest.approx(137.612) and x["tUncertainty"] == 0 and x["regime"] == "noiseFree"


def test_the_largest_difference_is_the_largest_difference():
    """N-M4: 'largest A - B' was A - B where the ratio was largest: 1.4e-05 for a difference of 1.0 on two rates, and 0
    for partings found by the level. It is the largest |A - B| in the range on the two grids' allowance."""
    ta, tb = np.round(np.arange(0, 60, 0.01), 9), np.round(np.arange(0, 60, 1 / 30), 9)

    def g(t):
        return np.sin(t / 3) + 0.3 * np.sin(2.1 * t)
    x = dv.divergence([("x", (ta, np.round(g(ta), 6)), (tb, np.round(g(tb) + np.sin(2 * np.pi * tb) * (tb >= 30), 6)))],
                      0, 60, cols=10)["ranked"][0]
    assert abs(x["peak"]["d"]) == pytest.approx(1.0, abs=0.01) and x["peak"]["t"] >= 30


def test_a_difference_of_one_or_two_samples_is_no_parting_but_is_returned():
    """N-M1: persist = 3 samples stays (a decision); what it passed over is on the item (`short`: how many such
    stretches, the first, the longest in samples) so the account can say it. Independent noise leaves nothing there."""
    t = np.round(np.arange(0, 60, 0.01), 9)
    f = np.round(np.sin(t / 3), 6)
    g = f.copy()
    g[3000:3002] += 1.0
    x = dv.divergence([("x", (t, f), (t, g))], 0, 60, cols=0)["same"][0]
    assert x["short"] == {"count": 1, "t": pytest.approx(30.0), "samples": 2}
    g[4000:4010] += 1.0                                           # a real parting later: the glitch before it is kept
    x = dv.divergence([("x", (t, f), (t, g))], 0, 60, cols=0)["ranked"][0]
    assert x["t"] == pytest.approx(40.0) and x["short"]["t"] == pytest.approx(30.0)
    rng = np.random.default_rng(0)
    a, b = f + rng.normal(0, 0.01, len(t)), f + rng.normal(0, 0.01, len(t))
    assert "short" not in dv.divergence([("x", (t, a), (t, b))], 0, 60, cols=0)["same"][0]


def test_a_mean_off_from_the_first_sample_is_no_change_of_level():
    """The mean rule is for a CHANGE of level: pink (1/f) noise in both runs whose 3 s mean happens to sit off from the
    first sample 'parted at 0.82 s' (the tester's second pass, 600 s; its seed) - the mean must have been near 0 before."""
    t = np.round(np.arange(0, 600, 0.01), 9)
    n = len(t)
    g = np.random.default_rng(104)

    def pink():
        f = np.fft.rfftfreq(n)
        f[0] = f[1]
        y = np.fft.irfft(np.fft.rfft(g.normal(0, 1, n)) / np.sqrt(f), n)
        return 0.02 * y / np.std(y)
    base = np.sin(t / 9) + 0.3 * np.sin(t / 1.7)
    a, b = base + pink(), base + pink()
    assert not dv.divergence([("x", (t, a), (t, b))], 0, 600, cols=0)["ranked"]
