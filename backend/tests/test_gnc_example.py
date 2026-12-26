"""The end-to-end example (Help > Examples > guidance, navigation and control - end to end): its two layouts and its
written report on the recording, and the story the data holds - a fault planted in each stage of the chain, a manual
phase that is an event and not a failure."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end"))
RUN = os.path.join(EX, "mission_run.csv")
PARTS = ["chain", "summary", "chain", "states", "moments", "chain", "chain", "chain", "chain", "navigation", "chain", "chain", "chain", "chain", "chain"]          # GN8: + [[chain response]]


def _open():
    from app.store import Store
    st = Store()
    return st, st.open_file(RUN).id


def test_the_planted_faults_are_in_the_data():
    st, rid = _open()

    def sig(name):
        t, y = st.signal(f"{rid}/{name}")
        return np.asarray(t, float), np.asarray(y, float)

    def between(name, a, b):
        t, y = sig(name)
        return y[(t >= a) & (t < b)]
    t, alpha = sig("6dof.alpha")
    assert alpha.max() == pytest.approx(24.0) and 150.0 <= t[np.argmax(alpha)] < 150.6        # past the 20 deg bound, half a second
    assert np.mean(between("mag.heading", 20, 60) - between("6dof.att.yaw", 20, 60)) == pytest.approx(8.0, abs=0.5)
    assert np.all(np.isnan(between("gps.lat", 60.05, 63.95)))                                 # the GPS is silent for 4 s
    dv = sig("ins.vel.n")[1] - sig("6dof.vel.n")[1]
    assert np.mean(dv[(t >= 170) & (t < 176)]) == pytest.approx(6.0, abs=0.3) and abs(np.mean(dv[t < 160])) < 0.1
    dn = np.radians(sig("ins.lat")[1] - sig("6dof.lat")[1]) * 6378137.0
    assert 24 < dn.max() < 28 and 199 < t[np.argmax(dn)] < 200.1 and np.abs(dn[t < 180]).max() < 5
    assert np.all(np.isnan(between("ctrl.roll_cmd", 112.05, 131.95)))                        # flown by hand: no attitude command
    assert 14 < np.abs(between("ctrl.roll", 112, 132)).max() < 16
    # GN8: the second solution's roll in radians, a frequency sweep in the roll-rate command, the model's mixer
    assert np.abs(between("ekf.att.roll", 150, 190)).max() < 0.6 and np.abs(between("6dof.att.roll", 150, 190)).max() > 20
    assert np.abs(between("ctrl.p_cmd", 82, 98) - between("ctrl.p_cmd", 62, 78)).max() > 4
    ring = np.abs(between("ctrl.q", 160, 170) - between("ctrl.q_cmd", 160, 170))
    assert 7.5 < ring.max() < 8.5 and np.abs(between("ctrl.q", 60, 100) - between("ctrl.q_cmd", 60, 100)).max() < 1
    assert sig("6dof.alt")[1][-1] > 40                                                         # the recording ends in the air
    with open(os.path.join(EX, "mission_run.model.json"), encoding="utf-8") as f:
        m = json.load(f)
    assert m["aero"]["Cnb"] < 0 and m["mixer"]["vtail_r"] == {"pitch": 1.0, "yaw": -1.0}     # the wrong sign; the mixer


def test_the_chain_finds_them():
    """The final table: an error in the 6-DOF, the model's data, the sensors, the navigation, guidance and control;
    the manual phase leaves the roll loop a limitation, not an error."""
    from app.autoreport import prepare
    from app.reportparts import expand_all
    st, rid = _open()
    out, items, problems = prepare(st, "[[chain table]]", [rid], "en")
    assert problems == []
    md, _ = expand_all(st, out, items, "en")
    rows = {tuple(c.strip() for c in ln.strip("|").split("|")[:2]): ln for ln in md.splitlines() if ln.startswith("| ")}
    for key in (("Physics model", "6dof"), ("Model data", "aero.Cnb"), ("Sensors", "mag.heading"), ("Navigation", "ins"),
                ("Guidance", "waypoints"), ("Control", "ctrl.q")):
        assert "⚠ off" in rows[key], key                 # TM: the chain's statuses are observations, never ✖
    assert "○ sound" in rows[("Control", "ctrl.roll")]     # its steps answered as it always answers them (svcore/loop_usual.py)
    # GN8: every chain check something to find
    assert "2 different command chain" in rows[("Guidance", "modes")]
    assert "deg → rad" in rows[("Navigation", "6dof.att.roll ↔ ekf.att.roll")]
    assert "closed loop, through its command" in rows[("Control", "sweep ctrl.p_cmd → ctrl.p")]
    assert "○ sound" in rows[("Mixer", "against the model")] and "◐" in rows[("Navigation", "solutions")] or "?" in rows[("Navigation", "solutions")]
    assert "◐" in rows[("Actuators (servos)", "act.aileron_r")] and "at its maximum (20.0) 25" in rows[("Actuators (servos)", "act.aileron_l")]
    assert "◐" in rows[("Sensors", "gps")] and "ends in the air" in rows[("Physics model", "end of the recording")]
    assert "Observed: 7 off" in md                    # GN8: + the second solution (ekf)


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_template_and_report_fit_the_recording(lang, suffix):
    """The layout opens every plot and map object on the recording with nothing missing, and every part and value of
    the written report (the same text as the .md the command line reads) is filled."""
    from app.autoreport import prepare
    from app.reportdoc import field_context
    from app.reportparts import expand_all
    from svcore import templates as tplm
    from svcore.docfields import evaluate_fields
    with open(os.path.join(EX, f"mission_run.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"mission_run_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    assert tpl["id"] == f"gnc-end-to-end-{lang}"
    st, rid = _open()
    runs = st.list()
    bind = tplm.auto_bind(tplm.expand(tpl, [tpl]), runs)
    assert bind["run"] == rid
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and [len(t["plots"]) for t in res["tabs"]] == [4, 4, 4, 4]
    first = res["tabs"][0]
    assert [p["mode"] for p in first["plots"]] == ["3d", "att", "time", "time"] and first["sharedStates"]
    assert [(o["cls"] if "cls" in o else o["aim"]) for o in first["plots"][0]["objects"]] == ["truth", "navigation", "receiver", "waypoint", "target"]
    assert len(first["plots"][1]["objects"]) == 2 and all(o["roll"] and o["yaw"] for o in first["plots"][1]["objects"])
    out, items, problems = prepare(st, tpl["report"]["text"], [rid], lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert [it["part"] for it in items if it["kind"] == "part"] == PARTS
    values = [it for it in items if it["kind"] == "value"]
    got = evaluate_fields(values, field_context(st))
    assert not [r for r in got if r.get("error")], [r for r in got if r.get("error")][:3]
    assert [r["text"] for r in got] == ["15", "24", "8", "8"]
    md, _ = expand_all(st, out, items, lang)
    assert "⚠ [[" not in md and md.count("⚠") >= 12                    # no part refused its options; what is off is said


def test_a_loop_against_its_command_shows_the_difference_on_the_right():
    """RP9 (owner, 2026-12-10): a command, its execution and their difference - the difference on an axis of its own."""
    from app.autoreport import prepare
    from app.reportparts import expand_all
    st, rid = _open()
    out, items, _ = prepare(st, "[[chain control]]", [rid], "en")
    expand_all(st, out, items, "en")
    plots = [p for it in items if it.get("kind") == "plots" for p in it["plots"] if "ctrl.q" in p["title"]]
    assert plots, "the pitch-rate loop's plot"
    diff = [s for s in plots[0]["signals"] if s.get("axis") == "right"]
    assert len(diff) == 1 and diff[0]["label"].startswith("difference")


def test_what_to_look_at_links_each_finding_to_its_stage():
    """RP3: each item of What to look at links to the section that found it - the stage, not the verdict table that
    says it too; the rest unfold in place (a [!MORE] block)."""
    from app.autoreport import prepare
    from app.reportparts import expand_all
    st, rid = _open()
    text = open(os.path.join(EX, "mission_run_report.md"), encoding="utf-8").read()
    out, items, _ = prepare(st, text, [rid], "en")
    md, _ = expand_all(st, out, items, "en")
    head = md[:md.index("## What was recorded")]
    line = next(x for x in head.split("\n") if "ctrl.q: was up to" in x)
    assert "away from its command" in line and "· [details](#h-control)" in line
    assert line.count("(") == line.count(")") and "mission_run.csv" not in line      # cut outside the brackets, no file's name in its middle
    assert "> [!MORE] and " in head and "> - ⚠" in head
    # lecturer's review 3.3: a delivered file (PDF, Word) cannot unfold - every one listed, no "show them"
    out, items, _ = prepare(st, text, [rid], "en")
    md, _ = expand_all(st, out, items, "en", final=True)
    head = md[:md.index("## What was recorded")]
    assert "[!MORE]" not in head and "show them" not in head and head.count("- ⚠") + head.count("- ✖") > 7


def test_the_chain_in_one_line_links_each_stage():
    """RP4: [[chain strip]] - the stages in order, each with its worst status, linked to its own section."""
    from app.autoreport import prepare
    from app.reportparts import expand_all
    st, rid = _open()
    text = open(os.path.join(EX, "mission_run_report.md"), encoding="utf-8").read()
    out, items, _ = prepare(st, text, [rid], "en")
    md, _ = expand_all(st, out, items, "en")
    line = next(ln for ln in md.splitlines() if ln.startswith("**The chain:**"))
    assert line.index("Physics model") < line.index("Navigation") < line.index("Control") < line.index("Mixer")
    assert "✖ [Navigation](#h-navigation)" in line and "✖ [Control](#h-control)" in line and "✔ [Actuators (servos)]" in line and "◐ [Mixer]" in line       # a mark follows the one list
