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
        y[i] = y[i - 1] + (x[i] - y[i - 1]) * dt / tau
    return y


# ------------------------------------------------------------------ the analysis itself
def test_the_threshold_comes_from_the_noise_and_from_the_range():
    t = np.arange(0, 10, 0.01)
    quiet = np.sin(t)                                          # a simulation: no noise - the range decides
    thr, noise, rng = dv.threshold(quiet, quiet, quiet, quiet, None, 4.0, 0.01)
    assert noise < 1e-3 and rng == pytest.approx(2.0, rel=1e-3) and thr == pytest.approx(0.02, rel=1e-3)
    na, nb = np.sin(t) + RNG.normal(0, 0.1, len(t)), np.sin(t) + RNG.normal(0, 0.1, len(t))
    thr, noise, _ = dv.threshold(na, nb, na, nb, None, 4.0, 0.01)
    assert noise == pytest.approx(0.1 * np.sqrt(2), rel=0.15) and thr == pytest.approx(4 * noise)   # the noise decides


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
    a[200_001] += 1.0                                         # one sample alone: not parted (persist 3), still drawn
    r = dv.divergence([("x [m]", (t, a), (t, b))], 0.0, float(t[-1]), cols=500)
    x = r["ranked"][0]
    assert x["t"] == pytest.approx(t[at], abs=1e-9) and x["stay"] < 1e-4
    heat = np.array([np.nan if v is None else v for v in x["heat"]])
    col = lambda s: int(s / t[-1] * 500)                      # noqa: E731
    assert heat[col(t[at])] > 10 and heat[col(t[200_001])] > 10
    others = np.delete(heat, [col(t[at]), col(t[200_001])])
    assert np.nanmax(others) < 2.0          # the noise's own single samples (a million of them) reach a little over
    assert x["peak"]["t"] == pytest.approx(t[at], abs=0.005)
    # the A-over-B picture keeps the spike too (min / max per bucket)
    assert max(v for v in x["sparkA"]["y"] if v is not None) > 1.5 > max(v for v in x["sparkB"]["y"] if v is not None)


def test_an_angle_is_compared_the_short_way_round():
    t = np.arange(0, 20, 0.02)
    yb = np.mod(60 * t + 30 * np.sin(t), 360)                # turns, wrapping at 360 (not at the same samples)
    ya = np.mod(60 * t + 30 * np.sin(t) + 0.3, 360)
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
    assert ts == sorted(ts) and len(set(x["group"] for x in r["ranked"])) == len(mp.ORDER)
    # each one follows the one before it in the model
    for p, q in zip(r["ranked"], r["ranked"][1:]):
        assert q["follows"]["name"] == p["name"] and q["follows"]["lag"] > 0
    assert {_bare(x["name"]) for x in r["same"]} == {"cmd.current", "ambient.temp"}
    sk = {_bare(x["name"]): x["skip"] for x in r["skipped"]}
    assert sk == {"supply.voltage": "constant", "param.kt": "constantDiffers"}
    x = r["ranked"][0]
    assert x["idA"] == f"{ra}/{x['name']}" and x["idB"] == f"{rb}/{x['name']}"
    assert len(x["heat"]) == 200 and x["sparkA"]["t"] and x["sparkB"]["y"]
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
