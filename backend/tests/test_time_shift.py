"""IV10: a shift in time between two runs, found by itself and said (svcore/time_shift.py, the `timeShift` of Where
they parted). The owner: "what if the two runs differ only by a shift in time - should it be examined as part of what
changed?" A shift is one of the differences: found from several signals that agree, tested on the parted signals,
said first - never applied by itself."""
import contextlib
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import time_shift as ts  # noqa: E402
from svcore.investigate import Source  # noqa: E402
from svcore.investigate_runs import PartedRequest, where_parted  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))
FINE = 0.001


def _lag(x: np.ndarray, tau: float, dt: float) -> np.ndarray:
    """A first-order lag, exact on a fine grid."""
    a = dt / (tau + dt)
    out = np.empty_like(x)
    acc = x[0]
    for i, v in enumerate(x):
        acc += a * (v - acc)
        out[i] = acc
    return out


def _chain(delay=0.0, dt=0.01, T=60.0, steps=((5, 1.0), (20, -1.0), (35, 0.5)), t0=0.0):
    """The manager's probe: cmd (steps), speed = a lag of cmd (0.8 s), pos = a lag of speed (2.5 s); everything
    `delay` s later; sampled every `dt` from t0."""
    f = np.arange(-1.0, T + 1.0, FINE)
    c = np.zeros_like(f)
    for at, v in steps:
        c[f >= at] = v
    sp = _lag(c, 0.8, FINE)
    po = _lag(sp, 2.5, FINE)
    t = np.round(np.arange(t0, T, dt), 9)
    tt = t - delay
    return {"cmd": (t, np.interp(tt, f, c)), "speed": (t, np.interp(tt, f, sp)), "pos": (t, np.interp(tt, f, po))}


def _source(a, b):
    runs = {"a": a, "b": b}

    def signal(sid):
        rid, _, n = sid.partition("/")
        t, y = runs[rid][n]
        return np.asarray(t, float), np.asarray(y, float)

    def span(rid):
        ts_ = [np.asarray(t, float) for t, _ in runs[rid].values()]
        return min(float(t[0]) for t in ts_), max(float(t[-1]) for t in ts_)
    return Source(signal=signal, signals=lambda rid: {n: None for n in runs[rid]} if rid in runs else None, span=span)


def _parted(a, b, **kw):
    return where_parted(_source(a, b), PartedRequest(runsA=["a"], runsB=["b"], **kw))


# ------------------------------------------------------------------ the probe: wholly a shift
def test_the_probe_is_wholly_a_shift_and_lined_up_by_it_nothing_parts():
    a, b = _chain(), _chain(0.37)
    r = _parted(a, b)
    assert len(r["ranked"]) == 3                               # as lined up (from the start): every signal parts
    s = r["timeShift"]
    assert s["explains"] == "all" and s["partedWith"] == 0 and s["partedWithout"] == 3
    assert abs(s["later"] - 0.37) <= max(s["uncertainty"], 1e-3) and s["shift"] == pytest.approx(-s["later"])
    assert sorted(s["signals"]) == ["cmd", "pos", "speed"] and "groups" not in s and "drift" not in s
    # said once, first: where to look first - not again as the account's line (the account is the shift's partings)
    assert r["lookFirst"]["shift"]["kind"] == "shift" and all(e["kind"] != "shift" for e in r["story"])
    lined = _parted(a, b, align="shift", shiftBy=s["shift"])
    assert lined["ranked"] == [] and lined["shift"] == s["shift"] and "timeShift" not in lined
    assert {x["name"] for x in lined["same"]} == {"cmd", "speed", "pos"}


def test_a_shift_and_a_real_difference_some_and_the_difference_parts_at_its_time():
    a, b = _chain(), _chain(0.37)
    t, y = b["speed"]
    b["speed"] = (t, y + np.where(t > 40.0, 0.05, 0.0))
    s = _parted(a, b)["timeShift"]
    assert s["explains"] == "some" and s["partedWith"] == 1 and s["partedWithout"] == 3
    assert s["first"]["name"] == "speed" and s["first"]["t"] == pytest.approx(40.0, abs=0.02)
    assert s["later"] == pytest.approx(0.37, abs=3e-3)
    lined = _parted(a, b, align="shift", shiftBy=s["shift"])
    assert [x["name"] for x in lined["ranked"]] == ["speed"] and lined["ranked"][0]["t"] == pytest.approx(40.0, abs=0.02)


def test_a_group_later_two_of_five_is_named_and_not_offered_for_all():
    a, b = _chain(), _chain()
    late = _chain(0.37)
    for n, src, (tc, w) in (("other1", a, (7.0, 2.0)), ("other2", a, (13.0, 0.5))):
        f = np.arange(-1.0, 61.0, FINE)
        c = np.where(f >= tc, w, 0.0) + np.where(f >= tc + 20, -w, 0.0)
        y = _lag(c, 1.5, FINE)
        t = a["cmd"][0]
        a[n] = b[n] = (t, np.interp(t, f, y))
    b["speed"], b["pos"] = late["speed"], late["pos"]           # a delayed part of the chain (a sensor's latency)
    r = _parted(a, b)
    s = r["timeShift"]
    assert sorted(s["signals"]) == ["pos", "speed"] and s["later"] == pytest.approx(0.37, abs=3e-3)
    groups = {tuple(sorted(g["signals"])): g for g in s["groups"]}
    assert groups[("pos", "speed")]["shifted"] and not groups[("cmd", "other1", "other2")]["shifted"]
    # lined up by it everything, the unshifted ones would part: not "explains all"
    assert s["explains"] != "all" and sorted(s["cameTogether"]) == ["pos", "speed"]


@pytest.mark.parametrize("shift,dta,dtb", [(0.004, 0.01, 0.01), (0.37, 0.01, 0.02), (0.37, 0.01, 0.013)])
def test_sub_sample_and_two_sample_rates(shift, dta, dtb):
    a, b = _chain(dt=dta), _chain(shift, dt=dtb)
    r = _parted(a, b)
    if dta != dtb and shift < max(dta, dtb):
        assert "timeShift" not in r
        return
    s = r["timeShift"]
    assert abs(s["later"] - shift) <= 3 * s["uncertainty"] + 1e-4, s
    assert s["explains"] == "all"


def test_a_shift_below_one_coarse_sample_on_two_grids_is_not_a_difference():
    """The two-grids rule absorbs one coarse interval: no parting, no shift said."""
    r = _parted(_chain(dt=0.01), _chain(0.004, dt=0.02))
    assert r["ranked"] == [] and "timeShift" not in r


def _wander(seed: int, T=60.0):
    """A signal that moves all the time without repeating: random steps through two lags."""
    rng = np.random.default_rng(seed)
    f = np.arange(-1.0, T + 2.0, FINE)
    at = np.sort(rng.uniform(-1, T + 2, 150))
    c = np.zeros_like(f)
    for x in at:
        c[f >= x] += rng.normal()
    return f, _lag(_lag(c, 0.4, FINE), 1.0, FINE)


def test_a_drifting_clock_is_said():
    t = np.round(np.arange(0, 60, 0.01), 9)
    a, b = {}, {}
    for i in range(3):
        f, y = _wander(10 + i)
        later = 0.1 + 0.5 * t / 60.0                            # B's clock: the shift grows from 0.1 to 0.6 s
        a[f"w{i}"] = (t, np.interp(t, f, y))
        b[f"w{i}"] = (t, np.interp(t - later, f, y))
    s = _parted(a, b)["timeShift"]
    d = s["drift"]
    assert d["start"] < d["end"] and d["start"] == pytest.approx(0.1 + 0.5 * d["t0"] / 60, abs=0.03)
    assert d["end"] == pytest.approx(0.1 + 0.5 * d["t1"] / 60, abs=0.03)
    assert d["rate"] == pytest.approx(0.5 / 60, rel=0.2)


# ------------------------------------------------------------------ never a false one
def _noisy(seed, kind):
    rng = np.random.default_rng(seed)
    t = np.round(np.arange(0, 60, 0.01), 9)
    out = {}
    for i in range(4):
        if kind == "periodic":
            y = np.sin(2 * np.pi * t / (2.0 + i)) + 0.3 * np.sin(2 * np.pi * t / 0.7)
        else:
            f, w = _wander(100 + i)
            y = np.interp(t, f, w)
        out[f"s{i}"] = (t, y + 0.02 * rng.normal(size=len(t)))
    return out


@pytest.mark.parametrize("kind", ["periodic", "wander"])
def test_nothing_different_no_shift_over_eight_seeds(kind):
    for seed in range(8):
        a, b = _noisy(seed, kind), _noisy(seed + 1000, kind)
        r = _parted(a, b)
        assert "timeShift" not in r, (kind, seed, r.get("timeShift"))
        assert ts.estimate([(n, a[n], b[n]) for n in a], 0.0, 59.99) is None, (kind, seed)


def test_a_periodic_signal_never_reports_a_period():
    """A sine matches itself one period later: a shift of one period is never the answer, and a shape that is only
    periodic does not vote for a shift."""
    t = np.round(np.arange(0, 60, 0.01), 9)
    a = {f"p{i}": (t, np.sin(2 * np.pi * t / 2.0 + i)) for i in range(3)}
    b = {f"p{i}": (t, np.sin(2 * np.pi * (t - 2.0) / 2.0 + i)) for i in range(3)}       # one whole period later
    assert ts.estimate([(n, a[n], b[n]) for n in a], 0.0, 59.99) is None
    b2 = {f"p{i}": (t, np.sin(2 * np.pi * (t - 0.3) / 2.0 + i)) for i in range(3)}
    votes = [ts.vote(n, a[n], b2[n]) for n in a]
    assert all(v.get("abstain") == "periodic" for v in votes)


@pytest.mark.parametrize("seed", range(8))
def test_real_differences_without_a_shift_no_shift(seed):
    """A gain, a slower lag, an offset from a moment on: differences of shape, not of time."""
    rng = np.random.default_rng(seed)
    a = _chain()
    t = a["cmd"][0]
    f = np.arange(-1.0, 61.0, FINE)
    c = np.interp(f, *a["cmd"])
    b = {"cmd": a["cmd"], "speed": (t, np.interp(t, f, _lag(c, 0.8 * (1.2 + 0.1 * rng.random()), FINE))),
         "pos": (t, a["pos"][1] * (1.0 + 0.05 * rng.random()) + np.where(t > 30 + 5 * rng.random(), 0.02, 0.0))}
    r = _parted(a, b)
    assert r["ranked"] and "timeShift" not in r, r.get("timeShift")


def test_an_identical_pair_never_estimates():
    a = _chain()
    r = _parted(a, a)
    assert r["ranked"] == [] and "timeShift" not in r


# ------------------------------------------------------------------ the examples
def _files(*paths):
    from app.store import Store
    st = Store()
    with contextlib.redirect_stdout(sys.stderr):
        ids = [st.open_file(p).id for p in paths]
    return st, ids


@pytest.mark.parametrize("x,y", [("param_change/pump_kt050.csv", "param_change/pump_kt055.csv"),
                                 ("nav_fault/ref.csv", "nav_fault/fault.csv"),
                                 ("homework/step_sim.mat", "homework/step_measured.csv")])
def test_the_examples_report_no_shift(x, y):
    """The pump (one parameter), the navigation fault (a model changed) and the homework (a model against a
    measurement): none of them is a shift in time - their partings are differences of shape."""
    st, (a, b) = _files(os.path.join(ROOT, "examples", x), os.path.join(ROOT, "examples", y))
    r = where_parted(st._source(), PartedRequest(runsA=[a], runsB=[b]))
    assert r["ranked"] and "timeShift" not in r, r.get("timeShift")
    from app.checks import run_compare                         # nor does `cli compare`
    assert "timeShift" not in run_compare(os.path.join(ROOT, "examples", x), os.path.join(ROOT, "examples", y), {})


# ------------------------------------------------------------------ cost
def test_a_question_asked_again_does_not_estimate_again(monkeypatch):
    """IV perf: the answer (with its timeShift) is kept; Line up by ... reads the parted pairs lined up by the shift
    from the cache the estimate filled - no pair read again."""
    from app.store import Store
    from svcore import divergence as dv
    from svcore.models import Run, Signal
    st = Store()
    ids = []
    for which, d in (("A", 0.0), ("B", 0.37)):
        ch = _chain(d)
        r = Run(file_path=which, csv_display_name=which, time=ch["cmd"][0])
        for n, (t, y) in ch.items():
            r.signals[n] = Signal(name=n, data=y, time=t)
        r.compute_metadata()
        ids.append(st.add_pushed(which, r)[0].id)
    calls = {"estimate": 0, "prepare": 0}
    real_est, real_prep = ts.estimate, dv.prepare

    def est(*x, **kw):
        calls["estimate"] += 1
        return real_est(*x, **kw)

    def prep(*x, **kw):
        calls["prepare"] += 1
        return real_prep(*x, **kw)
    monkeypatch.setattr(ts, "estimate", est)
    monkeypatch.setattr(dv, "prepare", prep)
    first = where_parted(st._source(), PartedRequest(runsA=[ids[0]], runsB=[ids[1]]))
    assert calls == {"estimate": 1, "prepare": 6}               # 3 pairs as lined up, 3 lined up by the shift
    where_parted(st._source(), PartedRequest(runsA=[ids[0]], runsB=[ids[1]], cols=123))
    assert calls["estimate"] == 1
    lined = where_parted(st._source(), PartedRequest(runsA=[ids[0]], runsB=[ids[1]], align="shift",
                                                     shiftBy=first["timeShift"]["shift"]))
    assert lined["ranked"] == [] and calls == {"estimate": 1, "prepare": 6}


# ------------------------------------------------------------------ said: the report part and the command line
def _csvs(tmp_path, a, b, stem="run"):
    paths = []
    for tag, ch in (("a", a), ("b", b)):
        t = ch["cmd"][0]
        p = tmp_path / f"{stem}_{tag}.csv"
        rows = ["time,cmd,speed,pos"] + [f"{t[i]:.6f},{ch['cmd'][1][i]:.9g},{ch['speed'][1][i]:.9g},{ch['pos'][1][i]:.9g}"
                                         for i in range(len(t))]
        p.write_bytes(("\n".join(rows) + "\n").encode())
        paths.append(str(p))
    return paths


def test_the_command_line_and_the_report_say_it_in_one_wording(tmp_path, capsys):
    import json

    from app.reportparts import expand_all
    from app.reportparts_investigate import shift_row, shift_sentence
    from app.store import Store
    from signalviewer.cli import main
    pa, pb = _csvs(tmp_path, _chain(), _chain(0.37))
    assert main(["parted", pa, pb]) == 0
    out = capsys.readouterr().out
    assert main(["parted", pa, pb, "--json"]) == 0
    doc = json.loads(capsys.readouterr().out)
    sh = doc["investigation"]["timeShift"]
    line = shift_sentence(sh, "en")
    assert line.startswith("B is A, 0.37 s later") and line.endswith("lined up that way nothing parts")
    assert line in out and f"--align shift --shift-by {sh['shift']:.6g}" in out
    assert out.index(line) < out.index("What happened, in order")
    assert doc["investigation"]["lookFirst"]["shift"]["kind"] == "shift"
    assert out.count("is A, 0.37 s later") == 1                       # the headline once; the row of what differs short
    assert "  Time: B 0.37 s later than A (--align shift" in out
    assert out.index("Lined up as now, every parting below is the shift.") < out.index("As recorded, before lining up by 0.37 s")
    # lined up by it: nothing parts (exit 3), and the command says how it was lined up
    assert main(["parted", pa, pb, "--align", "shift", "--shift-by", f"{sh['shift']:.9g}"]) == 3
    assert "lined up by a given shift" in capsys.readouterr().out
    # the report part: the same sentence (en; he in its own words), and `align shift S`
    st = Store()
    with contextlib.redirect_stdout(sys.stderr):
        a, b = st.open_file(pa).id, st.open_file(pb).id
    for lang in ("en", "he"):
        items = [{"kind": "part", "part": "parted", "arg": "", "opts": [], "runs": [a, b]}]
        md, _ = expand_all(st, "⟦0⟧\n", items, lang)
        assert shift_sentence(sh, lang) in md and md.count(shift_sentence(sh, lang)) == 1, lang
        assert shift_row(sh, lang) in md, lang
    items = [{"kind": "part", "part": "parted", "arg": "", "opts": [f"align shift {sh['shift']:.9g}"], "runs": [a, b]}]
    md, _ = expand_all(st, "⟦0⟧\n", items, "en")
    assert "lined up by a given shift" in md and "B is A" not in md


def test_the_sentence_is_the_screens():
    """The screen's sentences (frontend partedStory.test.ts) are these, word for word."""
    from app.reportparts_investigate import shift_sentence
    e = {"t": 0, "kind": "shift", "signals": ["pos", "speed", "cmd"], "later": 0.369656, "uncertainty": 0.000577, "explains": "all",
         "partedWith": 0, "partedWithout": 3}
    assert shift_sentence(e) == "B is A, 0.37 s later (3 signals agree): lined up that way nothing parts"
    e2 = {"t": 0, "kind": "shift", "signals": ["speed", "pos"], "later": -0.37, "uncertainty": 0.002, "explains": "some", "partedWith": 3,
          "partedWithout": 4, "first": {"name": "x [m]", "t": 40.01, "tUncertainty": 0},
          "groups": [{"later": -0.37, "uncertainty": 0.002, "signals": ["speed", "pos"], "shifted": True},
                     {"later": 0, "uncertainty": 0.001, "signals": ["cmd", "o1"], "shifted": False}],
          "drift": {"start": 0.1, "end": 0.6, "t0": 3, "t1": 57, "rate": 0.0093, "signals": ["speed", "pos"]}}
    assert shift_sentence(e2) == ("speed, pos: the same in A as in B, 0.37 s later; the other 2 signals not shifted: lined up "
                                  "that way 3 of 4 signals still part - the first then is x (40.01 s); it grows from 0.1 s to 0.6 s "
                                  "through the run (3 s to 57 s): clocks at different rates?")
    # many parted: only the first RECHECK judged again - said
    many = {**e, "partedWithout": 40, "checked": 16}
    assert shift_sentence(many).endswith("nothing parts (judged again: the first 16 that parted)")


def test_compare_differences_and_cli_compare_say_it_and_never_apply_it(tmp_path, capsys):
    """Where a comparison lists what differs and no lining up was asked: the shift is said (with how to line them up),
    the numbers stay those of the times as recorded."""
    from app.checks import run_compare
    from app.reportparts import expand_all
    from app.routes.compare import CompareAllRequest, compare_shifts, compare_table
    from app.store import store
    pa, pb = _csvs(tmp_path, _chain(), _chain(0.37))
    res = run_compare(pa, pb, {})
    sh = res["timeShift"]
    assert sh["later"] == pytest.approx(0.37, abs=3e-3) and len(sh["signals"]) >= 2
    note = next(r for r in res["results"] if r["name"] == "(time alignment)")
    assert note["status"] == "info" and "--align -0.37" in note["message"] and "not applied" in note["message"]
    assert all(r["rmsDiff"] > 0 for r in res["results"] if r.get("rmsDiff") is not None)       # as recorded
    assert "timeShift" not in run_compare(pa, pa, {})
    assert "timeShift" not in run_compare(pa, pb, {}, align="-0.37")
    # the Compare panel's list (the app's store) and [[differences]]
    with contextlib.redirect_stdout(sys.stderr):
        a, b = store.open_file(pa).id, store.open_file(pb).id
    try:
        ca = CompareAllRequest(runs=[a, b], baselineRun=a)
        shifts = compare_shifts(ca, compare_table(ca))
        assert list(shifts) == [b] and shifts[b]["later"] == pytest.approx(0.37, abs=3e-3)
        assert compare_shifts(CompareAllRequest(runs=[a, b], baselineRun="mean"), compare_table(ca)) == {}
        for lang, word in (("en", "looks like"), ("he", "נראה כמו")):
            items = [{"kind": "part", "part": "differences", "arg": "", "opts": [], "runs": [a, b]}]
            md, _ = expand_all(store, "⟦0⟧\n", items, lang)
            assert word in md and ("0.37" in md), lang
    finally:
        store.remove(a)
        store.remove(b)


def test_a_shift_said_as_a_reader_uses_it():
    """Three significant digits; the uncertainty (one digit) only where it matters at the precision shown."""
    from app.reportparts_investigate import shift_number, shift_row
    assert shift_number(0.369656, 0.000577) == "0.37"
    assert shift_number(-0.37, 0.004) == "0.37"
    assert shift_number(0.369656, 0.006) == "0.370 ± 0.006"
    assert shift_number(0.0399, 0.00004) == "0.0399"
    assert shift_number(0.0399, 0.0006) == "0.0399 ± 0.0006"
    assert shift_number(12.34, 0.3) == "12.3 ± 0.3" and shift_number(123.4, 0.3) == "123"
    assert shift_number(0.1, 0) == "0.1"
    e = {"signals": ["a", "b"], "later": -0.25, "uncertainty": 0.001}
    assert shift_row(e) == "Time: A 0.25 s later than B"
    assert shift_row({**e, "groups": [{"signals": ["c"], "shifted": False}]}) == "Time: a, b 0.25 s later in A"
    assert shift_row(e, "he") == "זמן: A מאוחרת ב-\u20680.25\u2069 ש' מ-B"


def test_fidelity_lines_up_by_itself_and_never_shows_the_note():
    """[[fidelity]] always lines the test up (auto): run_compare's 'looks like … later' row never comes there; its own
    'aligned by … s on …' line stays the one said (the sim-vs-flight example, en + he)."""
    from app.reportparts import expand_all
    from app.store import Store
    st = Store()
    ex = os.path.join(ROOT, "examples", "sim_vs_flight")
    with contextlib.redirect_stdout(sys.stderr):
        a = st.open_file(os.path.join(ex, "sim_attitude_doublets.mat")).id
        b = st.open_file(os.path.join(ex, "flight_attitude_doublets.bin")).id
    for lang, said, never in (("en", "aligned by -104.4 s on ATT.DesRoll", "looks like"), ("he", "מיושר ב-\u2066-104.4\u2069 ש'", "נראה כמו")):
        md, _ = expand_all(st, "⟦0⟧\n", [{"kind": "part", "part": "fidelity", "arg": "", "opts": [], "runs": [a, b]}], lang)
        assert said in md and never not in md and "(time alignment)" not in md, lang



def test_one_signal_alone_not_shifted_does_not_stand_against_the_shift():
    """M4: a common input recorded alike in both runs (one signal, not shifted) is that signal's own timing, as one
    shifted signal is: no group of its own (abstained 'alone') - it turned 'explains: all' into 'some'. Two or more not
    shifted stay a group (a delayed part of the chain: test_a_group_later_two_of_five...)."""
    a, b = _chain(), _chain(0.37)
    t = a["cmd"][0]
    a["common"] = b["common"] = (t, np.sin(t / 3))
    s = _parted(a, b)["timeShift"]
    assert s["explains"] == "all" and "groups" not in s


def test_a_crop_moved_to_zero_is_found_as_a_shift():
    """M9: run_012 against its own 20 .. 60 s re-zeroed (export --t0 20 --t1 60 --from-zero): a 20 s shift in a 40 s
    overlap was beyond the shifts tried (a quarter of the span: 15 s). One run a part of the other: the search reaches
    as far as it fits (`searched`: the difference of the lengths + a quarter of the shorter)."""
    import pandas as pd
    from svcore.time_shift import searched
    d = pd.read_csv(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_012.csv"))
    t = d["Time"].to_numpy(float)
    keep = (t >= 20) & (t <= 60)
    a = {n: (t, d[n].to_numpy(float)) for n in ("RPM", "Speed [km/h]", "Throttle [%]")}
    b = {n: (t[keep] - 20, d[n].to_numpy(float)[keep]) for n in a}
    assert searched(a["RPM"], b["RPM"]) == pytest.approx(20 + 0.25 * 40, abs=0.1)
    s = _parted(a, b)["timeShift"]
    assert s["later"] == pytest.approx(-20.0, abs=0.01) and s["explains"] == "all"


@pytest.mark.parametrize("rel", ["gnc_split/nominal_nav.csv", "folder_of_flights/X8-A_2026-09-02.bin"])
def test_an_exactly_shifted_copy_is_lined_up_exactly(rel):
    """N-M2: a recording against itself 12.345 s later (aligned as recorded): the shift proposed was -12.3618 (placed
    between the curve's grid points by a parabola) and lined up by it some signals still parted. Each signal of the
    group now places it on its own samples: exactly, and lined up by it nothing parts."""
    import contextlib
    from signalviewer.investigation import open_files
    with contextlib.redirect_stderr(open(os.devnull, "w")), contextlib.redirect_stdout(open(os.devnull, "w")):
        st, (r,) = open_files([os.path.join(os.path.dirname(__file__), "..", "..", "examples", rel)])
    src = st._source()
    a = {n: tuple(np.asarray(v, float) for v in src.signal(f"{r._id}/{n}")) for n in src.signals(r._id)}
    a = {n: v for n, v in a.items() if len(v[0]) > 8}
    b = {n: (t + 12.345, y) for n, (t, y) in a.items()}
    s = _parted(a, b, align="aligned")["timeShift"]
    assert s["later"] == pytest.approx(12.345, abs=1e-6) and s["explains"] == "all"
    assert not _parted(a, b, align="shift", shiftBy=s["shift"])["ranked"]


@pytest.mark.parametrize("noise", (0.0, 0.02, 0.1))
@pytest.mark.parametrize("signals", (2, 4))
def test_the_uncertainty_holds_the_true_shift(noise, signals):
    """CMP-1: 0.498 +- 0.0006 was said of 0.5, and with two noisy signals no shift at all. Over many pairs: always said, and
    the truth within twice what is said."""
    from svcore.time_shift import between
    t, knots = np.arange(0, 60, .02), np.arange(-5, 70, 1.0)
    for seed in range(8):
        rng, true, pairs = np.random.default_rng(seed), .5 + .013 * seed, []
        for k in range(signals):
            walk = np.random.default_rng(1000 + 10 * seed + k).normal(size=len(knots)).cumsum()
            a, b = np.interp(t, knots, walk), np.interp(t - true, knots, walk)
            pairs.append((f"s{k}", (t, a + noise * rng.normal(size=len(t))), (t, b + noise * rng.normal(size=len(t)))))
        got = between(pairs)
        assert got is not None, seed
        assert abs(got["later"] - true) <= 2 * got["uncertainty"] + 1e-6, (seed, got["later"], got["uncertainty"])
        assert got["uncertainty"] < 0.02                                       # no wider than a sample
