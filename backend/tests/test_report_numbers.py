"""REP (owner, 2026-12-25: a manager read the automatic report and trusted it 2 of 5): the numbers under it. A command nobody
gave is no error and no step; what is empty exactly while a mode has it off is no lost data; a peak written to three decimals
is no limit reached; one distance everywhere."""
import numpy as np
import pytest

from svcore import off_state, overview, reportparts as rp

T = np.arange(0, 120, 0.1)
WORDS = {0: "AUTO", 1: "MANUAL", 2: "HOLD"}


def _mode(*edges):
    c = np.zeros(T.size, dtype=int)
    for a, b, v in edges:
        c[(T >= a) & (T < b)] = v
    return (T, c, WORDS)


def test_an_error_against_a_command_nobody_gave_is_no_error():
    """MANUAL: the roll command is empty and the pilot rolls to -15; the step before it (8 -> 0) read "188 % overshoot"."""
    cmd = np.where(T < 40, 0.0, np.where(T < 50, 8.0, 0.0))
    y = np.zeros(T.size)
    for i in range(1, T.size):
        y[i] = y[i - 1] + 0.1 * (cmd[i] - y[i - 1])
    off = (T >= 60) & (T < 80)
    y[off] = -15.0 * np.sin(np.pi * (T[off] - 60) / 20)
    c = cmd.copy()
    c[off] = np.nan
    r = rp.tracking((T, c), (T, y), "roll")
    assert r["max"] == pytest.approx(8.0, abs=0.9) and r["overshoot"] < 1 and r["rms"] < 1.5
    assert not [s for s in rp.poor_tracking((T, c), (T, y), "roll")["spans"] if s["t0"] > 60 and s["t1"] < 81]


def test_the_empty_cells_of_a_slower_command_are_not_a_command_nobody_gave():
    c = np.where(np.arange(T.size) % 10 == 0, np.sin(T), np.nan)
    assert not rp.not_given(T, c, T).any()


def test_noise_above_a_small_step_is_no_overshoot():
    """2 m/s steps on a speed with 0.1 m/s of noise read "16 % overshoot"."""
    rng = np.random.default_rng(3)
    c = np.where(T < 40, 18.0, np.where(T < 80, 20.0, 22.0))
    r = rp.tracking((T, c), (T, c + rng.normal(0, 0.1, T.size)), "speed")
    assert r["steps"] == 2 and r["noisy"]                                        # its peak stands there by the noise alone: said so, and judged by nobody
    from app.reportparts_base import over_text
    assert over_text(r).endswith("(its noise)")
    real = c + np.where((T > 41) & (T < 43), 0.8, 0.0)                           # and a real one is still said
    r = rp.tracking((T, c), (T, real), "speed")
    assert r["overshoot"] == pytest.approx(40, abs=1) and not r["noisy"]


def test_what_a_mode_has_off_is_no_lost_data():
    y = np.sin(T)
    y[(T >= 30) & (T < 50)] = np.nan                                             # MANUAL and HOLD, one hole over both
    assert off_state.off_states(T, y, [_mode((30, 42, 1), (42, 50, 2))]) == ["MANUAL", "HOLD"]
    assert off_state.off_states(T, y, [_mode((30, 42, 1))]) is None              # the hole goes on after the mode
    assert off_state.off_states(T, y, [_mode((30, 50, 1), (70, 90, 1))]) is None  # there in another stretch of it
    assert off_state.is_sensor("gps.lat") and off_state.is_sensor("IMU[0].AccX") and not off_state.is_sensor("gdn.acc_y_cmd")


def test_a_random_hole_is_not_excused_by_a_mode():
    """Measured: 2,000 recordings, one to three holes and two to eight changes of mode at random places."""
    rng = np.random.default_rng(11)
    wrong = 0
    for _ in range(2000):
        cut = np.sort(rng.uniform(0, 120, rng.integers(2, 9)))
        st = (T, np.searchsorted(cut, T) % 3, WORDS)
        y = np.sin(T)
        for _k in range(rng.integers(1, 4)):
            a = rng.uniform(5, 105)
            y[(T >= a) & (T < a + rng.uniform(1, 10))] = np.nan
        wrong += off_state.off_states(T, y, [st]) is not None
    assert wrong <= 2


@pytest.mark.parametrize("period", [40.0, 63.0, 125.6])
def test_a_slow_swing_written_to_three_decimals_reaches_no_limit(period):
    y = np.round(0.4 * np.sin(2 * np.pi * T / period), 3)
    assert not [f for f in overview.scan("beta", T, y, False) if f["kind"] == "saturated"]


def test_a_swing_cut_by_a_stop_still_does():
    for top in (0.39, 0.35):
        y = np.round(np.clip(0.4 * np.sin(2 * np.pi * T / 60 - 1), -1, top) + (T > 70) * -0.05, 3)
        got = [f for f in overview.scan("aileron", T, y, False) if f["kind"] == "saturated"]
        assert got and got[0]["value"] == pytest.approx(top), top


def test_one_distance_in_the_chain_and_in_the_comparison():
    """The chain said 25.9 m, the navigation's table 25.8: a sphere and the Earth."""
    from svcore.analysis import _ecef_to_ned, lla_to_ecef
    from svcore.chain import _local
    for lat in (0.0, 32.0, 60.0):
        n, e = _local(lat, 35.0, np.array([lat + 0.001]), np.array([35.001]))
        d = _ecef_to_ned(lat, 35.0) @ (lla_to_ecef(lat + 0.001, 35.001, 0.0) - lla_to_ecef(lat, 35.0, 0.0))
        assert (n[0], e[0]) == (pytest.approx(d[0], rel=1e-4), pytest.approx(d[1], rel=1e-4))


def _others(run_on, n=3, seed=5):
    rng = np.random.default_rng(seed)
    out = {}
    for k in range(n):
        y = 10 + rng.normal(0, 1, T.size)
        if not run_on:
            y[T >= 90] = y[T >= 90][0]
        out["s%d" % k] = y
    return out


def _flags(tmp_path, cols):
    import pandas as pd
    from app.store import Store
    p = tmp_path / "f.csv"
    pd.DataFrame({"time": T, **cols}).to_csv(p, index=False)
    st = Store()
    st.open_file(str(p))
    return st.overview(next(iter(st.runs)))["flags"]


def test_a_sensor_frozen_to_the_end_is_found_and_a_machine_at_rest_is_not(tmp_path):
    """A vibration sensor died eight minutes before the test ended and nobody said so."""
    v = np.random.default_rng(1).normal(0.8, 0.1, T.size).round(3)
    v[T >= 90] = 0.82
    got = [f for f in _flags(tmp_path, {"vib": v, **_others(True)}) if f.get("end")]
    assert [f["signal"] for f in got] == ["vib"] and got[0]["a"] == pytest.approx(90, abs=0.3) and got[0]["value"] == pytest.approx(0.82)
    assert not [f for f in _flags(tmp_path, {"vib": v, **_others(False)}) if f.get("end")]


def test_nothing_is_frozen_in_noise_walks_and_waves():
    """Measured: 300 signals of each kind."""
    from svcore.frozen import frozen
    rng = np.random.default_rng(2)
    for make in (lambda: rng.normal(0, 1, T.size), lambda: np.cumsum(rng.normal(0, 1, T.size)), lambda: np.sin(T * rng.uniform(0.1, 3))):
        assert not [1 for _ in range(300) if frozen(T, make().round(3))]


def test_a_clocks_axis_is_the_apps(tmp_path):
    """chartUtil.test.ts holds the page's script to the app's own; the PDF's and Word's pictures are this."""
    from svcore.time_axis import clock_splits, clock_ticks, say_clock, say_clocks
    t = 1793698260.0
    assert clock_ticks([t, t + 5, t + 10, t + 15]) == ["2026-11-03 09:31:00", "", "09:31:10", "09:31:15"]
    assert clock_ticks([t, t + 0.5]) == ["2026-11-03 09:31:00.0", ""] and clock_ticks([0, 20, 40]) is None
    assert clock_splits(t + 1, t + 41)[:3] == [t + 5, t + 10, t + 15] and len(clock_splits(t, t + 3600)) <= 9
    assert say_clock(t + 29.5, 1) == "09:31:29.5"
    md = "From 1793698289.5 to 1793698295.5 s it was 6.2\n\n| At (s) | V |\n|---|---|\n| 1793698289.5 | 3 |\n"
    assert say_clocks(md) == "From 09:31:29.5 to 09:31:35.5 it was 6.2\n\n| At | V |\n|---|---|\n| 09:31:29.5 | 3 |\n"
