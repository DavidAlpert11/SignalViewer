"""IV9: the story of a divergence (svcore/divergence_story.py) - each kind of event found where it happens and not where
it does not, an empty story when nothing is different (8 seeds), the pump pair's short true one, and the whole account
of the navigation fault in the model's order."""
import os
import time

import numpy as np
import pytest

from svcore import divergence_story as ds
from svcore.investigate import Source
from svcore.investigate_runs import PartedRequest, where_parted

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
T = np.round(np.arange(0, 40, 0.01), 6)


def _source(a, b, labels=None):
    """Two runs ("a", "b") held in memory as the app's store gives them."""
    runs = {"a": a, "b": b}
    labels = labels or {}

    def signal(sid):
        rid, _, name = sid.partition("/")
        t, y = runs[rid][name]
        return np.asarray(t, float), np.asarray(y, float)

    def span(rid):
        ts = [np.asarray(t, float) for t, _ in runs[rid].values() if len(t)]
        return (min(float(t[0]) for t in ts), max(float(t[-1]) for t in ts)) if ts else None
    return Source(signal=signal, signals=lambda rid: {n: labels.get((rid, n)) for n in runs[rid]} if rid in runs else None,
                  span=span)


def _parted(a, b, labels=None, **kw):
    return where_parted(_source(a, b, labels), PartedRequest(runsA=["a"], runsB=["b"], **kw))


def _kinds(r, kind):
    return [e for e in r["story"] if e["kind"] == kind]


def _base():
    """A few calm signals the same in both runs (noise-free)."""
    return {"calm.x": (T, np.sin(T / 3)), "calm.y": (T, np.cos(T / 5))}


# ------------------------------------------------------------------ each kind
def test_outside_where_the_other_run_leaves_the_references_range_and_not_when_it_stays_inside():
    s = np.sin(T)
    r = _parted({**_base(), "s": (T, s)}, {**_base(), "s": (T, s + 2.0 * (T >= 10))})
    out = _kinds(r, "outside")
    assert len(out) == 1 and out[0]["signals"] == ["s"] and out[0]["run"] == "B" and out[0]["side"] == "above"
    assert out[0]["t"] == pytest.approx(10.0, abs=0.6) and out[0]["refRange"] == pytest.approx([-1, 1], abs=1e-3)
    r = _parted({**_base(), "s": (T, s)}, {**_base(), "s": (T, 0.9 * s)})               # parted, but inside A's range
    assert r["ranked"] and not _kinds(r, "outside")


def test_limit_when_one_run_rests_on_its_extreme_while_the_other_moves():
    s = np.sin(T / 2)
    r = _parted({**_base(), "u": (T, s)}, {**_base(), "u": (T, np.clip(1.6 * s, -1.2, 1.2))})
    lim = _kinds(r, "limit")
    assert lim and lim[0]["signals"] == ["u"] and lim[0]["value"] == pytest.approx(1.2) and lim[0]["side"] == "upper"
    assert lim[0]["t"] == pytest.approx(2 * np.arcsin(1.2 / 1.6), abs=0.05) and lim[0]["run"] == "B"
    both = _parted({**_base(), "u": (T, np.clip(1.6 * s, -1.2, 1.2))}, {**_base(), "u": (T, np.clip(1.7 * s, -1.2, 1.2))})
    assert both["ranked"] and not _kinds(both, "limit")                                # A rests there too


def _euler(pitch, flip_at=None):
    roll, yaw = 0.2 * np.sin(T), np.full(len(T), 30.0)
    if flip_at is not None:                                                            # past 90: roll and yaw jump
        roll, yaw = np.where(T >= flip_at, roll + 180, roll), np.where(T >= flip_at, -150.0, yaw)
    return {"att.roll [deg]": (T, roll), "att.pitch [deg]": (T, pitch), "att.yaw [deg]": (T, yaw)}


def test_singular_where_the_middle_angle_reaches_90_and_roll_and_yaw_are_marked_artefacts():
    climb = np.minimum(3.0 * np.clip(T - 10, 0, None), 89.9)
    up_to = 89.9 - np.abs(T - (10 + 89.9 / 3))                                         # up to 89.9 and back
    pitch = np.where(T < 10 + 89.9 / 3, climb, up_to)
    r = _parted({**_base(), **_euler(np.zeros(len(T)))}, {**_base(), **_euler(pitch, flip_at=10 + 89.9 / 3)})
    sg = _kinds(r, "singular")
    assert len(sg) == 1 and sg[0]["triple"]["pitch"] == "att.pitch [deg]" and sg[0]["margin"] == 3.0
    assert sg[0]["t"] == pytest.approx(10 + 87 / 3, abs=0.05) and sg[0]["value"] == pytest.approx(87, abs=0.1)
    by = {x["name"]: x for x in r["ranked"]}
    assert by["att.roll [deg]"]["artefact"] == "singular" and by["att.yaw [deg]"]["artefact"] == "singular"
    assert "artefact" not in by["att.pitch [deg]"]
    low = _parted({**_base(), **_euler(np.zeros(len(T)))}, {**_base(), **_euler(np.minimum(3.0 * np.clip(T - 10, 0, None), 80))})
    assert low["ranked"] and not _kinds(low, "singular")


def test_singular_in_radians_by_the_unit():
    pitch = np.radians(np.minimum(3.0 * np.clip(T - 10, 0, None), 89.0))
    a = {"b.roll [rad]": (T, np.zeros(len(T))), "b.pitch [rad]": (T, np.zeros(len(T))), "b.yaw [rad]": (T, np.zeros(len(T)) + 0.5)}
    b = {**a, "b.pitch [rad]": (T, pitch)}
    assert _kinds(_parted({**_base(), **a}, {**_base(), **b}), "singular")


def _q(pitch_deg):
    h = np.radians(pitch_deg) / 2
    return {"att.qw": (T, np.cos(h)), "att.qx": (T, np.zeros(len(T))), "att.qy": (T, np.sin(h)), "att.qz": (T, np.zeros(len(T)))}


def test_the_angle_between_the_two_runs_attitudes_is_ranked_as_a_signal_of_its_own():
    r = _parted({**_base(), **_q(np.zeros(len(T)))}, {**_base(), **_q(5.0 * (T >= 12))})
    name = ds.QUAT_NAME.format("att")
    x = next(x for x in r["ranked"] if x["name"] == name)
    assert x["pseudo"] == "attitudeAngle" and x["idA"] is None and x["t"] == pytest.approx(12.0, abs=0.02)
    assert x["peak"]["d"] == pytest.approx(5.0, abs=1e-6)
    same = _parted({**_base(), **_q(np.zeros(len(T)))}, {**_base(), **_q(np.zeros(len(T)))})
    assert not any(x["name"] == name for x in same["ranked"])


def test_nodata_and_ends():
    s = np.sin(T)
    nan = np.where(T >= 15, np.nan, s)
    r = _parted({**_base(), "s": (T, s)}, {**_base(), "s": (T, nan)})
    nd = _kinds(r, "nodata")       # B's numbers stop at 15 s (NaN to the end): its last number
    assert nd and nd[0]["run"] == "B" and nd[0]["cause"] == "nosamples" and nd[0]["t"] == pytest.approx(15.0, abs=0.02)
    mid = np.where((T >= 15) & (T < 20), np.nan, s)                   # a stretch of NaN it comes back from: a hole
    nd = _kinds(_parted({**_base(), "s": (T, s)}, {**_base(), "s": (T, mid)}), "nodata")
    assert nd and nd[0]["run"] == "B" and nd[0]["cause"] == "gap" and nd[0]["t0"] == pytest.approx(15.0, abs=0.02)
    k = T < 20
    r = _parted({**_base(), "s": (T, s)}, {"calm.x": (T, np.sin(T / 3)), "calm.y": (T, np.cos(T / 5)), "s": (T[k], s[k])})
    nd = _kinds(r, "nodata")
    assert nd and nd[0]["cause"] == "nosamples" and nd[0]["t"] == pytest.approx(19.99, abs=0.02)
    short = {n: (t[k], y[k]) for n, (t, y) in {**_base(), "s": (T, s)}.items()}
    r = _parted({**_base(), "s": (T, s)}, short)
    e = _kinds(r, "ends")
    assert e and e[0]["run"] == "B" and e[0]["by"] == pytest.approx(20.0, abs=0.02)
    assert not _kinds(_parted({**_base(), "s": (T, s)}, {**_base(), "s": (T, s)}), "ends")


def test_state_gives_both_values_by_their_texts():
    a = np.zeros(len(T))
    b = np.where(T >= 12, 1.0, 0.0)
    labels = {("a", "mode"): {0: "OK"}, ("b", "mode"): {0: "OK", 1: "FAULT"}}
    r = _parted({**_base(), "mode": (T, a)}, {**_base(), "mode": (T, b)}, labels)
    st = _kinds(r, "state")
    assert len(st) == 1 and st[0]["textA"] == "OK" and st[0]["textB"] == "FAULT" and st[0]["t"] == pytest.approx(12.0)
    assert st[0]["run"] == "B" and st[0]["otherSwitch"] is None and st[0]["rank"] == 1
    assert not _kinds(r, "outside") and not any(e["kind"] == "parted" and "mode" in e["signals"] for e in r["story"])


def test_a_few_level_number_is_a_state_its_switch_earlier_or_later_or_a_value_never_taken():
    """A gain scheduled in steps: B switches at 15 s, A makes the same switch at 21 s - one fact, said once."""
    def gain(at):
        return np.select([T >= at + 5, T >= at], [3.0, 4.5], 6.0)
    r = _parted({**_base(), "ctrl.kq": (T, gain(21.0))}, {**_base(), "ctrl.kq": (T, gain(15.0))})
    st = _kinds(r, "state")
    assert st[0]["run"] == "B" and st[0]["b"] == 4.5 and st[0]["a"] == 6.0 and st[0]["was"] == 6.0
    assert st[0]["t"] == pytest.approx(15.0) and st[0]["otherSwitch"] == pytest.approx(21.0) and st[0]["lag"] == pytest.approx(6.0)
    assert not any(e["kind"] in ("parted", "outside", "runaway", "limit") and "ctrl.kq" in e["signals"] for e in r["story"])
    early = _parted({**_base(), "ctrl.kq": (T, gain(15.0))}, {**_base(), "ctrl.kq": (T, gain(21.0))})
    st = _kinds(early, "state")[0]                                   # A switches first: the switching run is A
    assert st["run"] == "A" and st["otherSwitch"] == pytest.approx(21.0)
    never = _parted({**_base(), "ctrl.kq": (T, np.full(len(T), 6.0) + 0 * T + np.where(T > 39, 1.0, 0.0))},
                    {**_base(), "ctrl.kq": (T, np.where(T >= 15, 2.0, 6.0))})
    st = _kinds(never, "state")[0]
    assert st["b"] == 2.0 and st["otherSwitch"] is None


@pytest.mark.parametrize("growth, runaway", [("exp", True), ("ramp", False), ("square", False), ("fourth", False)])
def test_runaway_only_for_a_steady_doubling(growth, runaway):
    s = np.sin(T)
    dt = np.clip(T - 10, 0, None)
    add = {"exp": 1e-3 * (np.exp(0.5 * dt) - 1), "ramp": 0.1 * dt, "square": 0.01 * dt ** 2, "fourth": 1e-4 * dt ** 4}[growth]
    r = _parted({**_base(), "s": (T, s)}, {**_base(), "s": (T, s + add)})
    ra = _kinds(r, "runaway")
    assert bool(ra) == runaway, ra
    if runaway:
        assert ra[0]["doubling"] == pytest.approx(np.log(2) / 0.5, rel=0.1) and ra[0]["run"] == "B"


def test_the_cascade_when_most_of_the_rest_part_at_once_and_not_for_a_chain():
    a = {**_base(), **{f"s{i}": (T, np.sin(T + i)) for i in range(10)}}
    b = dict(a)
    b["s0"] = (T, np.sin(T) + 0.5 * (T >= 5))                                         # the first parting
    for i in range(1, 9):                                                              # eight together at 20 s
        b[f"s{i}"] = (T, np.sin(T + i) + 0.5 * (T >= 20 + 0.03 * i))
    r = _parted(a, b)
    cas = _kinds(r, "cascade")
    assert len(cas) == 1 and cas[0]["t"] == pytest.approx(20.03, abs=0.02) and cas[0]["count"] == 8
    # not parted before it: s1..s8 - s9 and the two calm ones hold the very same samples in both runs, cannot part and
    # are not counted (an identical bystander changes nothing: test_bystanders_the_same_in_both_runs_change_nothing)
    assert cas[0]["of"] == 8
    by = {x["name"]: x for x in r["ranked"]}
    assert by["s8"].get("afterCascade") and not by["s1"].get("afterCascade") and not by["s0"].get("afterCascade")
    assert not any(e["kind"] == "parted" and e["t"] >= cas[0]["t"] for e in r["story"]) and r["storyLeft"] >= 1
    chain = dict(a)
    for i in range(1, 9):                                                              # one after another, 2 s apart
        chain[f"s{i}"] = (T, np.sin(T + i) + 0.5 * (T >= 5 + 2 * i))
    assert not _kinds(_parted(a, chain), "cascade")


def test_the_reference_decides_whose_events_they_are():
    s = np.sin(T)
    a, b = {**_base(), "s": (T, s)}, {**_base(), "s": (T, s + 2.0 * (T >= 10))}
    assert _kinds(_parted(a, b), "outside")
    assert not _kinds(_parted(a, b, reference="B"), "outside")                         # A stays inside B's range
    assert _kinds(_parted(b, a, reference="B"), "outside")[0]["run"] == "A"


# ------------------------------------------------------------------ nothing different: no story
def _recorded(kind, seed):
    """One system recorded twice with its own noise each (8 signals: a triple and a quaternion of a calm attitude, a
    command resting on its limit alike, a state, plain measured signals)."""
    from scipy.signal import butter, lfilter
    rng = np.random.default_rng(seed)
    t = np.round(np.arange(0, 60, 0.001), 6)
    n = len(t)
    bb, aa = butter(2, 0.02)
    pitch = 10 * np.sin(t / 4)
    cmd = np.clip(2 * np.sin(t / 3), -1.5, 1.5)
    mode = (np.sin(t / 7) > 0).astype(float)

    def noisy(y, sd):
        if kind == "white":
            return y + rng.normal(0, sd, n)
        if kind == "coloured":
            return y + lfilter(bb, aa, rng.normal(0, 5 * sd, n))
        return np.round((y + rng.normal(0, 0.4 * sd, n)) / sd) * sd                  # an ADC: steps of one sd
    h = np.radians(noisy(pitch, 0.05)) / 2
    return {"att.roll [deg]": (t, noisy(np.zeros(n), 0.05)), "att.pitch [deg]": (t, noisy(pitch, 0.05)),
            "att.yaw [deg]": (t, noisy(30 + np.zeros(n), 0.05)),
            "att.qw": (t, np.cos(h)), "att.qx": (t, np.zeros(n)), "att.qy": (t, np.sin(h)), "att.qz": (t, np.zeros(n)),
            "ctrl.cmd": (t, cmd), "mode": (t, mode), "speed": (t, noisy(20 + np.sin(t / 2), 0.1)),
            # two versions of two quantities (an estimate and a measurement): pairDrift must stay silent
            "est.pitch [deg]": (t, noisy(pitch + 0.2, 0.05)), "meas.pitch [deg]": (t, noisy(pitch, 0.05)),
            "est.rate [deg/s]": (t, noisy(2.5 * np.cos(t / 4), 0.05)), "meas.rate [deg/s]": (t, noisy(2.5 * np.cos(t / 4), 0.05)),
            "temp": (t, noisy(15 + 0.01 * t, 0.05))}


def _no_quaternion(rec):
    return {n: v for n, v in rec.items() if not n.startswith("att.q")}


@pytest.mark.parametrize("kind", ["white", "coloured", "adc"])
def test_nothing_different_tells_no_story_over_eight_seeds(kind):
    labels = {(r, "mode"): {0: "IDLE", 1: "RUN"} for r in ("a", "b")}
    keep = _no_quaternion if kind == "coloured" else (lambda rec: rec)     # coloured: see the test below
    for seed in range(8):
        r = _parted(keep(_recorded(kind, 2 * seed)), keep(_recorded(kind, 2 * seed + 1)), labels)
        assert r["story"] == [] and r["storyLeft"] == 0, (kind, seed, r["story"][:2])


def test_a_quaternion_of_a_noisy_attitude_in_coloured_noise_tells_no_story():
    r = _parted(_recorded("coloured", 0), _recorded("coloured", 1))
    assert r["story"] == []


# ------------------------------------------------------------------ the examples
def _files(*paths):
    from app.store import Store
    import contextlib
    import sys
    st = Store()
    with contextlib.redirect_stdout(sys.stderr):
        ids = [st.open_file(p).id for p in paths]
    return st, ids


def test_the_pump_pair_short_and_true():
    ex = os.path.join(ROOT, "examples", "param_change")
    st, (a, b) = _files(os.path.join(ex, "pump_kt050.csv"), os.path.join(ex, "pump_kt055.csv"))
    r = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b]))
    kinds = [e["kind"] for e in r["story"]]
    # the torque (a few levels: kt x a stepped current) takes a value A never has, then the chain parts, then B
    # (10 % more torque) goes beyond anything A did when the current is raised
    assert set(kinds) == {"state", "parted", "outside"} and r["story"][0]["first"]
    tq = r["story"][0]
    assert tq["kind"] == "state" and tq["signals"][0].startswith("motor.torque") and tq["t"] == pytest.approx(3.0)
    assert (tq["a"], tq["b"]) == (pytest.approx(1.0), pytest.approx(1.1)) and tq["otherSwitch"] is None
    # (WCH-1: pump.flow 3.1 .. 4.94 s and line.pressure 4.4 .. 7.16 s overlap: one line, in the order of their middle times)
    assert [n.split(" [")[0] for e in _kinds(r, "parted") for n in e["signals"]][:3] == ["shaft.speed", "pump.flow", "line.pressure"]
    assert _kinds(r, "outside")[0]["signals"][0].startswith("shaft.speed")
    assert len(r["story"]) <= 8 and not any(x.get("afterCascade") for x in r["ranked"])
    rb = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b], reference="B"))
    assert {e["kind"] for e in rb["story"]} == {"state", "parted"}                   # A never leaves B's range


def test_the_navigation_fault_told_in_the_models_order():
    ex = os.path.join(ROOT, "examples", "nav_fault")
    st, (a, b) = _files(os.path.join(ex, "ref.csv"), os.path.join(ex, "fault.csv"))
    r = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b]))
    story = r["story"]

    def at(pred):
        return next(i for i, e in enumerate(story) if pred(e))
    # the first parting: the navigation's rate against its truth (the estimate-against-truth pair), at the fault
    first = at(lambda e: e.get("first"))
    assert first == 0 and story[0]["kind"] == "parted" and "nav.q [deg/s]" in story[0]["signals"]
    assert story[0]["t"] == pytest.approx(8.0, abs=0.1)
    rel = at(lambda e: e["kind"] == "relation")                   # the estimate stops tracking its truth
    assert {"nav.q [deg/s]", "true.q [deg/s]"} <= set(story[rel]["signals"]) and ["nav.pitch [deg]", "true.pitch [deg]"] in story[rel]["pairs"]
    attitude_out = at(lambda e: e["kind"] == "outside" and any(v["label"] == "true.q (w, x, y, z)" for v in e.get("vgroups", [])))
    status = at(lambda e: e["kind"] == "state" and e["signals"] == ["nav.status"])
    # a second error caused by the first: the gain scheduled on the (wrong) estimated speed switches 2.5 s early
    gain = at(lambda e: e["kind"] == "state" and e["signals"] == ["ctrl.kq"])
    kq = story[gain]
    assert kq["run"] == "B" and (kq["a"], kq["b"]) == (6.0, 4.5) and kq["otherSwitch"] == pytest.approx(21.72, abs=0.05)
    assert kq["scheduledBy"]["name"] == "nav.speed [m/s]" and kq["scheduledBy"]["levels"][0]["at"] == pytest.approx(27, abs=0.05)
    assert kq["after"]["signals"] == ["nav.speed [m/s]"] and kq["after"]["kind"] == "parted"
    assert not any(e["kind"] == "parted" and "ctrl.kq" in e["signals"] for e in story)       # said once
    singular = at(lambda e: e["kind"] == "singular")
    limit = at(lambda e: e["kind"] == "limit" and e["signals"] == ["ctrl.elevator [deg]"])
    runaway = at(lambda e: e["kind"] == "runaway")
    cascade = at(lambda e: e["kind"] == "cascade")
    ends = at(lambda e: e["kind"] == "ends")
    assert first < rel < attitude_out < status < gain < singular < limit < runaway < cascade < ends
    assert story[singular]["artefacts"][0]["signals"] == ["true.roll [deg]", "true.yaw [deg]"]
    assert any(x["kind"] == "jump" for x in story[singular]["artefacts"])       # the jump found, explained by it
    assert story[status]["textB"] == "DEGRADED" and story[status]["textA"] == "OK"
    assert story[singular]["value"] == pytest.approx(87, abs=1.5) and story[singular]["run"] == "B"
    assert story[limit]["value"] == pytest.approx(-25.0) and story[ends]["run"] == "B"
    assert story[ends]["by"] == pytest.approx(2.94, abs=0.1)
    by = {x["name"]: x for x in r["ranked"]}
    assert by["true.roll [deg]"]["artefact"] == "singular" and by["true.yaw [deg]"]["artefact"] == "singular"
    assert by[ds.QUAT_NAME.format("true")]["pseudo"] == "attitudeAngle"
    assert by["imu.ax [m/s/s]"].get("afterCascade") and not by["nav.q [deg/s]"].get("afterCascade")
    lf = r["lookFirst"]
    assert lf["parted"]["t"] == story[0]["t"] and lf["event"]["kind"] == "relation"


def test_a_million_samples_in_seconds():
    """Timing: 1M samples x 4 signals, one runaway, one outside, a limit (the account on top of the ranking)."""
    t = np.arange(0, 1000, 0.001)
    s = np.sin(t / 10)
    dt = np.clip(t - 500, 0, None)
    a = {"s": (t, s), "u": (t, np.sin(t / 7)), "v": (t, np.cos(t / 9)), "w": (t, np.sin(t / 13))}
    b = {"s": (t, s + 1e-3 * (np.exp(0.02 * dt) - 1)), "u": (t, np.clip(1.5 * np.sin(t / 7), -1.2, 1.2)),
         "v": (t, np.cos(t / 9)), "w": (t, np.sin(t / 13))}
    t0 = time.perf_counter()
    r = _parted(a, b)
    took = time.perf_counter() - t0
    assert {"runaway", "limit", "outside"} <= {e["kind"] for e in r["story"]}
    assert took < 30, took


# ------------------------------------------------------------------ the command line
def test_the_cli_tells_the_story_as_the_route(capsys):
    import contextlib
    import json
    import sys
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    from signalviewer.cli import main
    jsonschema = pytest.importorskip("jsonschema")
    ex = os.path.join(ROOT, "examples", "nav_fault")
    a, b = os.path.join(ex, "ref.csv"), os.path.join(ex, "fault.csv")
    assert main(["parted", a, b]) == 0
    out = capsys.readouterr().out.splitlines()
    head = next(i for i, ln in enumerate(out) if ln.startswith("What happened, in order (A is the reference"))
    answer = next(ln for ln in out if " came first" in ln)               # the one answer, on top
    assert "ctrl.elevator" in answer and "nav.q" in answer and out.index(answer) < head
    assert out[head - 1].startswith("Also worth a look: the first thing B did that A never did")
    assert head < next(i for i, ln in enumerate(out) if ln.startswith("Parted, earliest first"))
    lines = out[head + 1:]
    assert "parted first" in lines[0] and "nav.q" in lines[0]
    assert "nav.q no longer tracks true.q in B" in lines[1]
    assert any("ctrl.kq steps from 6 to 4.5 in B, where A stays at 6 (A steps to it at 21.72 s" in ln
               and "it switches when nav.speed crosses 27, 30 in both runs; 10.8 s after nav.speed parted" in ln for ln in lines)
    assert main(["parted", a, b, "--full-story"]) == 0
    full = capsys.readouterr().out
    assert full.count("\n") > len(out) and "left everything A did" in full
    assert any("the angles are singular here" in ln and "true.pitch" in ln for ln in lines)
    assert any("ctrl.elevator rests on its lower limit -25 in B only" in ln for ln in lines)
    assert any("the cascade - what parts after it is a consequence" in ln for ln in lines)
    assert any("B ends here" in ln for ln in lines)
    assert main(["parted", a, b, "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    with open(os.path.join(ROOT, "docs", "results.schema.json"), encoding="utf-8") as f:
        jsonschema.validate(doc, json.load(f))
    with contextlib.redirect_stdout(sys.stderr):
        ra, rb = store.open_file(a, {}).id, store.open_file(b, {}).id
    try:
        r = TestClient(app).post("/api/divergence", json={"runsA": [ra], "runsB": [rb]}).json()
    finally:
        store.remove(ra)
        store.remove(rb)
    inv = doc["investigation"]
    assert [(e["kind"], e["signals"]) for e in inv["story"]] == [(e["kind"], e["signals"]) for e in r["story"]]
    assert np.allclose([e["t"] for e in inv["story"]], [e["t"] for e in r["story"]]) and inv["storyLeft"] == r["storyLeft"]
    assert main(["parted", a, b, "--reference", "B"]) == 0
    said = capsys.readouterr().out
    assert "B is the reference" in said and "the first thing A did that B never did" in said
    assert "the angles are singular here" in said and "pitch left everything" not in said  # said whoever is the reference


# ------------------------------------------------------------------ one fact, one line; the estimate against the truth
def test_a_vectors_components_are_one_line_under_its_name():
    a = {**_base(), **{f"vel.v{c} [m/s]": (T, np.sin(T + i)) for i, c in enumerate("xyz")}}
    b = {**_base(), **{f"vel.v{c} [m/s]": (T, np.sin(T + i) + 0.5 * (T >= 10 + 0.5 * i)) for i, c in enumerate("xyz")}}
    r = _parted(a, b)
    lines = [e for e in r["story"] if e["kind"] == "parted"]
    assert len(lines) == 1 and lines[0]["vgroups"][0]["label"] == "vel.v (x, y, z)"
    assert sorted(lines[0]["signals"]) == sorted(a)[2:] or set(lines[0]["signals"]) == {"vel.vx [m/s]", "vel.vy [m/s]", "vel.vz [m/s]"}
    assert ds.vector_groups(["a.x", "a.y", "b.q"]) == [] and ds.vector_groups(["p.speed", "p.seed"]) == []
    # W8: a line names only the components it holds - two of three: those two; one: by its own name
    b2 = {**b, "vel.vz [m/s]": a["vel.vz [m/s]"]}
    lines = [e for e in _parted(a, b2)["story"] if e["kind"] == "parted"]
    assert len(lines) == 1 and lines[0]["vgroups"][0]["label"] == "vel.v (x, y)"
    b1 = {**b2, "vel.vy [m/s]": a["vel.vy [m/s]"]}
    lines = [e for e in _parted(a, b1)["story"] if e["kind"] == "parted"]
    assert len(lines) == 1 and not lines[0].get("vgroups") and lines[0]["signals"] == ["vel.vx [m/s]"]


def test_a_relation_that_holds_in_the_reference_and_breaks_in_the_other_run():
    """Found from the data alone (names only word it): x tracks y in A; in B x drifts away from y from 12 s."""
    y = np.sin(T / 3)
    a = {**_base(), "p [m]": (T, y), "q [m]": (T, y + 0.001 * np.sin(5 * T))}
    b = {**_base(), "p [m]": (T, y), "q [m]": (T, y + 0.001 * np.sin(5 * T) + 0.1 * np.clip(T - 12, 0, None))}
    r = _parted(a, b)
    rel = _kinds(r, "relation")
    assert len(rel) == 1 and set(rel[0]["signals"]) == {"p [m]", "q [m]"} and rel[0]["run"] == "B"
    assert rel[0]["t"] == pytest.approx(12.0, abs=0.2) and rel[0]["back"] is None
    loose = {**a, "q [m]": (T, y + 0.3 * np.sin(1.3 * T))}                           # tracks only loosely in A
    assert not _kinds(_parted(loose, {**loose, "q [m]": (T, loose["q [m]"][1] + 0.1 * np.clip(T - 12, 0, None))}), "relation")
    other_unit = {**_base(), "p [m]": (T, y), "q [s]": (T, y)}                       # different units: never paired
    assert not _kinds(_parted(other_unit, {**other_unit, "q [s]": (T, y + 0.1 * np.clip(T - 12, 0, None))}), "relation")
    blip = {**a, "q [m]": (T, a["q [m]"][1] + 0.5 * ((T >= 12) & (T < 12.5)))}       # breaks and comes back: no
    assert not _kinds(_parted(a, blip), "relation")


def test_a_jump_in_one_run_only_and_never_a_step_both_share():
    s = np.sin(T / 4)
    r = _parted({**_base(), "s": (T, s)}, {**_base(), "s": (T, s + 3.0 * (T >= 20))})
    j = _kinds(r, "jump")
    assert len(j) == 1 and j[0]["t"] == pytest.approx(20.0, abs=0.011) and j[0]["size"] == pytest.approx(3.0, abs=0.01)
    both = {**_base(), "s": (T, s + 3.0 * (T >= 20))}                                 # the same step in both runs
    assert not _kinds(_parted(both, {**both, "s": (T, both["s"][1] + 0.2 * (T >= 25))}), "jump")


def test_a_held_value_is_neither_a_jump_nor_a_limit():
    """M6: a value sampled at 1 Hz and held on a 100 Hz grid (sample and hold) against the smooth one: its ordinary
    update is compared with the reference's change over the same second - no jump - and resting on its highest for
    one update is what it does at every value - no limit. A real jump of the held one (a step of 1.5 at one update) is
    still told."""
    s = np.sin(T / 2)
    held = np.sin(np.floor(T) / 2)
    r = _parted({**_base(), "u": (T, s)}, {**_base(), "u": (T, held)})
    assert r["ranked"] and not _kinds(r, "jump") and not _kinds(r, "limit")
    r = _parted({**_base(), "u": (T, s)}, {**_base(), "u": (T, held + 1.5 * (T >= 20))})
    j = _kinds(r, "jump")
    assert j and j[0]["t"] == pytest.approx(20.0) and j[0]["run"] == "B"


def test_a_limit_holds_longer_than_the_signal_holds_any_other_value():
    """M6: holding a value is this signal's ordinary behaviour when it holds others as long (the nose held while
    hovering): on its lowest for as long as elsewhere is no limit; a clip held longer than any other hold is."""
    s = np.sin(T / 2)
    hover = np.where((T >= 12) & (T < 15), -1.0, np.where((T >= 5) & (T < 8), np.sin(2.5), np.clip(s, -0.999, 1)))
    r = _parted({**_base(), "u": (T, s)}, {**_base(), "u": (T, hover)})
    assert not _kinds(r, "limit")


def _charge(seed, n=len(T)):
    """A charge counted from a current measured with noise: the running sum of independent noise on a common draw."""
    cur = 10 + 3 * np.sin(T / 4) + np.random.default_rng(seed).normal(0, 0.5, n)
    return np.cumsum(cur) * 0.01 / 3600


def test_two_sums_of_noise_drift_apart_quietly_and_are_never_where_to_look_first():
    """M1: two integrals of independent noise part - truly, by nothing that happened: told as one quiet `drift` line,
    never `first` / where to look first when something with an event parts (here a step at 25 s)."""
    a = {**_base(), "bat.charge [Ah]": (T, _charge(1)), "x": (T, np.sin(T))}
    b = {**_base(), "bat.charge [Ah]": (T, _charge(2)), "x": (T, np.sin(T) + 0.5 * (T >= 25))}
    r = _parted(a, b)
    dr = _kinds(r, "drift")
    assert "bat.charge [Ah]" in [x["name"] for x in r["ranked"]] and len(dr) == 1 and dr[0]["signals"] == ["bat.charge [Ah]"]
    assert dr[0]["brief"] and not dr[0].get("first")
    assert r["lookFirst"]["parted"]["signals"] == ["x"] and r["lookFirst"]["parted"]["t"] == pytest.approx(25.0)
    assert next(x for x in r["ranked"] if x["name"] == "bat.charge [Ah]")["drift"] == "walk"
    assert not [x for x in r["ranked"] if (x.get("follows") or {}).get("name") == "bat.charge [Ah]"]
    assert not [e for e in r["story"] if e["kind"] in ("outside", "runaway", "limit", "jump") and "bat.charge [Ah]" in e["signals"]]
    # alone, the drift is the first parting - said as what it is
    r = _parted({**_base(), "bat.charge [Ah]": (T, _charge(1))}, {**_base(), "bat.charge [Ah]": (T, _charge(2))})
    assert r["lookFirst"]["parted"]["kind"] == "drift"


@pytest.mark.parametrize("change", ["ramp", "offset"])
def test_a_real_ramp_or_offset_on_a_sum_of_noise_is_still_a_parting(change):
    """M1: on two sums of independent noise (their walk's spread over the run, sigma sqrt(n), is 1.2e-4), a slow ramp
    (a trend in the increments, 7.5e-4 at the end: 6 x the spread) or a small offset (one increment far beyond the
    others, 2e-4) is no random walk: told as a parting, first. (A ramp within about 3 x the walk's own spread cannot
    be told from it: over 100 seeds a ramp of 4 x is read as a walk 17 times, of 6 x never; a pure walk 98 times.)"""
    add = 3e-5 * np.clip(T - 15, 0, None) if change == "ramp" else 2e-4 * (T >= 20)
    r = _parted({**_base(), "bat.charge [Ah]": (T, _charge(1))}, {**_base(), "bat.charge [Ah]": (T, _charge(2) + add)})
    assert not _kinds(r, "drift") and r["lookFirst"]["parted"]["signals"] == ["bat.charge [Ah]"]
    assert r["lookFirst"]["parted"]["kind"] in ("parted",)


def test_a_scheduled_value_says_what_it_switches_on_only_when_sure():
    v_a, v_b = 20 + 0.5 * T + np.sin(T / 5), 20 + 0.7 * T + np.sin(T / 5)     # the scheduling signal, faster in B

    def gain(v):
        return np.select([v >= 35, v >= 30], [1.0, 2.0], 3.0)
    a = {**_base(), "sched.v": (T, v_a), "ctrl.k": (T, gain(v_a)), "noise.n": (T, np.sin(37 * T))}
    b = {**_base(), "sched.v": (T, v_b), "ctrl.k": (T, gain(v_b)), "noise.n": (T, np.sin(37 * T) + 0.1 * (T > 5))}
    st = next(e for e in _parted(a, b)["story"] if e["kind"] == "state")
    assert st["scheduledBy"]["name"] == "sched.v" and [lv["at"] for lv in st["scheduledBy"]["levels"]] == pytest.approx([30, 35], abs=0.02)
    assert st["after"]["signals"] == ["sched.v"]
    same_time = _parted({**_base(), "ctrl.k": (T, gain(v_a)), "x": (T, np.sin(T))},
                        {**_base(), "ctrl.k": (T, np.select([v_a >= 35, v_a >= 30], [1.0, 2.5], 3.0)), "x": (T, np.sin(T) + 1.0 * (T > 5))})
    assert not any(e.get("scheduledBy") for e in same_time["story"])                 # the switches at the same times


def test_level_signals_switching_together_are_one_line_and_say_when_they_come_back():
    trip = np.where((T >= 12) & (T < 20), 1.0, 0.0)
    a = {**_base(), "p.trip": (T, np.zeros(len(T))), "p.fan": (T, np.zeros(len(T)))}
    b = {**_base(), "p.trip": (T, trip), "p.fan": (T, trip)}
    st = _kinds(_parted(a, b), "state")
    assert len(st) == 1 and sorted(st[0]["signals"]) == ["p.fan", "p.trip"] and st[0]["back"] == pytest.approx(20.0)


def test_a_burst_answering_a_common_input_is_not_a_cascade():
    from story_pairs import pair_b
    a, b = pair_b()
    assert not _kinds(_parted(a, b), "cascade")


# ------------------------------------------------------------------ general properties, on pairs from other fields
def _hold(s, t):
    i = int(np.searchsorted(s[0], t, side="right")) - 1
    return float(s[1][max(i, 0)])


def _check(a, b, r):
    """What must hold for every account: in time order; the first line is the first parting; no fact told twice;
    the brief account a subset of the full one, in its order, at most 2 E + 1 lines; every told event true of the
    series."""
    story = r["story"]
    assert [e["t"] for e in story] == sorted(e["t"] for e in story)
    if not story:
        return
    first = next(e for e in story if e["kind"] in ("parted", "state", "pairDrift"))
    assert first.get("first") and first["brief"] and r["lookFirst"]["parted"]["t"] == first["t"]
    for kind in {e["kind"] for e in story}:
        names = [n for e in story if e["kind"] == kind for n in e["signals"]]
        assert len(names) == len(set(names)), kind
    brief = [e for e in story if e["brief"]]
    events = [e for e in brief if e["kind"] != "parted"]
    assert len(brief) <= 2 * len(events) + 1
    ref, oth = (a, b) if r["reference"] == "A" else (b, a)
    for e in story:
        n = e["signals"][0] if e["signals"] else None
        if e["kind"] == "outside":
            lo, hi = e["refRange"]
            v = _hold(oth[n], e["t"])
            assert v == pytest.approx(e["value"]) and (v > hi or v < lo)
            rs = ref[n]
            m = (rs[0] >= r["range"]["t0"]) & (rs[0] <= r["range"]["t1"])
            assert np.nanmin(rs[1][m]) >= lo - 1e-9 and np.nanmax(rs[1][m]) <= hi + 1e-9
        elif e["kind"] == "jump":
            s = (a if e["run"] == "A" else b)[n]
            i = int(np.searchsorted(s[0], e["t"]))
            assert s[1][i] == pytest.approx(e["to"]) and s[1][i - 1] == pytest.approx(e["from"])
        elif e["kind"] == "relation":
            x, y = e["signals"][:2]
            o = a if e["run"] == "A" else b
            d = np.interp(e["t"], *o[x]) - np.interp(e["t"], *o[y])
            assert not (e["refRange"][0] <= d <= e["refRange"][1])
        elif e["kind"] == "limit":
            s = (a if e["run"] == "A" else b)[n]
            end = e["until"] if e["until"] is not None else s[0][-1]
            m = (s[0] >= e["t"]) & (s[0] <= end)
            assert np.all(s[1][m] == e["value"])
        elif e["kind"] == "state":
            assert _hold(a[n], e["t"]) == e["a"] and _hold(b[n], e["t"]) == e["b"] and e["a"] != e["b"]
            if e.get("back") is not None:
                assert _hold(a[n], e["back"]) == _hold(b[n], e["back"])
        elif e["kind"] == "ends":
            ends = {"A": max(s[0][-1] for s in a.values()), "B": max(s[0][-1] for s in b.values())}
            assert ends[e["run"]] == pytest.approx(e["end"], abs=0.02)


def _series(path):
    import contextlib
    import sys
    from app.store import Store
    st = Store()
    with contextlib.redirect_stdout(sys.stderr):
        rid = st.open_file(path).id
    src = st._source()
    return {n: tuple(np.asarray(v, float) for v in src.signal(f"{rid}/{n}")) for n in src.signals(rid)}


def _all_pairs():
    from story_pairs import pair_a, pair_b, pair_c, pair_d
    out = {"a": pair_a(), "b": pair_b(), "c": pair_c(), "d": pair_d()}
    for key, (x, y) in {"pump": ("param_change/pump_kt050.csv", "param_change/pump_kt055.csv"),
                        "nav": ("nav_fault/ref.csv", "nav_fault/fault.csv"),
                        "homework": ("homework/step_sim.mat", "homework/step_measured.csv")}.items():
        out[key] = (_series(os.path.join(ROOT, "examples", x)), _series(os.path.join(ROOT, "examples", y)))
    return out


@pytest.mark.parametrize("reference", ["A", "B"])
def test_every_account_holds_the_general_properties(reference):
    for key, (a, b) in _all_pairs().items():
        r = _parted(a, b, reference=reference)
        try:
            _check(a, b, r)
        except AssertionError as err:
            raise AssertionError(f"{key}: {err}") from err


def test_an_identical_pair_tells_nothing():
    for key, (a, _) in _all_pairs().items():
        r = _parted(a, a)
        assert r["story"] == [] and r["lookFirst"] == {"parted": None, "event": None}, key


def test_the_brief_accounts_of_other_fields():
    """What a careful engineer would say, written before the code ran (tests/story_pairs.py)."""
    from story_pairs import pair_a, pair_b, pair_c, pair_d
    brief = {k: [e for e in _parted(*f())["story"] if e["brief"]] for k, f in
             (("a", pair_a), ("b", pair_b), ("c", pair_c), ("d", pair_d))}
    # (a) one gain: one line - u first at the step, the rest with it; no drama
    assert [e["kind"] for e in brief["a"]] == ["parted"] and brief["a"][0]["signals"] == ["ctl.u"]
    assert brief["a"][0]["t"] == pytest.approx(1.0) and {n for x in brief["a"][0]["then"] for n in x["signals"]} == {"ctl.e", "plant.v", "plant.y"}
    # (b) model against measurement: the offset from the start, the delayed step folded in; no cascade. IV10: the
    # measurement IS the model 0.05 s later (story_pairs.pair_b: every signal but the reference r delayed) - said first
    assert [e["kind"] for e in brief["b"]] == ["shift", "parted"] and brief["b"][1]["signals"] == ["plant.y"]
    sh = brief["b"][0]
    assert sh["later"] == pytest.approx(0.05, abs=2e-3) and {"ctl.e", "ctl.u"} <= set(sh["signals"])
    assert "ctl.r" not in sh["signals"] and sh["explains"] == "some"
    # (c) a protection trips and recovers: every event says when it ends
    kinds = [e["kind"] for e in brief["c"]]
    assert kinds[0] == "state" and brief["c"][0]["signals"] == ["oven.load [W]"]
    assert {"limit", "outside", "state"} <= set(kinds) and "cascade" not in kinds
    trip = next(e for e in brief["c"] if e["kind"] == "state" and "prot.trip" in e["signals"])
    assert sorted(trip["signals"]) == ["prot.fan", "prot.trip"] and trip["back"] is not None
    assert next(e for e in brief["c"] if e["kind"] == "limit")["until"] is not None
    # (d) a late short disturbance: one line, no cascade
    assert [e["kind"] for e in brief["d"]] == ["parted"] and brief["d"][0]["t"] == pytest.approx(15.0)


def test_nav_fault_with_neutral_names_tells_the_same_sequence_of_facts():
    """The guard against fitting the example: every signal renamed s1 .. sN (only the units kept, for pairing). No
    name gives a role away, so the singular explanation and the attitude angle are gone - and only they."""
    import re
    a = _series(os.path.join(ROOT, "examples", "nav_fault", "ref.csv"))
    b = _series(os.path.join(ROOT, "examples", "nav_fault", "fault.csv"))
    ren = {n: f"s{i + 1}" + ("".join(f" {u}" for u in re.findall(r"\[[^\]]*\]$", n))) for i, n in enumerate(a)}
    back = {v: k for k, v in ren.items()}
    named = _parted(a, b)
    neutral = _parted({ren[n]: v for n, v in a.items()}, {ren[n]: v for n, v in b.items()})
    _check({ren[n]: v for n, v in a.items()}, {ren[n]: v for n, v in b.items()}, neutral)

    def facts(r, names):
        brief = [e for e in r["story"] if e["brief"]]
        tell = []
        for e in brief:
            sig = {names(n) for n in e["signals"]}
            tell.append((e["kind"], e["t"], sig))
        return tell
    nb = facts(named, lambda n: n)
    rb = facts(neutral, lambda n: back[n])
    order = ["first", "relation", "outside", "kq", "break", "limit", "runaway", "cascade", "ends"]

    def where(tell, what):
        if what == "first":
            return 0
        if what == "kq":
            return next(i for i, (k, _, s) in enumerate(tell) if k == "state" and s == {"ctrl.kq"})
        if what == "break":     # at the singular attitude: the singular line (named) - the jump (neutral)
            return next(i for i, (k, t, _) in enumerate(tell) if k in ("singular", "jump"))
        return next(i for i, (k, _, _) in enumerate(tell) if k == what)
    assert [where(nb, w) for w in order] == sorted(where(nb, w) for w in order)
    assert [where(rb, w) for w in order] == sorted(where(rb, w) for w in order)
    # the same facts, apart from the explanation: named partings / relations / states / limit / runaway / cascade / end
    same = ("relation", "state", "limit", "runaway", "cascade", "ends")
    assert [(k, t) for k, t, _ in nb if k in same and not (k == "state" and t == pytest.approx(26.78))] == \
        [(k, t) for k, t, _ in rb if k in same and not (k == "state" and t == pytest.approx(26.78))]
    jump = next(e for e in neutral["story"] if e["kind"] == "jump")              # found without knowing the angles
    assert back[jump["signals"][0]] == "true.roll [deg]" and jump["t"] == pytest.approx(26.78, abs=0.03)
    assert not _kinds(neutral, "singular") and not any(x.get("pseudo") for x in neutral["ranked"])
    assert _kinds(named, "singular")[0]["artefacts"]                              # with the names: explained, folded


def test_a_hole_in_one_runs_samples_is_told_as_no_data_with_where_it_is():
    """svcore/divergence.py `gaps` reach the account: a nodata line (cause "gap") with the hole - or the count and the
    longest -, said by the one wording of the report and the CLI, in English and Hebrew."""
    from app.reportparts_investigate import story_sentence
    from tests.test_divergence_invariants import ask
    t = np.round(np.arange(0, 60, 0.01), 9)
    y = np.sin(t) + 0.5 * np.sin(7.3 * t)
    keep = (t < 30) | (t > 35)
    res = ask({"x": (t, y)}, {"x": (t[keep], y[keep])}, align="aligned")
    e = next(e for e in res["story"] if e["kind"] == "nodata")
    assert (e["cause"], e["run"], e["count"]) == ("gap", "B", 1) and e["brief"]
    assert e["t0"] == pytest.approx(29.99) and e["t1"] == pytest.approx(35.01)
    assert story_sentence(e, "A") == "x: no samples in B from 29.99 to 35.01 s - not compared there"
    assert "אין דגימות" in story_sentence(e, "A", "he")
    keep2 = keep & ((t < 40) | (t > 41))
    e2 = next(e for e in ask({"x": (t, y)}, {"x": (t[keep2], y[keep2])}, align="aligned")["story"] if e["kind"] == "nodata")
    assert e2["count"] == 2 and e2["t1"] - e2["t0"] == pytest.approx(5.02)
    assert story_sentence(e2, "A").startswith("x: no samples in B 2 times - the longest from 29.99 to 35.01 s")
    assert not [e for e in ask({"x": (t, y)}, {"x": (t[keep], y[keep])}, align="aligned", range="span", t0=40.0,
                               t1=60.0)["story"] if e["kind"] == "nodata"]      # a hole outside the range asked: nothing


def test_two_noise_floors_are_compared_by_level_and_scatter_with_nothing_left_to_say():
    from signalviewer.investigation import parted_lines
    from tests.test_divergence_invariants import ask
    t = np.round(np.arange(0, 60, 0.01), 9)
    rng = np.random.default_rng(3)
    res = ask({"n": (t, rng.normal(0, 1, len(t)))}, {"n": (t, rng.normal(0, 1, len(t)))})
    assert res["same"][0]["onlyNoise"] and "unrelated" not in res["same"][0]
    text = "\n".join(parted_lines({**res, "a": {"name": "a", "file": "a"}, "b": {"name": "b", "file": "b"}}))
    assert "No signal left its own noise." in text and "share no common" not in text
    assert "of which nothing but noise in both runs - only their level and scatter were compared: n" in text


def test_a_switch_is_told_at_one_moment_in_the_account_and_the_table():
    """N-M3: a level signal's switch is exact to the sample - the account and the ranking give the same moment (the
    level's uncertainty of +-3 s was the account's window and the table's another)."""
    rng = np.random.default_rng(5)
    a = {**_base(), "mode": (T, np.where(T >= 10.0, 1.0, 0.0)), "y": (T, np.sin(T) + rng.normal(0, 0.05, len(T)))}
    b = {**_base(), "mode": (T, np.where(T >= 12.37, 1.0, 0.0)), "y": (T, np.sin(T) + rng.normal(0, 0.05, len(T)))}
    r = _parted(a, b)
    st, x = _kinds(r, "state")[0], next(x for x in r["ranked"] if x["name"] == "mode")
    assert st["t"] == pytest.approx(10.0) and x["t"] == st["t"] and x["tUncertainty"] == 0 == st["tUncertainty"]



def test_a_jump_is_told_with_another_only_at_the_same_sample():
    """N-M6: x jumps at 22 s, y 1 s later - two lines, never "y with it"; at one sample they are one line."""
    a = {**_base(), "x": (T, np.sin(T / 7)), "y": (T, 5 * np.sin(T))}
    for tx, lines in ((22.0, 2), (23.0, 1)):
        b = {**_base(), "x": (T, np.sin(T / 7) + 0.5 * (T >= tx)), "y": (T, 5 * np.sin(T) * np.where(T >= 23.0, 1.2, 1.0))}
        jumps = _kinds(_parted(a, b), "jump")
        assert len(jumps) == lines and set(jumps[0]["signals"]) == ({"x"} if lines == 2 else {"x", "y"})


def test_values_of_1e300_tell_their_story_without_a_numeric_warning():
    """U5: the random-walk test squared the difference's increments (overflow at 1e300): it reads d / its size."""
    import warnings
    for sc in (1e300, 1e-300):
        a = (np.sin(T) + np.random.default_rng(0).normal(0, 0.01, len(T))) * sc
        b = (np.sin(T) + np.random.default_rng(1).normal(0, 0.01, len(T)) + 0.5 * (T >= 20)) * sc
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            r = _parted({"x": (T, a)}, {"x": (T, b)})
        assert r["ranked"] and r["story"]
    assert ds._walk((T, np.cumsum(np.random.default_rng(2).normal(0, 1, len(T))) * 1e300),
                    (T, np.cumsum(np.random.default_rng(3).normal(0, 1, len(T))) * 1e300), 0, 40) is not None


def _copies(n):
    """n signals the two runs carried as copies until 40 s (a duplicated log), then each with its own noise."""
    t = np.round(np.arange(0, 120, 0.01), 9)
    rng = np.random.default_rng(100)
    A, B = {}, {}
    for k in range(n):
        base_ = np.sin(t / (9 + k)) + 0.3 * np.sin(t / 1.7)
        a = base_ + rng.normal(0, 0.01, len(t))
        b = a.copy()
        b[t > 40] = base_[t > 40] + rng.normal(0, 0.01, int((t > 40).sum()))
        A["s%d" % k], B["s%d" % k] = (t, a), (t, b)
    return A, B


@pytest.mark.parametrize("n", [1, 4])
def test_copies_until_a_moment_are_said_as_that(n):
    """The core's `copy`: copies of each other until t, then each its own values - one line (with the count), a fair
    first parting ("one recording until 40 s"), never a level change or another event of theirs."""
    from app.reportparts_investigate import answer_sentence, story_sentence
    r = _parted(*_copies(n))
    assert [x.get("copy") for x in r["ranked"]] == [True] * n
    lines = [e for e in r["story"] if e["brief"]]
    assert [e["kind"] for e in lines] == ["copy"] and lines[0]["first"] and len(lines[0]["signals"]) == n
    assert lines[0]["t"] == pytest.approx(40.0, abs=0.02) and r["lookFirst"]["parted"]["kind"] == "copy"
    said = story_sentence(lines[0], "A")
    assert "A and B are copies of each other until here - from here each has its own values" in said
    assert ("%d signals (" % n in said) == (n > 1)
    assert answer_sentence(r).startswith("The runs are copies of each other until s0")
    assert "העתקים זו של זו" in story_sentence(lines[0], "A", "he")


def test_single_sample_differences_are_noted_not_parted():
    """The core's `short`: beyond the threshold for one sample - a quiet note in the CLI / report, no parting."""
    from app.reportparts_base import S
    from app.reportparts_investigate import short_said
    t = np.round(np.arange(0, 60, 0.01), 9)
    b = np.sin(t) + np.where((t > 20.0) & (t < 20.015), 0.5, 0.0)
    r = _parted({"z": (t, np.sin(t)), "c": (t, np.cos(t))}, {"z": (t, b), "c": (t, np.cos(t))})
    assert not r["ranked"]
    assert short_said(r, S["en"]) == "Differs for single samples - too short to count as a parting: z (once, at 20.01 s)."
    assert "קצר מכדי להיחשב התפצלות" in short_said(r, S["he"])
    from app.reportparts_investigate import short_head
    assert short_head(r, S["en"]) == "1 signal differs for single samples - see below."
    assert short_head(r, S["he"]) == "סיגנל אחד שונה בדגימות בודדות - ראו למטה."
    from signalviewer.investigation import parted_lines
    text = parted_lines({**r, "a": {"name": "a", "file": "a"}, "b": {"name": "b", "file": "b"}})
    i = next(k for k, x in enumerate(text) if x.startswith("Nothing parted"))
    assert text[i + 1] == "1 signal differs for single samples - see below."
