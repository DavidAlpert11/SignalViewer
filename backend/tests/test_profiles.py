"""TM4 (owner, 2026-12-14: a profile for each icon of the objects one can add): one profile per object kind, matched to
any recording's names by role; chosen it judges (can fail), guessed it only suggests (observations); a ship is not
asked for altitude; a user's profile file changes a kind's limits."""
import json
import os

import numpy as np
import pandas as pd
import pytest

from app import autoreport
from signalviewer.cli import main
from svcore import profiles as P

EX = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples"))
COPTER = os.path.join(EX, "copter_flight.bin")


def test_every_kind_of_the_map_has_a_profile_in_both_languages():
    kinds = ("aircraft", "uav", "drone", "missile", "ship", "vehicle")     # frontend mapIcons.ts OBJECT_KINDS
    assert P.KINDS == kinds
    for k in ("generic",) + kinds:
        prof = P.load(k)
        assert prof["kind"] == k
        for lang in ("en", "he"):
            assert P.WORDS[lang]["kind"][k]
            assert all(P.WORDS[lang]["role"][r] for r, _, _ in prof["checks"])
            assert all(P.WORDS[lang]["role"][r] for r in prof["notAsked"])
    # each its own fit: what is asked of one kind is not asked of another
    assert "climb" in P.load("ship")["notAsked"] and "airspeed" in P.load("drone")["notAsked"]
    assert dict((r, (lo, hi)) for r, lo, hi in P.load("vehicle")["checks"])["roll"] != dict(
        (r, (lo, hi)) for r, lo, hi in P.load("drone")["checks"])["roll"]
    with pytest.raises(KeyError):
        P.load("submarine")


def test_roles_are_found_by_name_whatever_the_format():
    names = ["ATT.DesRoll [deg]", "ATT.Roll [deg]", "AHR2.Roll [deg]", "VIBE[0].VibeX [m/s/s]", "VIBE[0].VibeY [m/s/s]",
             "CTUN.CRt [m/s]", "GPS[0].Spd [m/s]"]
    assert P.resolve(names, "roll") == ["ATT.Roll [deg]"]                 # the command (DesRoll) is not the roll
    assert P.resolve(names, "vibration") == ["VIBE[0].VibeX [m/s/s]", "VIBE[0].VibeY [m/s/s]"]
    assert P.resolve(["phi", "theta", "speed"], "roll") == ["phi"]
    assert P.resolve(["cmd.roll", "nav.roll"], "roll") == ["nav.roll"]               # a command group is not the roll
    assert P.guess(names) == "drone"
    assert P.guess(["ARSP.Airspeed [m/s]", "ATT.Roll [deg]"]) == "uav"
    assert P.guess(["mach", "alpha [deg]", "nz [g]"]) == "missile"
    assert P.guess(["6dof.alpha", "6dof.nz", "airspeed.ias"]) == "uav"          # GN8b: an aircraft's 6-DOF, not a missile
    assert P.guess(["time", "Temp", "Pressure"]) is None


def test_a_chosen_profile_judges_and_its_limits_can_fail(tmp_path):
    out = tmp_path / "c.md"
    assert main(["report", "--auto", COPTER, "--profile", "drone", "--out", str(out)]) == 0
    md = out.read_text(encoding="utf-8")
    top = md.split("## Results")[0]
    assert "✖ **FAIL**" in top and "VibeZ" in top
    # RP-1: findings first - what it was checked against is said with the method, at the end
    assert "the profile Multirotor drone" not in top and "the profile Multirotor drone" in md.split("## How it was checked")[1]
    assert "| ✔ | \\|roll\\| at most 45 deg" in md and "17.09 deg" in md              # a pass says how close it came
    assert "Not asked of this kind: airspeed" in md
    res = json.loads((tmp_path / "c.results.json").read_text(encoding="utf-8"))
    assert res["configuration"]["profile"]["kind"] == "drone" and res["configuration"]["profile"]["chosen"] == "yes"
    assert "--profile drone --out" in res["reproduce"] and res["configuration"]["profile"]["version"] == "1"
    assert any(r["basis"] == "profile" and r["verdict"] == "fail" for r in res["rows"])


def test_a_guessed_profile_only_suggests(tmp_path):
    out = tmp_path / "g.md"
    assert main(["report", "--auto", COPTER, "--out", str(out)]) == 0
    md = out.read_text(encoding="utf-8")
    assert "No declared criteria - observations only" in md.split("## Results")[0]
    # a delivered file (218b4b8): what judged it, not how to change it in the editor
    assert "**Profile (suggested): Multirotor drone**" in md and "It was not chosen" in md and "[[profile" not in md
    res = json.loads((tmp_path / "g.results.json").read_text(encoding="utf-8"))
    assert res["configuration"]["profile"]["chosen"] == "suggested"
    assert not any(r["normative"] for r in res["rows"])
    # the app's preview of the same part keeps the hint
    from app.reportparts import expand_all
    from app.store import Store
    st = Store()
    rid = st.open_file(COPTER).id
    pv = expand_all(st, "\u27e60\u27e7", [{"kind": "part", "part": "profile", "arg": "", "opts": [], "runs": [rid]}], "en", final=False)[0]
    assert "**Profile (suggested): Multirotor drone**" in pv and "`[[profile drone]]`" in pv


def test_a_ship_is_not_asked_for_altitude_and_radians_are_converted(tmp_path):
    t = np.arange(0, 60, 0.1)
    pd.DataFrame({"time": t, "roll [rad]": 0.6 * np.sin(t / 5), "pitch [deg]": np.zeros(len(t)),
                  "climb [m/s]": np.full(len(t), 50.0)}).to_csv(tmp_path / "hull.csv", index=False)
    doc = tmp_path / "d.md"
    doc.write_text("# Sea trial\n\n[[bottomline]]\n\n[[verdicts]]\n\n[[profile ship]]\n", encoding="utf-8")
    out = tmp_path / "s.md"
    assert main(["report", "--doc", str(doc), str(tmp_path / "hull.csv"), "--out", str(out)]) == 0
    md = out.read_text(encoding="utf-8")
    assert "|roll| at most 30 deg" in md and "34.38 deg" in md                     # 0.6 rad = 34.4 deg: outside ±30
    assert "| ✔ | \\|climb" not in md and "| ✖ | \\|climb" not in md                 # a ship's climb rate is not judged
    assert "Not asked of this kind: climb rate" in md


def test_your_own_profile_changes_a_kinds_limits(tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".signalviewer" / "profiles").mkdir(parents=True)
    (home / ".signalviewer" / "profiles" / "heavy.json").write_text(json.dumps(
        {"name": "heavy-lift", "base": "drone", "limits": {"vibration": 60}}), encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    out = tmp_path / "h.md"
    assert main(["report", "--auto", COPTER, "--profile", "heavy-lift", "--out", str(out)]) == 0
    md = out.read_text(encoding="utf-8")
    assert "✔ **PASS**" in md.split("## Results")[0] and "heavy-lift (Multirotor drone)" in md.split("## How it was checked")[1]


def test_the_ready_report_names_the_profile_the_map_chose():
    scan = {"files": [{"id": "a", "name": "f.bin"}], "pairs": [], "objects": [], "reference": None, "base": None,
            "states": [], "tracks": 0, "checks": 0, "chain": [], "streams": []}
    assert "[[profile ship]]" in autoreport.ready_text("auto", scan, "en", {"profile": "ship"})
    # RP-1: the profile's paragraph only when one is guessed or chosen ("Profile: none" said nothing about the recording)
    assert "[[profile" not in autoreport.ready_text("auto", scan, "en")
    assert "[[profile]]" in autoreport.ready_text("auto", dict(scan, profile="drone"), "en")


def test_the_chain_by_the_platform():
    """GN8b: a profile sets the chain's bounds - the kind's preset, its own limits, what it does not ask"""
    drone = P.chain_limits(P.load("drone"))
    assert drone["rollMax"] == 45 and drone["alphaMax"] == 90 and drone["nzMax"] == 1000
    ac = P.chain_limits(P.load("aircraft"))
    assert ac["rollMax"] == 60 and ac["nzMax"] == 3.8 and ac["alphaMax"] == 15 and "belowStart" not in ac or ac.get("belowStart", 5) < 1e5
    ship = P.chain_limits(P.load("ship"))
    assert ship["belowStart"] == 1e6 and ship["endHeight"] == 1e6 and ship["pitchMax"] == 10
    assert P.chain_limits(P.load("generic")) == {}
    assert P.mixer_fits("drone", "V-tail") is False and P.mixer_fits("aircraft", "V-tail") and P.mixer_fits("ship", "quad X") is None
