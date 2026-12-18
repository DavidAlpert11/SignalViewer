"""Where two runs parted, attacked by invariants (metamorphic tests): no expected answer is written anywhere here, only
that two answers to the same question asked two ways agree - the times moved by an offset, a unit scaled, A and B
swapped, the signals reordered or joined by bystanders, the runs cropped or taken at every second sample, the question
asked again, a signal copied, the sign flipped, the command line against the route against the report part.

The pairs: the examples (param_change, nav_fault, homework) and a seeded generator of small systems (chained lags, a
mode, noise or none, a changed gain / a step / a ramp / a delay at a random time). By default a few seeds;
SV_INVARIANTS_ALL=1 runs all of them (about four times longer).

A failing invariant that is a finding is a strict xfail with its smallest reproduction: it turns red the moment the
cause is fixed, and is then unmarked."""
import contextlib
import functools
import json
import os
import re
import sys

import numpy as np
import pytest
from scipy.signal import lfilter

from svcore.example_data import make_nav_fault as nf
from svcore.example_data import make_param_change as mp
from svcore.investigate import Source
from svcore.investigate_runs import PartedRequest, where_parted

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXAMPLES = os.path.join(ROOT, "examples")
ALL = bool(os.environ.get("SV_INVARIANTS_ALL"))
SEEDS = list(range(24)) if ALL else [0, 1, 2, 3, 5, 9, 14, 23]


# ------------------------------------------------------------------ asking without files
def source(A, B, labels=None, versions=False) -> Source:
    """Two runs held in memory, as the store's Source gives them (run ids "A" and "B")."""
    runs = {"A": A, "B": B}
    labels = labels or {}

    def signal(sid):
        rid, name = sid.split("/", 1)
        t, y = runs[rid][name]
        return np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)

    def signals(rid):
        return {n: labels.get(n) for n in runs[rid]} if rid in runs else None

    def span(rid):
        ts = [np.asarray(t, dtype=np.float64) for t, _ in runs[rid].values() if len(t)]
        return (min(float(t[0]) for t in ts), max(float(t[-1]) for t in ts)) if ts else None

    def version(sid):
        rid, name = sid.split("/", 1)
        return ("v", sid, id(runs[rid][name])) if versions else None
    return Source(signal=signal, signals=signals, span=span, version=version, runs=["A", "B"])


def ask(A, B, labels=None, versions=False, **kw) -> dict:
    return where_parted(source(A, B, labels, versions), PartedRequest(runsA=["A"], runsB=["B"], **kw))


def summary(res: dict) -> dict:
    """What must not change: the ranking (name, time, its uncertainty), already / same, the brief account's kinds."""
    return {"ranked": [(x["name"], float(x["t"]), float(x.get("tUncertainty") or 0.0)) for x in res["ranked"]],
            "already": sorted(x["name"] for x in res["already"]),
            "same": sorted(x["name"] for x in res["same"]),
            "kinds": [e["kind"] for e in (res.get("story") or []) if e.get("brief")]}


def problems(s0: dict, s1: dict, *, dt: float = 0.0, scale: float = 1.0, tol: float = 0.0, kinds: bool = True,
             order: bool = True) -> list:
    """How s1 differs from s0 beyond what the transform allows (times: t x scale + dt, within the larger stated
    uncertainty or `tol`). Empty: the invariant holds."""
    bad = []
    n0, n1 = [x[0] for x in s0["ranked"]], [x[0] for x in s1["ranked"]]
    if sorted(n0) != sorted(n1):
        bad.append(f"parted {n0} -> {n1}")
    if s0["already"] != s1["already"]:
        bad.append(f"already {s0['already']} -> {s1['already']}")
    by1 = {x[0]: x for x in s1["ranked"]}
    for name, t, u in s0["ranked"]:
        if name not in by1:
            continue
        _, t1, u1 = by1[name]
        want = t * scale + dt
        allow = max(u * scale, u1, tol) + 1e-12 * max(1.0, abs(want)) + 1e-9
        if abs(t1 - want) > allow:
            bad.append(f"{name}: {t:.9g} +- {u:.3g} -> {t1:.9g} +- {u1:.3g} (want {want:.9g})")
    if order and not bad:
        # the order may change only among times that cannot be told apart
        for i in range(len(n1) - 1):
            a, b = by1[n1[i]], by1[n1[i + 1]]
            if n0.index(a[0]) > n0.index(b[0]) and b[1] - a[1] > a[2] + b[2] + tol + 1e-9:
                bad.append(f"order {a[0]} / {b[0]}")
    if kinds and s0["kinds"] != s1["kinds"]:
        bad.append(f"kinds {s0['kinds']} -> {s1['kinds']}")
    return bad


# ------------------------------------------------------------------ the pairs
def _lag(x, tau, dt):
    a = dt / tau
    return lfilter([a], [1.0, -(1.0 - a)], x)


def system(seed: int):
    """A small random system: an input of three steps, 2 - 4 chained lags (a gain each), a mode switched by the last
    one's level; B = A with one change at a random time: a gain, a step, a ramp, or the whole of it 0.4 s late.
    Noise (independent in A and B) or none; values written with 4, 6 or 12 decimals. Returns (A, B, info)."""
    rng = np.random.default_rng(seed)
    dt = float(rng.choice([0.01, 0.02, 0.05]))
    t = np.round(np.arange(0, 40.0, dt), 9)
    n = len(t)
    u = np.zeros(n)
    for _ in range(3):
        u += rng.uniform(-1, 1) * (t >= rng.uniform(1, 30))
    nst = int(rng.integers(2, 5))
    taus, gains = rng.uniform(0.2, 2.0, nst), rng.uniform(0.5, 3.0, nst)
    kind = ("gain", "step", "ramp", "delay")[seed % 4]
    tc, stage = float(rng.uniform(8, 25)), int(rng.integers(0, nst))
    noise = float(rng.choice([0.0, 0.0, 0.01, 0.05]))
    decimals = int(rng.choice([4, 6, 12]))

    def run(changed, rn):
        sig = {"in.u": u.copy()}
        x = u.copy()
        for k in range(nst):
            g = gains[k] * (np.where(t >= tc, 1.15, 1.0) if changed and kind == "gain" and k == stage else 1.0)
            if changed and kind == "step" and k == stage:
                x = x + 0.3 * (t >= tc)
            if changed and kind == "ramp" and k == stage:
                x = x + 0.05 * np.clip(t - tc, 0, None)
            x = _lag(g * x, taus[k], dt)
            sig[f"s{k}.y"] = x
        sig["mode"] = np.digitize(sig[f"s{nst - 1}.y"], [-0.5, 0.5]).astype(float)
        out = {}
        for name, y in sig.items():
            if changed and kind == "delay":
                y = np.interp(t - 0.4, t, y)
            if name != "mode":
                y = np.round(y + (rn.normal(0, noise, n) if noise else 0.0), decimals)
            out[name] = (t, y)
        return out
    return (run(False, np.random.default_rng(seed + 1000)), run(True, np.random.default_rng(seed + 2000)),
            {"dt": dt, "noise": noise, "decimals": decimals, "kind": kind})


def _columns(cols: dict) -> dict:
    t = np.asarray(cols["time"], dtype=np.float64)
    return {n: (t, np.asarray(v, dtype=np.float64)) for n, v in cols.items()
            if n != "time" and np.asarray(v).dtype.kind in "fi"}


def _homework():
    """The homework pair as the app reads it: a .mat simulation against a measured .csv on another time grid."""
    from signalviewer.investigation import open_files
    with contextlib.redirect_stderr(open(os.devnull, "w")):
        st, (ra, rb) = open_files([os.path.join(EXAMPLES, "homework", "step_sim.mat"),
                                   os.path.join(EXAMPLES, "homework", "step_measured.csv")])
    src = st._source()
    got = []
    for r in (ra, rb):
        names = src.signals(r._id) or {}
        got.append({n: src.signal(f"{r._id}/{n}") for n in names if not names[n]})
    return got[0], got[1], {"dt": 0.01}


@functools.lru_cache(maxsize=None)
def pair(key: str):
    if key == "param_change":
        return _columns(mp.run(0.050, 1)), _columns(mp.run(0.055, 2)), {"dt": 0.02}
    if key == "nav_fault":
        return _columns(nf.run(False, 7)), _columns(nf.run(True, 7)), {"dt": 0.02}
    if key == "homework":
        return _homework()
    return system(int(key[4:]))


PAIRS = ["param_change", "nav_fault", "homework"] + [f"seed{s}" for s in SEEDS]


@functools.lru_cache(maxsize=None)
def base(key: str) -> dict:
    A, B, _ = pair(key)
    return summary(ask(A, B))


def tmap(R, f):
    return {n: (f(np.asarray(t, dtype=np.float64)), y) for n, (t, y) in R.items()}


def _kept_as_is(name: str) -> bool:
    """Not a quantity a unit change applies to: a mode's levels (scaled, another state), an angle (x 1000 it is no
    longer one that wraps or nears +-90), a quaternion's component (scaled, not a rotation)."""
    return name == "mode" or bool(re.search(r"\[(deg|rad)\]", name)) or bool(re.match(r"true\.q[wxyz]$", name))


def vmap(R, f):
    return {n: (t, y if _kept_as_is(n) else f(np.asarray(y, dtype=np.float64))) for n, (t, y) in R.items()}


def _fine(key: str) -> bool:
    """A pair whose values carry more digits than a large offset leaves them (12 decimals, noise free)."""
    info = pair(key)[2]
    return info.get("decimals") == 12 and not info.get("noise")


# ------------------------------------------------------------------ the invariants that hold
@pytest.mark.parametrize("key", PAIRS)
@pytest.mark.parametrize("dt", [1000.0, 1.7e9, -50.0])
def test_moving_both_runs_in_time_moves_every_time_by_exactly_that(key, dt):
    A, B, _ = pair(key)
    got = summary(ask(tmap(A, lambda t: t + dt), tmap(B, lambda t: t + dt)))
    assert not problems(base(key), got, dt=dt)


@pytest.mark.parametrize("key", PAIRS)
def test_time_in_milliseconds_gives_the_same_answer_with_times_x1000(key):
    A, B, _ = pair(key)
    got = summary(ask(tmap(A, lambda t: t * 1000), tmap(B, lambda t: t * 1000)))
    assert not problems(base(key), got, scale=1000.0)


@pytest.mark.parametrize("key", PAIRS)
@pytest.mark.parametrize("how", ["x1000", "x1e-6", "+1e6", "negated"])
def test_a_unit_of_the_values_changes_sizes_only(key, how):
    if how == "+1e6" and _fine(key):
        pytest.skip("12 decimals at 1e6 are below float64's precision: the data itself changed")
    if how == "+1e6" and key == "param_change":
        pytest.skip("the float32 reading of a few-level signal: test_a_few_level_signal_far_from_zero_keeps_its_step")
    f = {"x1000": lambda y: y * 1000, "x1e-6": lambda y: y * 1e-6, "+1e6": lambda y: y + 1e6, "negated": lambda y: -y}[how]
    A, B, _ = pair(key)
    res = ask(vmap(A, f), vmap(B, f))
    assert not problems(base(key), summary(res))
    if how == "x1000":
        r0 = {x["name"]: x for x in ask(A, B)["ranked"]}
        for x in res["ranked"]:
            # a noise-free threshold at the float's own precision is not a size (eps x the magnitude, rounded)
            if not _kept_as_is(x["name"]) and x["name"] in r0 and not x.get("pseudo") and x.get("regime") == "measured":
                assert x["threshold"] == pytest.approx(1000 * r0[x["name"]]["threshold"], rel=1e-6), x["name"]


@pytest.mark.parametrize("key", PAIRS)
def test_swapping_a_and_b_with_the_reference_tells_the_same_events(key):
    """(nav_fault found that a common input's move was read in B's series only: the cascade's start depended on which
    run is A - it is read in both now.)"""
    A, B, _ = pair(key)
    s0, s1 = base(key), summary(ask(B, A, reference="B"))
    assert not problems(s0, s1, kinds=False)
    assert sorted(s0["kinds"]) == sorted(s1["kinds"])


@pytest.mark.parametrize("key", PAIRS)
def test_the_order_of_the_signals_does_not_matter(key):
    A, B, _ = pair(key)
    got = summary(ask(dict(reversed(list(A.items()))), dict(reversed(list(B.items())))))
    assert not problems(base(key), got)


def _bystanders(R, noisy_seed=77):
    t = next(iter(R.values()))[0]
    out = dict(R)
    out["zz.const"] = (t, np.full(len(t), 3.5))
    out["zz.noisy"] = (t, np.sin(t / 5) + np.random.default_rng(noisy_seed).normal(0, 0.1, len(t)))
    return out


@pytest.mark.parametrize("key", PAIRS)
def test_bystanders_the_same_in_both_runs_change_nothing(key):
    """A constant and an identical noisy signal (the same samples in both runs) - never parted, nothing else moves.
    (An identical signal that MOVES changes the shift's verdict: test_an_identical_bystander_...)."""
    A, B, _ = pair(key)
    res = ask(_bystanders(A), _bystanders(B))
    assert not [x["name"] for x in res["ranked"] + res["already"] if x["name"].startswith("zz.")]
    got = summary(res)
    got["ranked"] = [x for x in got["ranked"] if not x[0].startswith("zz.")]
    assert not problems(base(key), got)


@pytest.mark.parametrize("key", PAIRS)
def test_cropping_both_runs_around_the_partings_keeps_their_times(key):
    """The times may not change; the account may (M7): the reference cropped as a file is all the reference there is -
    "left everything A did" is read on it (a window ASKED FOR keeps it: test_a_window_asked_for_...)."""
    A, B, _ = pair(key)
    s0 = base(key)
    if not s0["ranked"]:
        pytest.skip("nothing parted")
    ts = [x[1] for x in s0["ranked"]]
    t = next(iter(A.values()))[0]
    lo, hi = max(float(t[0]), min(ts) - 8), min(float(t[-1]), max(ts) + 5)

    def crop(R):
        return {n: (tt[(tt >= lo) & (tt <= hi)], np.asarray(y)[(tt >= lo) & (tt <= hi)]) for n, (tt, y) in R.items()}
    assert not problems(s0, summary(ask(crop(A), crop(B))), kinds=False)


@pytest.mark.parametrize("key", PAIRS)
def test_a_window_asked_for_keeps_what_the_reference_ever_did(key):
    """M7: "left everything A did" is read on the reference's whole run whatever window is asked for - a span around
    the partings tells no `outside` the whole range does not, each with the same reference range. (A crop of the FILES,
    above, cannot keep it: a file cropped before it is opened is all the reference there is.)"""
    A, B, _ = pair(key)
    whole = ask(A, B)
    if not whole["ranked"]:
        pytest.skip("nothing parted")
    ts = [x["t"] for x in whole["ranked"]]
    got = ask(A, B, range="span", t0=max(whole["range"]["t0"], min(ts) - 8), t1=min(whole["range"]["t1"], max(ts) + 5))
    ref = {tuple(e["signals"]): e["refRange"] for e in whole["story"] if e["kind"] in ("outside", "relation")}
    for e in got["story"]:
        if e["kind"] in ("outside", "relation"):
            assert tuple(e["signals"]) in ref and e["refRange"] == pytest.approx(ref[tuple(e["signals"])])


@pytest.mark.parametrize("key", PAIRS)
def test_every_second_sample_parts_nothing_new_and_within_a_coarse_sample(key):
    """A parting held for fewer than `persist` coarse samples may be lost (persist counts samples, not seconds)."""
    A, B, info = pair(key)
    s0 = base(key)
    got = summary(ask({n: (t[::2], y[::2]) for n, (t, y) in A.items()}, {n: (t[::2], y[::2]) for n, (t, y) in B.items()}))
    assert set(x[0] for x in got["ranked"]) <= set(x[0] for x in s0["ranked"])
    s0 = {**s0, "ranked": [x for x in s0["ranked"] if x[0] in {y[0] for y in got["ranked"]}]}
    assert not problems(s0, got, tol=2.01 * info["dt"], kinds=False)


@pytest.mark.parametrize("key", PAIRS)
def test_asked_again_and_after_other_questions_the_answer_is_the_same(key):
    A, B, _ = pair(key)
    first = json.dumps(ask(A, B, versions=True), sort_keys=True, default=str)
    ask(A, B, versions=True, reference="B")
    ask(A, B, versions=True, k=6.0)
    ask(A, B, versions=True, cols=120)
    again = json.dumps(ask(A, B, versions=True), sort_keys=True, default=str)
    uncached = json.dumps(ask(A, B), sort_keys=True, default=str)
    assert first == again == uncached


@pytest.mark.parametrize("key", PAIRS)
def test_a_signal_copied_under_another_name_gets_the_same_verdict(key):
    A, B, _ = pair(key)
    s0 = base(key)
    name = (s0["ranked"] or [(s0["same"][0],)])[0][0]
    res = ask({**A, "zz.copy": A[name]}, {**B, "zz.copy": B[name]})
    by = {x["name"]: x for x in res["ranked"] + res["already"] + res["same"]}
    assert by["zz.copy"]["status"] == by[name]["status"] and by["zz.copy"].get("t") == by[name].get("t")


# ------------------------------------------------------------------ the command line, the route and the report part
FILE_PAIRS = [("param_change/pump_kt050.csv", "param_change/pump_kt055.csv"),
              ("run_012.csv", "run_013.csv"), ("run_012.csv", "run_014.csv"),
              ("nav_fault/ref.csv", "nav_fault/fault.csv"),
              ("homework/step_sim.mat", "homework/step_measured.csv"),
              ("investigate/light_payload.csv", "investigate/heavy_payload.csv")]


@pytest.mark.parametrize("fa, fb", FILE_PAIRS)
def test_the_command_line_the_route_and_the_report_part_say_the_same(capsys, fa, fb):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.reportparts import expand_all
    from app.store import store
    from signalviewer.cli import main
    a, b = os.path.join(EXAMPLES, fa), os.path.join(EXAMPLES, fb)
    with contextlib.redirect_stdout(sys.stderr):
        ra, rb = store.open_file(a, {}).id, store.open_file(b, {}).id
    try:
        r = TestClient(app).post("/api/divergence", json={"runsA": [ra], "runsB": [rb]}).json()
        md, _ = expand_all(store, "⟦0⟧", [{"kind": "part", "part": "parted", "arg": "", "opts": ["top 100"],
                                           "runs": [ra, rb]}], "en")
    finally:
        store.remove(ra)
        store.remove(rb)
    capsys.readouterr()
    main(["parted", a, b, "--json"])
    cli = json.loads(capsys.readouterr().out)["investigation"]
    for key in ("ranked", "already", "same"):
        assert [x["name"] for x in cli[key]] == [x["name"] for x in r[key]], key
        assert [x.get("t") for x in cli[key]] == pytest.approx([x.get("t") for x in r[key]], abs=1e-9)
        assert [x.get("tUncertainty") for x in cli[key]] == pytest.approx([x.get("tUncertainty") for x in r[key]], abs=1e-9)
    assert [e["kind"] for e in cli["story"]] == [e["kind"] for e in r["story"]]
    md = md.split("Parted, earliest first")[-1]
    rows = [(m.group(1).strip(), m.group(2)) for m in re.finditer(r"^\| \d+(?: \(\w\))? \| ([^|]+) \| ([^|]+) \|", md, re.M)]
    assert [n for n, _ in rows] == [x["name"] for x in r["ranked"]]
    lo, hi = r["range"]["t0"], r["range"]["t1"]
    for (_, when), x in zip(rows, r["ranked"]):
        got = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?", when)]
        u = x["tUncertainty"]
        want = [max(lo, x["t"] - u), min(hi, x["t"] + u)] if u > 0 else [x["t"]]
        assert got == pytest.approx(want, rel=1e-3, abs=0.011), (x["name"], when)


# ------------------------------------------------------------------ findings: strict xfails with their reproduction
T = np.round(np.arange(0, 60, 0.01), 9)


def test_a_state_switch_is_told_the_same_at_epoch_times():
    """"Just before" a switch is the previous SAMPLE, never t minus a constant: t - 1e-9 is t itself at epoch seconds
    (1.7e9, float spacing 2.4e-7 s) - the run that switched was told wrong and the other run's switch lost. Also on a
    clock in seconds since boot counted far (1e7 s) and in microseconds (x 1e6, the same question in other units)."""
    def mode(t0):
        return np.where(T >= t0, 1.0, 0.0)
    lab = {"mode": {0: "IDLE", 1: "RUN"}}
    told = []
    for off in (0.0, 1.7e9, 1e7):
        e = next(e for e in ask({"mode": (T + off, mode(10.0))}, {"mode": (T + off, mode(10.5))}, labels=lab)["story"]
                 if e["kind"] == "state")
        told.append((e["run"], e["t"] - off, None if e["otherSwitch"] is None else e["otherSwitch"] - off))
    e = next(e for e in ask({"mode": (T * 1e6, mode(10.0))}, {"mode": (T * 1e6, mode(10.5))}, labels=lab)["story"]
             if e["kind"] == "state")
    told.append((e["run"], e["t"] / 1e6, None if e["otherSwitch"] is None else e["otherSwitch"] / 1e6))
    assert told[0][0] == "A" and told[0][2] == pytest.approx(10.5)
    for got in told[1:]:
        assert got[0] == told[0][0] and got[1:] == pytest.approx(told[0][1:], abs=1e-6)


def test_a_state_read_as_codes_in_one_run_is_not_a_parting():
    """W2: a state with texts in one file and only its codes in the other (a file and its own export) is the same."""
    y = np.where(T >= 10, 1.0, 0.0)
    res = where_parted(_one_sided_labels(y), PartedRequest(runsA=["A"], runsB=["B"]))
    assert not res["ranked"]


def _one_sided_labels(y):
    base_ = source({"mode": (T, y)}, {"mode": (T, y.copy())})

    def signals(rid):
        return {"mode": {0: "IDLE", 1: "RUN"} if rid == "A" else None}
    return Source(signal=base_.signal, signals=signals, span=base_.span, runs=["A", "B"])


def test_values_that_differ_completely_are_never_the_same():
    rng = np.random.default_rng(1)
    a = rng.integers(0, 256, len(T)).astype(float)
    b = a.copy()
    b[3000:] = rng.integers(0, 256, len(T) - 3000)
    res = ask({"byte": (T, a)}, {"byte": (T, b)})
    assert res["ranked"] or res["same"][0]["threshold"] < np.ptp(a)


def test_one_signal_recorded_at_two_rates_does_not_part():
    t5 = np.round(np.arange(0, 60, 0.2), 9)

    def f(t):
        return np.round(np.where(t < 20, 0.0, np.exp(-(t - 20) / 0.3)), 6)
    res = ask({"x": (T, f(T))}, {"x": (t5, f(t5))}, align="aligned")
    assert not res["ranked"]


def test_the_same_signal_sampled_at_other_moments_does_not_part_from_the_start():
    """W6: two recordings of one irregularly sampled signal whose first samples are 19 ms apart (within their sampling)
    start together - lined up 'from each one's start' moves neither."""
    rng = np.random.default_rng(1)
    rng.normal(0, 0.01, 6000)
    rng.normal(0, 0.001, 6000)
    ta, tb = np.sort(rng.uniform(0, 60, 6000)), np.sort(rng.uniform(0, 60, 6000))
    res = ask({"x": (ta, np.round(np.sin(ta / 3), 6))}, {"x": (tb, np.round(np.sin(tb / 3), 6))})
    assert not res["ranked"]


def test_a_copied_signal_does_not_make_a_cascade():
    """The cascade counts distinct facts: a signal recorded twice under two names (real logs: BAT.Volt / VoltR) is one."""
    A, B, _ = pair("param_change")
    got = summary(ask({**A, "zz.copy": A["tank.level [m]"]}, {**B, "zz.copy": B["tank.level [m]"]}))
    assert "cascade" not in got["kinds"]


def test_an_identical_bystander_does_not_weaken_a_shift_that_explains_everything():
    A, B, _ = pair("seed3")
    t = next(iter(A.values()))[0]
    same = (t, np.sin(t / 3))
    r0, r1 = ask(A, B), ask({**A, "zz.same": same}, {**B, "zz.same": same})
    assert r0["timeShift"]["explains"] == "all"
    assert r1["timeShift"]["explains"] == "all"


def test_no_data_is_told_only_while_the_other_run_has_data():
    """"Not a number in B, while A has them" only where A has numbers: A's samples end at 10.0 s and B carries NaN
    after it (an export on a common time base pads a slow signal) - nothing is one run's there."""
    ta, tb = np.round(np.arange(0, 10.001, 0.4), 9), np.round(np.arange(0, 10.5, 0.04), 9)
    xa, xb = np.round(np.sin(ta), 4), np.round(np.sin(tb), 4)
    xb[tb > 10.0] = np.nan
    res = ask({"x": (ta, xa), "y": (tb, np.cos(tb))}, {"x": (tb, xb), "y": (tb, np.cos(tb))}, align="aligned")
    assert not [e for e in res["story"] if e["kind"] == "nodata" and e["t"] > 10.0]


def test_a_few_level_signal_far_from_zero_keeps_its_step():
    a = np.where(T >= 3, 1.0, 0.0) + 1e6
    b = np.where(T >= 3, 1.1, 0.0) + 1e6
    assert ask({"x": (T, a)}, {"x": (T, b)})["ranked"]


def test_a_vector_line_names_only_the_components_that_parted():
    from signalviewer.investigation import story_lines
    t = np.round(np.arange(0, 20, 0.02), 9)
    A = {f"vel.{c}": (t, np.round(np.sin(t + i), 6)) for i, c in enumerate("ned")}
    B = dict(A)
    B["vel.n"] = (t, np.round(np.sin(t) + 0.5 * (t >= 10), 6))
    res = ask(A, B)
    assert [x["name"] for x in res["ranked"]] == ["vel.n"]
    text = "\n".join(story_lines({**res, "a": {"name": "a"}, "b": {"name": "b"}}, True))
    assert "(n, e, d)" not in text and "vel.n parted first" in text


def test_times_on_an_epoch_clock_are_told_to_the_second():
    """U1: a moment keeps its hundredths at any magnitude ("1.7e+09" was every time on an epoch clock)."""
    from signalviewer.investigation import parted_lines
    off = 1.7e9
    A = {"x": (T + off, np.round(np.sin(T), 6))}
    B = {"x": (T + off, np.round(np.sin(T) + 0.5 * (T >= 12.34), 6))}
    res = ask(A, B)
    text = "\n".join(parted_lines({**res, "a": {"name": "a", "file": "a"}, "b": {"name": "b", "file": "b"}}))
    assert "1.7e+09" not in text and "12.34" in text


def test_a_joined_recording_is_compared_in_all_its_files():
    """W1: a recording in two files one after another in time (the same names continue) is compared whole."""
    t = np.round(np.arange(0, 60, 0.01), 9)
    files = {"a1": {"x": (t, np.sin(t))}, "a2": {"x": (t + 60, np.sin(t + 60))},
             "b1": {"x": (t, np.sin(t))}, "b2": {"x": (t + 60, np.sin(t + 60) + 0.5 * (t > 10))}}

    def signal(sid):
        rid, name = sid.split("/", 1)
        return files[rid][name]
    src = Source(signal=signal, signals=lambda rid: {n: None for n in files[rid]} if rid in files else None,
                 span=lambda rid: (float(files[rid]["x"][0][0]), float(files[rid]["x"][0][-1])), runs=list(files))
    res = where_parted(src, PartedRequest(runsA=["a1", "a2"], runsB=["b1", "b2"]))
    assert res["range"]["t1"] > 110 and res["ranked"]


def test_a_gap_in_one_run_is_not_a_parting():
    rng = np.random.default_rng(4)
    y = np.cumsum(rng.normal(0, 1, len(T)))                    # a wandering signal, noise-free as written
    keep = (T < 30) | (T > 35)
    res = ask({"x": (T, y)}, {"x": (T[keep], y[keep])})
    assert not res["ranked"]


@pytest.mark.parametrize("key", PAIRS)
def test_every_parting_is_a_difference_beyond_its_threshold(key):
    """A ranked item whose largest difference is 0 (or under its own threshold) cannot be a parting - found on
    copter_flight.bin against its export (several samples at one time stamp)."""
    A, B, _ = pair(key)

    def regrid(R):                                       # B resampled by straight lines onto a grid 1.37 x as fine
        out = {}
        for n, (t, y) in R.items():
            t, y = np.asarray(t, float), np.asarray(y, float)
            g = np.linspace(t[0], t[-1], int(len(t) * 1.37))
            out[n] = (g, np.interp(g, t, y))
        return out
    for res in (ask(A, B), ask(A, regrid(B))):           # also two grids (the second tester pass: CAN, servo_step.mat)
        for x in res["ranked"]:
            if x.get("pseudo"):
                continue
            assert x["peak"]["d"] != 0 and max(v for v in x["heat"] if v is not None) >= 1.0, (x["name"], x["peak"])



# ------------------------------------------------------------------ second tester pass (iv-test2): strict xfails
def _example_signal(rel: str, name: str):
    """One signal of an example file as the app reads it."""
    from signalviewer.investigation import open_files
    with contextlib.redirect_stderr(open(os.devnull, "w")):
        st, (r,) = open_files([os.path.join(EXAMPLES, rel)])
    src = st._source()
    return src.signal(f"{r._id}/{name}"), (lambda n: src.signal(f"{r._id}/{n}"))


def test_an_oscillation_that_lasts_most_of_the_run_is_found():
    rng = np.random.default_rng(0)
    f = np.sin(T / 3) + 0.3 * np.sin(2.1 * T)
    a = np.round(f + rng.normal(0, 0.01, len(T)), 6)
    b = np.round(f + rng.normal(0, 0.01, len(T)) + 0.5 * np.sin(2 * np.pi * 3 * T) * (T >= 5), 6)
    assert ask({"x": (T, a)}, {"x": (T, b)})["ranked"]


def test_a_signal_written_with_ten_significant_digits_is_the_same_as_in_full():
    t = np.round(np.arange(0, 90, 0.01), 9)
    y = 20 * np.exp(-np.clip(t - 10, 0, None)) * (t >= 10)
    b = np.array([float("%.10g" % v) for v in y])
    assert not ask({"x": (t, y)}, {"x": (t, b)})["ranked"]


@pytest.mark.parametrize("rel, name, grid", [("simulation/servo_step.mat", "drive.current", 300.0),
                                             ("can_bus/vehicle_start.blf", "Drive.accel_pedal [%]", "WheelSpeeds.fl [km/h]")])
def test_a_signal_against_its_own_resampling_does_not_part(rel, name, grid):
    (ta, ya), other = _example_signal(rel, name)
    tb = np.round(np.arange(ta[0], ta[-1], 1.0 / grid), 9) if isinstance(grid, float) else other(grid)[0]
    res = ask({name: (ta, ya)}, {name: (tb, np.interp(tb, ta, ya))})
    assert not [(x["t"], x["peak"]) for x in res["ranked"]]


def test_bursts_of_samples_against_a_regular_grid_do_not_part():
    f = np.sin(T / 3) + 0.3 * np.sin(2.1 * T)
    tb = np.sort((np.arange(600)[:, None] * 0.1 + np.arange(10)[None, :] * 0.001).ravel())
    fb = np.sin(tb / 3) + 0.3 * np.sin(2.1 * tb)
    assert not ask({"x": (T, np.round(f, 6))}, {"x": (tb, np.round(fb, 6))})["ranked"]


def test_interleaved_rows_are_not_told_as_no_data():
    """N-W4: a signal's rows with another signal's rows between (NaN there) is no hole - B has numbers to its end."""
    t = np.round(np.arange(0, 20, 0.001), 9)
    k = np.arange(len(t))
    y = np.round(np.sin(t), 6)
    res = ask({"x": (t, np.where((k // 5) % 2 == 0, y, np.nan))}, {"x": (t, np.where((k // 5) % 2 == 1, y, np.nan))})
    assert not [e for e in res["story"] if e["kind"] == "nodata"]


def test_a_hole_both_runs_have_is_not_told_as_one_runs():
    """N-W5: a hole both runs have at the same moment is nobody's; one run's hole is told, never as where to look."""
    keep = (T < 30) | (T > 35)
    y = np.round(np.sin(T / 3), 6)
    res = ask({"x": (T[keep], y[keep])}, {"x": (T[keep], y[keep])})
    assert not [e for e in res["story"] if e["kind"] == "nodata" and e.get("run") in ("A", "B")]
    res = ask({"x": (T, y), "z": (T, y + 0.5 * (T > 50))}, {"x": (T[keep], y[keep]), "z": (T, y)})
    hole = [e for e in res["story"] if e["kind"] == "nodata"]
    assert len(hole) == 1 and hole[0]["run"] == "B" and hole[0]["cause"] == "gap"
    assert not res["lookFirst"].get("event") or res["lookFirst"]["event"]["kind"] != "nodata"


def test_two_noisy_runs_that_were_copies_for_a_while_part_where_they_stop_being_copies():
    """T2-W6, decided (manager, as product manager): two noisy runs that carried the same samples for 40 s (a copied
    channel, a duplicated log) and then each its own noise DO part at 40 s - true and useful - but said as that: the
    item carries `copy` (judged as copies, they stop being copies here), not as a level change."""
    t = np.round(np.arange(0, 120, 0.01), 9)
    rng = np.random.default_rng(100)
    base_ = np.sin(t / 9) + 0.3 * np.sin(t / 1.7)
    a = base_ + rng.normal(0, 0.01, len(t))
    b = a.copy()
    b[t > 40] = base_[t > 40] + rng.normal(0, 0.01, int((t > 40).sum()))
    x = ask({"x": (t, a)}, {"x": (t, b)})["ranked"][0]
    assert x["t"] == pytest.approx(40.01, abs=0.02) and x["copy"] is True


# ------------------------------------------------------------------ third tester pass (iv-test2): strict xfails
@pytest.mark.xfail(strict=True, reason="T3-W1: a calibration bias present from the first sample (the commonest difference "
                   "between two sensors) is found only from about 3.5 x the noise of A - B: 2 x (0.028 on noise 0.01, "
                   "6000 samples - 160 standard errors) -> 'the same' in 5 of 5 seeds; the same offset appearing at 30 s "
                   "is found at 1 x. Real: run_012 vs run_013 EngineTemp, A 0.33 - 0.41 above B for the first 5 s "
                   "(se 0.01 - 0.02), now under 'The same' (the second pass found it 0.01 - 0.89 s). The mean rule "
                   "needs a change (beeb6c5).")
def test_a_bias_from_the_first_sample_is_found():
    rng = np.random.default_rng(0)
    f = np.sin(T / 3) + 0.3 * np.sin(2.1 * T)
    a = f + rng.normal(0, 0.01, len(T))
    b = f + rng.normal(0, 0.01, len(T)) + 2 * 0.01 * np.sqrt(2)
    assert ask({"x": (T, a)}, {"x": (T, b)})["ranked"]


@pytest.mark.xfail(strict=True, reason="T3-W2: a sensor that becomes 10 x noisier from 30 s (white noise 0.01 -> 0.1 in B "
                   "only) -> 'the same' in 5 of 5 seeds (x 3: also). docs/two-runs.md: a measured pair parts by 'its "
                   "scatter (one run starts shaking more)'. The noise of A - B is now bounded by what each run's own "
                   "scatter explains - B's own scatter explains it.")
def test_one_run_that_starts_shaking_more_parts():
    rng = np.random.default_rng(0)
    f = np.sin(T / 3) + 0.3 * np.sin(2.1 * T)
    a = f + rng.normal(0, 0.01, len(T))
    b = f + rng.normal(0, 0.01, len(T)) * np.where(T >= 30, 10.0, 1.0)
    assert ask({"x": (T, a)}, {"x": (T, b)})["ranked"]


@pytest.mark.xfail(strict=True, reason="T3-W3: noise that comes and goes alike in both runs (a motor on 10 s / off 10 s: "
                   "white 0.05 when on, 1e-4 when off, independent in A and B) parts where it stops: 'x parted first "
                   "(between 39.74 and 40.06 s)', measured, level, in 5 of 5 seeds (0.01 on / 1e-4 off: 5 of 5).")
def test_noise_that_comes_and_goes_alike_in_both_runs_does_not_part():
    rng = np.random.default_rng(300)
    f = np.sin(T / 3) + 0.3 * np.sin(2.1 * T)
    on = (T // 10) % 2 == 1
    a = f + rng.normal(0, 0.05, len(T)) * on + rng.normal(0, 1e-4, len(T))
    b = f + rng.normal(0, 0.05, len(T)) * on + rng.normal(0, 1e-4, len(T))
    assert not ask({"x": (T, a)}, {"x": (T, b)})["ranked"]


@pytest.mark.xfail(strict=True, reason="T3-W4: a signal that toggles at a steady period in either run is left out as a "
                   "'heartbeat' even when the runs differ: a relay toggling every 1 s in A that stops at 30 s in B, or "
                   "toggles at 0.55 Hz against 0.5 Hz, or between 0 and 2 against 0 and 1, or a command repeating 0 / 10 / "
                   "20 against 0 / 10 / 25 -> 'Nothing parted', 'Left out: relay (heartbeat)' (the first-pass code too).")
@pytest.mark.parametrize("how", ["stops", "period", "levels"])
def test_a_periodic_signal_that_differs_is_compared(how):
    def sq(f, amp=1.0):
        return amp * (np.sin(2 * np.pi * f * T) >= 0).astype(float)
    b = {"stops": np.where(T >= 30, 0.0, sq(0.5)), "period": sq(0.55), "levels": sq(0.5, 2.0)}[how]
    assert ask({"relay": (T, sq(0.5))}, {"relay": (T, b)})["ranked"]


@pytest.mark.xfail(strict=True, reason="T3-W5: two noise-free runs at 100 and 30 Hz, B + 1e-4 from 30 s (written with 6 "
                   "decimals; 100 written steps) -> 'the same', threshold 1.6e-6 (at 100 / 10 Hz too; 1e-3 is found). The "
                   "curvature allowance between the slow run's samples swallows a lasting offset, though at the slow "
                   "run's own samples the fast run is known to 1e-8.")
def test_a_lasting_offset_on_two_rates_is_not_swallowed_by_the_curvature_allowance():
    tb = np.round(np.arange(0, 60, 1 / 30), 9)

    def f(t):
        return np.sin(t / 3) + 0.3 * np.sin(2.1 * t)
    res = ask({"x": (T, np.round(f(T), 6))}, {"x": (tb, np.round(f(tb) + 1e-4 * (tb >= 30), 6))})
    assert res["ranked"]


@pytest.mark.xfail(strict=True, reason="T3-W6: a noisy signal against itself resampled by straight lines (what `export "
                   "--rate 18.5185 --no-antialias` writes): bench/pump_run_08.parquet Pressure against np.interp at "
                   "18.5185 Hz -> 'Pressure parted first (between 235.6 and 243.1 s)', measured, spread, largest A - B "
                   "0 at 0 s (at 15 Hz: 80.54 s). Also engine_dyno block.accel at 740.74 Hz (largest 0) and "
                   "process_plant.h5 plant/heater_kW at 0.3704 Hz (largest 5e-10) - all by the scatter rule.")
def test_a_noisy_signal_against_its_own_linear_resampling_does_not_part_by_its_scatter():
    (ta, ya), _ = _example_signal("bench/pump_run_08.parquet", "Pressure [bar]")
    tb = np.round(np.arange(ta[0], ta[-1], 1 / 18.5185), 9)
    res = ask({"p": (ta, ya)}, {"p": (tb, np.interp(tb, ta, ya))})
    assert not [(x["t"], x["by"], x["peak"]) for x in res["ranked"]]


@pytest.mark.xfail(strict=True, reason="T3-M1: 'A and B are copies of each other until 40.01 s' while the same answer says "
                   "'largest A - B -0.5 at 10 s' and 'Differs for single samples ... (2 times, first at 10 s)' (real: "
                   "serial_link link_tx_rx vs _day2 'rx_byte: copies until 0.1077 s' / 'rx_byte (13 times, first at "
                   "0.03053 s)'; channel link_run1/2 tx_byte 'copies until 8.202 s' / '11 times, first at 3.001 s').")
def test_copies_until_a_moment_never_differed_before_it():
    t = np.round(np.arange(0, 60, 0.01), 9)
    rng = np.random.default_rng(1)
    a = np.round(np.sin(t / 3) + rng.normal(0, 0.01, len(t)), 4)
    b = a.copy()
    b[1000] += 0.5
    b[2000] += 0.5
    b[t > 40] = np.round(np.sin(t[t > 40] / 3) + rng.normal(0, 0.01, int((t > 40).sum())), 4)
    for x in ask({"x": (t, a)}, {"x": (t, b)})["ranked"]:
        if x.get("copy"):
            assert x["peak"]["t"] >= x["t"] and not (x.get("short") and x["short"]["t"] < x["t"])
