"""CMP-1: what Compare and `cli compare` answer - three answers, a floor under every tolerance, a percent of the range around
the moment, a delay said by itself, missing data never the same. Each case is one that was answered wrongly before."""
import json

import numpy as np
import pytest

from svcore import against_noise as an
from svcore import tolerances as tol

T = np.arange(0, 20, 0.01)


def judged(a, b, t, ta=T, tb=T, **more):
    return tol.compared([("a/x", ta, a), ("b/x", tb, b)], "a/x", t, name="x", **more)["rows"][0]


def noise(seed, size=1.0, n=len(T)):
    return size * np.random.default_rng(seed).standard_normal(n)


WAVE = 10 * np.sin(0.8 * T)


# ------------------------------------------------------------------ (a) three answers
def test_missing_data_is_said_and_never_passes():
    """4 s of 20 with no data passed with 100 %, and was "the same"."""
    has = (T < 8) | (T >= 12)
    a, b = WAVE + noise(1, .05), WAVE + noise(2, .05)
    r = judged(a, b[has], {"abs": 1}, tb=T[has])
    assert r["within"] == "unknown" and "pass" not in r and r["missingPct"] == pytest.approx(20, abs=.2)
    assert r["missing"] == [[pytest.approx(7.99), pytest.approx(12)]]
    v = an.verdict((T, a), (T[has], b[has]), "x")
    assert (v["verdict"], v["why"]) == ("unknown", "missing") and v["missing"] == pytest.approx(20, abs=.2)
    # a fault beside the hole is a fault; and a person may allow for the hole
    assert judged(a, (b + 5 * (T > 15))[has], {"abs": 1}, tb=T[has])["within"] == "fail"
    assert judged(a, b[has], {"abs": 1, "outside_pct": 21}, tb=T[has])["within"] == "pass"
    # the same in the reference, and as empty cells
    assert judged(a[has], b, {"abs": 1}, ta=T[has])["within"] == "unknown"
    assert judged(a, np.where(has, b, np.nan), {"abs": 1})["within"] == "unknown"


def test_nothing_is_invented_inside_a_hole():
    """The line drawn across a hole was compared as if it had been measured: a run that did nothing wrong failed there."""
    has = (T < 8) | (T >= 12)
    r = judged(WAVE, WAVE[has], {"abs": .5}, tb=T[has])
    assert r["withinPct"] == 100 and r["maxAbsDiff"] < 1e-9 and r["rmsDiff"] < 1e-9


def test_a_signal_that_stops_before_its_file_is_missing_there():
    short = T < 16
    assert judged(WAVE, WAVE[short], {"abs": 1}, tb=T[short])["within"] == "pass"                      # the runs' own common time
    r = judged(WAVE, WAVE[short], {"abs": 1}, tb=T[short], files=(0.0, 20.0))
    assert r["within"] == "unknown" and r["missingPct"] == pytest.approx(20, abs=.2)


# ------------------------------------------------------------------ (b) the floor
def test_no_tolerance_is_narrower_than_the_noise_or_the_digits():
    for seed in range(6):
        r = judged(WAVE + noise(seed, .2), WAVE + noise(seed + 50, .2), {"abs": .01})
        assert r["within"] == "pass" and r["belowNoise"] == pytest.approx(4 * .2 * 2 ** .5, rel=.3), seed
        r = judged(WAVE + noise(seed, .2), WAVE + noise(seed + 50, .2) + 3 * (T > 10), {"abs": .01})
        assert r["within"] == "fail" and r["outsidePct"] > 40, seed
    a = np.round(WAVE, 2)
    last = np.where(np.arange(len(T)) % 7 == 0, .01, 0.0)
    assert judged(a, a + last, {"abs": 0})["within"] == "pass"                                      # one last digit: rounding
    r = judged(a, a + .03 * (T > 10), {"abs": 0})
    assert r["within"] == "fail" and "belowNoise" not in r                                           # three of them that stay are a difference
    assert "belowNoise" not in judged(WAVE + noise(1, .2), WAVE + noise(2, .2), {"abs": 5})


def test_a_long_recording_of_the_same_noise_passes():
    """Of 300,000 samples of one noise some twenty lie beyond 4 x it: chance, not a fault - one far beyond it is."""
    t = np.arange(300_000) * .01
    a, b = noise(1, 1, len(t)), noise(2, 1, len(t))
    assert judged(a, b, {"abs": 0}, ta=t, tb=t)["within"] == "pass"
    b[200_000] += 40
    r = judged(a, b, {"abs": 0}, ta=t, tb=t)
    assert r["within"] == "fail" and r["brief"] == {"count": 1, "t": pytest.approx(2000), "samples": 1}


def test_a_single_spike_is_said():
    b = WAVE.copy()
    b[500] += 6
    r = judged(WAVE, b, {"abs": 1})
    assert r["within"] == "fail" and r["brief"]["count"] == 1 and r["brief"]["t"] == pytest.approx(5)
    assert "brief" not in judged(WAVE, WAVE + 6 * ((T > 5) & (T < 6)), {"abs": 1})


# ------------------------------------------------------------------ (c) a percent of the range around the moment
def test_the_percent_follows_how_much_the_reference_moves_there():
    """His correction: quiet first, loud later - 5 % of the whole range is 28.6 where the quiet part's is 0.2."""
    quiet = T < 10
    a = np.where(quiet, 2 * np.sin(3 * T), 280 * np.sin(3 * T))
    small = 3.0
    assert judged(a, a + small * (quiet & (T > 4)), {"pct_range": 5})["within"] == "fail"
    assert judged(a, a + small * (T > 12), {"pct_range": 5})["within"] == "pass"
    tr = judged(a, a, {"pct_range": 5}, trace=400)["trace"]
    hi = np.interp([4, 16], tr["t"], tr["hi"])
    assert hi[0] == pytest.approx(.2, rel=.1) and hi[1] == pytest.approx(28, rel=.1)


def test_a_large_level_does_not_widen_it():
    """5 % of a pressure of 100,000 Pa that moves by 200 passed anything."""
    p = 100_000 + 100 * np.sin(2 * T)
    assert judged(p, p + 50 * (T > 10), {"pct": 5})["within"] == "pass"                                   # a saved file keeps its meaning
    assert judged(p, p + 50 * (T > 10), {"pct_range": 5})["within"] == "fail"


def test_a_large_error_does_not_widen_its_own_band():
    b = WAVE + 200 * np.sin(5 * T) * (T > 10)
    assert judged(WAVE, b, {"pct_range": 5})["outsidePct"] == pytest.approx(50, abs=6)


def test_where_the_reference_is_still_the_floor_holds():
    """A moving standard deviation alone is 0 there, and any rounding failed."""
    a = np.where(T < 10, 0.0, 5 * np.sin(T - 10))
    q = lambda x: np.round(x, 3)                                                                            # noqa: E731
    assert judged(q(a + noise(3, .02)), q(a + noise(4, .02)), {"pct_range": 2})["within"] == "pass"
    assert judged(q(a + noise(3, .02)), q(a + noise(4, .02) + (T > 3) * (T < 5)), {"pct_range": 2})["within"] == "fail"


# ------------------------------------------------------------------ zeros, time
def test_against_all_zeros_there_is_no_percent():
    """It was of 1.0: 0.5 V "matched" by 50 %, the same in mV by 0."""
    for k in (1, 1000):
        r = judged(0 * T, k * .5 * (T > 10), {})
        assert r["matchPct"] is None and r["rmsPct"] is None and r["maxAbsDiff"] == .5 * k
    assert judged(0 * T, 0 * T, {})["matchPct"] == 100


def test_a_time_tolerance_holds_from_the_first_sample():
    a = 5 * np.cos(3 * T)
    late = 5 * np.cos(3 * (T - .05))
    assert judged(a, late, {"abs": .01, "time": .06})["within"] == "pass"
    assert judged(a, late, {"abs": .01, "time": .02})["within"] == "fail"
    assert judged(a, late + 4 * ((T > 9) & (T < 10)), {"abs": .01, "time": .06})["within"] == "fail"


def test_a_time_tolerance_does_not_hide_an_error_at_the_ends():
    """Every sample within the tolerance of an end was let go, however wrong: +100 in the first half second passed, and with half the run as the tolerance everything did."""
    a = 5 * np.cos(3 * T)
    for at in (T < .5, T > 19.5, (T < .5) | (T > 19.5), T < .03, T >= 0):
        for t in ({"time": .5}, {"time": .5, "abs": 1}, {"time": 10}):
            assert judged(a, a + 100 * at, t)["within"] == "fail", (at.sum(), t)
    for late in (.05, -.05):                                             # ... and a run a little late or early still passes, with noise too
        assert judged(a + noise(1, .02), 5 * np.cos(3 * (T - late)) + noise(2, .02), {"time": .06})["within"] == "pass"
    still = 0 * T + 3
    assert judged(still, still + .5 * (T < .3), {"time": .5, "abs": .1})["within"] == "fail"


def test_an_angle_with_a_time_tolerance_alone_is_listed_without_one(tmp_path):
    """`compare --tol-time` ended in "error: outsidePct" when any signal was a heading, and judged none."""
    from app.checks import run_compare
    for n, d in (("g", 0), ("n", 1)):
        np.savetxt(tmp_path / f"{n}.csv", np.c_[T, (40 * T + d) % 360, WAVE], delimiter=",", header="time,Yaw [deg],speed", comments="", fmt="%.6f")
    out = run_compare(str(tmp_path / "g.csv"), str(tmp_path / "n.csv"), {"default": {"time": .1}, "signals": {}})
    assert {r["name"].split(" ")[0]: r["status"] for r in out["results"] if "rmsDiff" in r} == {"Yaw": "info", "speed": "pass"}


@pytest.mark.parametrize("step", (.01, .1))
@pytest.mark.parametrize("period", (1, 2, 5))
def test_a_swing_is_no_noise_and_a_tolerance_sees_it(period, step):
    """The floor under a tolerance was 4 x the noise of A - B, and a swing of A - B was read as noise: +-2 passed within +-0.8, +-20 too."""
    t = np.arange(0, 60, step)
    a, r = 30 * np.sin(.2 * t), np.random.default_rng(1)
    for size in (2, 20):
        x = judged(a + .05 * r.normal(size=len(t)), a + size * np.sin(2 * np.pi * t / period) + .05 * r.normal(size=len(t)), {"abs": .8}, ta=t, tb=t)
        assert x["within"] == "fail" and (x["withinPct"] < 75 or period / step < 20), (size, x["withinPct"])
    assert judged(a + .05 * r.normal(size=len(t)), a + .05 * r.normal(size=len(t)), {"abs": .02}, ta=t, tb=t)["within"] == "pass"      # two samples of the same thing still do


def test_a_run_that_stopped_early_does_not_pass(tmp_path):
    """6 s of 60 passed, and the line said nothing of it. A moment shorter is said, and passes."""
    from app.checks import run_compare
    np.savetxt(tmp_path / "g.csv", np.c_[T, WAVE], delimiter=",", header="time,speed", comments="", fmt="%.6f")
    for till, status in ((2, "error"), (19.5, "pass")):
        k = T < till
        np.savetxt(tmp_path / "n.csv", np.c_[T[k], WAVE[k]], delimiter=",", header="time,speed", comments="", fmt="%.6f")
        out = run_compare(str(tmp_path / "g.csv"), str(tmp_path / "n.csv"), {"default": {"abs": .5}, "signals": {}})
        row = next(r for r in out["results"] if r["name"] == "speed")
        lined = run_compare(str(tmp_path / "g.csv"), str(tmp_path / "n.csv"), {"default": {"abs": .5}, "signals": {}}, align="0")
        assert next(r for r in lined["results"] if r["name"] == "speed")["status"] == "pass"        # (one manoeuvre of a flight, on purpose)
        assert row["status"] == status and any(r["name"] == "(time covered)" for r in out["results"]), (till, row)


def test_a_delay_is_said_by_itself():
    course = lambda t: np.interp(t, np.arange(-2, 24), np.random.default_rng(5).normal(size=26).cumsum())      # noqa: E731
    for size in (0, .02):
        v = an.verdict((T, course(T) + noise(1, size)), (T, course(T - .5) + noise(2, size)), "x")
        assert v["verdict"] == "different" and v["delay"]["later"] == pytest.approx(.5, abs=.02) and v["delay"]["left"]["verdict"] == "same", (size, v)
        v = an.verdict((T, course(T) + noise(1, size)), (T, course(T) + noise(2, size) + 3 * (T > 10)), "x")
        assert v["verdict"] == "different" and "delay" not in v, size
    assert "delay" not in an.verdict((T, np.sin(3 * T)), (T, np.sin(3 * (T - .3))), "x")                   # a sine fits itself every period


# ------------------------------------------------------------------ (f) two answers side by side; the screen and the command
def write(path, **cols):
    keep = ~np.isnan(cols["gap"]) if "gap" in cols else np.ones(len(T), bool)
    np.savetxt(path, np.column_stack([T, *cols.values()]), delimiter=",", header="Time," + ",".join(cols), comments="", fmt="%.6f")
    return str(path), keep


@pytest.fixture()
def pair(tmp_path):
    has = (T < 8) | (T >= 12)
    a, _ = write(tmp_path / "a.csv", ok=WAVE, tiny=WAVE, far=WAVE, gap=WAVE, zero=0 * T)
    b, _ = write(tmp_path / "b.csv", ok=WAVE, tiny=WAVE + 1e-5 * (T > 7), far=WAVE + 3 * (T > 7), gap=np.where(has, WAVE, np.nan), zero=.5 * (T > 7))
    return a, b


def test_a_tolerance_never_hides_a_difference_and_both_ways_agree(pair, capsys):
    from fastapi.testclient import TestClient
    from app.main import app
    from signalviewer.cli import main
    client = TestClient(app, base_url="http://127.0.0.1")
    ids = [client.post("/api/files/open", json={"paths": [p]}).json()["opened"][0]["id"] for p in pair]
    t = {"default": {"pct_range": 5}, "signals": {"zero": {"abs": 1}}}
    try:
        rows = {r["name"]: r for r in client.post("/api/compare/all", json={"runs": ids, "baselineRun": ids[0], "tolerances": t}).json()["signals"]}
        d = client.post("/api/compare", json={"signals": [f"{i}/tiny" for i in ids], "baseline": f"{ids[0]}/tiny", "tolerances": t, "trace": 300, "traceOf": [5, 9]}).json()["rows"][0]
    finally:
        for i in ids:
            client.delete(f"/api/runs/{i}")
    assert {n: r["within"] for n, r in rows.items()} == {"ok": "pass", "tiny": "pass", "far": "fail", "gap": "unknown", "zero": "pass"}
    # 1e-5 of six written decimals, inside 5 %: within - and different, from 7 s
    assert rows["tiny"]["pass"] is True and rows["tiny"]["noise"]["verdict"] == "different" and rows["tiny"]["noise"]["t"] == pytest.approx(7, abs=.02)
    assert rows["gap"]["pass"] is None and rows["gap"]["noise"]["why"] == "missing"
    assert rows["zero"]["matchPct"] is None and rows["zero"]["worstMaxAbs"] == .5
    assert 4.9 < d["trace"]["t"][0] <= 5.01 and 8.99 <= d["trace"]["t"][-1] < 9.1 and max(d["trace"]["d"]) == pytest.approx(1e-5)

    tf = pair[0] + ".tol.json"
    with open(tf, "w") as f:
        json.dump(t, f)
    capsys.readouterr()
    assert main(["compare", *pair, "--tolerances", tf, "--json", "--top", "0"]) == 2                         # a check that could not be made
    cli = {r["name"]: r for r in json.loads(capsys.readouterr().out)["files"][0]["results"]}
    assert {n: r.get("within") for n, r in cli.items()} == {n: r["within"] for n, r in rows.items()}
    assert cli["gap"]["message"].startswith("cannot tell: 20.1 % of the time has no data")
    assert cli["tiny"]["status"] == "pass" and cli["tiny"]["message"].endswith("beyond its digits") and "of range" not in cli["zero"]["message"]
    assert main(["compare", *pair, "--signals", "ok,tiny", "--tol-range", "5"]) == 0


def test_a_saved_file_keeps_its_meaning():
    t = tol.parse({"default": {"pct": 2}, "signals": {"x": {"pct_range": 5}}})
    assert tol.for_signal(t, "y") == {"pct": 2.0} and tol.for_signal(t, "x") == {"pct": 2.0, "pct_range": 5.0}
    with pytest.raises(ValueError, match="pct_range"):
        tol.parse({"default": {"pct_range": -1}})


# ------------------------------------------------------------------ (d) learned from good runs
def test_a_tolerance_learned_from_good_runs_passes_each_of_them():
    runs = [(T, WAVE * (1 + .01 * k) + noise(k, .05)) for k in range(4)]
    got = an.propose(runs, "x")
    assert got["by"] == "runs" and got["n"] == 4 and .3 < got["abs"] < .7
    for i, a in enumerate(runs):
        for b in runs[i + 1:]:
            assert judged(a[1], b[1], {"abs": got["abs"]})["within"] == "pass"
    assert judged(WAVE, WAVE * 1.1, {"abs": got["abs"]})["within"] == "fail"
    # two alone: whether they are alike is the question - the noise, not their difference
    two = an.propose([(T, WAVE + noise(1, .1)), (T, WAVE + noise(2, .1) + 5)], "x")
    assert two["by"] == "noise" and two["abs"] == pytest.approx(4 * .1 * 2 ** .5, rel=.4)
    # a heading over 0 / 360, and equal runs
    turn = [(T, (355 + 10 * np.sin(T) + k) % 360) for k in range(3)]
    assert an.propose(turn, "ATT.Yaw [deg]")["abs"] == pytest.approx(2, abs=.11)
    assert an.propose([(T, WAVE)] * 3, "x")["abs"] == 0
    assert [an.round_up(v) for v in (.8412, .85, 123.4, 0)] == [.85, .85, 130, 0]
