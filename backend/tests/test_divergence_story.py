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
    nd = _kinds(r, "nodata")
    assert nd and nd[0]["run"] == "B" and nd[0]["cause"] == "nan" and nd[0]["t"] == pytest.approx(15.0, abs=0.02)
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
    assert cas[0]["of"] == 11                                    # not parted before it: s1..s9 and the two calm ones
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


@pytest.mark.xfail(strict=True, reason="IV5 (svcore/divergence.py, not the story): a quaternion's w of a noisy attitude "
                   "parts falsely in coloured noise - its noise scales with the angle (sin of half the pitch), and the "
                   "noise read where it is smallest makes the threshold too small elsewhere")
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
    assert [e["signals"][0].split(" [")[0] for e in _kinds(r, "parted")] == ["shaft.speed", "pump.flow", "line.pressure"]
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
    first = at(lambda e: e["kind"] == "parted")
    assert first == 0 and story[0]["first"] and "nav.q [deg/s]" in story[0]["signals"] and story[0]["t"] == pytest.approx(8.0, abs=0.1)
    pitch_out = at(lambda e: e["kind"] == "outside" and "true.pitch [deg]" in e["signals"])
    status = at(lambda e: e["kind"] == "state" and e["signals"] == ["nav.status"])
    # the second error the first one caused: the gain scheduled on the (wrong) estimated speed switches 2.5 s early
    gain = at(lambda e: e["kind"] == "state" and e["signals"] == ["ctrl.kq"])
    kq = story[gain]
    assert kq["run"] == "B" and (kq["a"], kq["b"]) == (6.0, 4.5) and kq["otherSwitch"] == pytest.approx(21.72, abs=0.05)
    assert first < gain and kq["lag"] > 2
    assert not any(e["kind"] == "parted" and "ctrl.kq" in e["signals"] for e in story)       # said once
    singular = at(lambda e: e["kind"] == "singular")
    artefact = at(lambda e: e["kind"] == "parted" and "true.roll [deg]" in e.get("artefact", []))
    limit = at(lambda e: e["kind"] == "limit" and e["signals"] == ["ctrl.elevator [deg]"])
    runaway = at(lambda e: e["kind"] == "runaway")
    cascade = at(lambda e: e["kind"] == "cascade")
    ends = at(lambda e: e["kind"] == "ends")
    assert first < pitch_out < status < singular < artefact < limit < runaway < cascade < ends
    assert gain < limit and _kinds(r, "state")[-1]["signals"] == ["ctrl.limited"]
    assert story[status]["textB"] == "DEGRADED" and story[status]["textA"] == "OK"
    assert story[singular]["value"] == pytest.approx(87, abs=1.5) and story[singular]["run"] == "B"
    assert story[limit]["value"] == pytest.approx(-25.0) and story[ends]["run"] == "B"
    assert story[ends]["by"] == pytest.approx(2.94, abs=0.1)
    by = {x["name"]: x for x in r["ranked"]}
    assert by["true.roll [deg]"]["artefact"] == "singular" and by["true.yaw [deg]"]["artefact"] == "singular"
    assert by[ds.QUAT_NAME.format("true")]["pseudo"] == "attitudeAngle"
    assert by["imu.ax [m/s/s]"].get("afterCascade") and not by["nav.q [deg/s]"].get("afterCascade")
    assert [e["t"] for e in story] == sorted(e["t"] for e in story)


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
    head = out.index("What happened, in order (A is the reference; an order of events, never a cause):")
    assert head < next(i for i, ln in enumerate(out) if ln.startswith("Parted, earliest first"))
    lines = out[head + 1:]
    assert "parted first" in lines[0] and "nav.q" in lines[0]
    assert any("ctrl.kq is 4.5 in B from here, where A has 6 (A switches to it at 21.72 s" in ln for ln in lines)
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
    assert "B is the reference" in said and "air.speed left everything B did" in said     # A flew faster than B ever did
    assert "the angles are singular here" in said and "pitch left everything" not in said  # said whoever is the reference
