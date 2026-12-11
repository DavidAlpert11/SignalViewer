"""The bridge-inspection example as it opens (Help > Examples > a bridge inspection - simulation and field test): its
two layouts and its written report on the two recordings, and the story the report tells - the simulation inspects
every point, the field test does not and its navigation believes it did. (The data itself: test_bridge_example.py.)"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "bridge_inspection"))
SIM, FIELD = os.path.join(EX, "sim_run.csv"), os.path.join(EX, "field_test.csv")


@pytest.fixture(scope="module")
def opened():
    from app.store import Store
    st = Store()
    return st, [st.open_file(SIM).id, st.open_file(FIELD).id]


def _parts(st, rids, text, lang="en"):
    from app.autoreport import prepare
    from app.reportparts import expand_all
    out, items, problems = prepare(st, text, rids, lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    parts = [(it["part"], it["arg"]) for it in items if it["kind"] == "part"]         # expand_all marks the items done
    return expand_all(st, out, items, lang)[0], parts


def test_the_story_the_report_tells(opened):
    st, rids = opened
    md, _ = _parts(st, rids, "[[chain mission]]\n\nFIDELITY\n\n[[chain fidelity]]\n\n[[chain identify]]")
    mission, rest = md.split("FIDELITY")
    assert "32 of 32 points inspected" in mission and "only 28 of 32 points inspected" in mission
    assert "believes it inspected 4 point(s) it never saw" in mission and "it reports 100 %" in mission
    assert "nearer than the 3 m to keep" in mission and "A collision in 0 of 2 recordings" in mission
    assert "| sim_run.csv | 32 / 32 (100 %) |" in mission and "| field_test.csv | 28 / 32 (88 %) |" in mission
    # the model against reality: the GPS outage, the thrust level and the mission's own outcome are among the differences
    rows = [ln for ln in rest.splitlines() if ln.startswith("| ")]
    assert any("| gps | longest gap (s) |" in r for r in rows) and any("| mix.thrust | typical level |" in r for r in rows)
    assert any("| coverage | points inspected (%) | 100 |" in r for r in rows)
    # the physical model from the flight: the loops answer about 2.4 times slower, more drag than modelled
    roll = next(r for r in rows if r.startswith("| Time constant - ctrl.roll"))
    assert "×2.4" in roll
    assert any(r.startswith("| Drag, forward") and "×1.5" in r for r in rows)


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_template_and_report_fit_the_recordings(opened, lang, suffix):
    """The layout opens every plot and map object on the two recordings with nothing missing, and every part of the
    written report (the same text as the .md the command line reads) is filled."""
    from svcore import templates as tplm
    st, rids = opened
    with open(os.path.join(EX, f"bridge_inspection.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"bridge_inspection_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    assert tpl["id"] == f"bridge-inspection-{lang}"
    runs = st.list()
    bind = tplm.auto_bind(tplm.expand(tpl, [tpl]), runs)
    assert bind == {"sim": rids[0], "field": rids[1]}
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and [len(t["plots"]) for t in res["tabs"]] == [4, 4, 4, 4]
    first = res["tabs"][0]
    assert [p["mode"] for p in first["plots"]] == ["3d", "geo", "time", "time"] and first["sharedStates"]
    for p in first["plots"][:2]:                           # flown, believed, simulated, the waypoint in force
        assert [o["lat"].split("/")[1] for o in p["objects"]] == ["truth.lat", "ins.lat", "6dof.lat", "wp.lat"]
        assert [o["lat"].split("/")[0] for o in p["objects"]] == [rids[1], rids[1], rids[0], rids[1]]
    md, parts = _parts(st, rids, tpl["report"]["text"], lang)
    assert parts == [
        ("summary", ""), ("chain", "mission"), ("navigation", ""), ("chain", "fidelity"), ("chain", "identify")]
    assert "⚠ [[" not in md and "28" in md and "32" in md and "×2.4" in md


def test_the_fidelity_tolerance_is_a_threshold(opened, monkeypatch):
    """IN6: Settings ▸ Events found by themselves ▸ The model against reality - a wider tolerance lets more measures agree"""
    from app import thresholds
    st, rids = opened
    md30, _ = _parts(st, rids, "[[chain fidelity]]")
    monkeypatch.setattr(thresholds, "user", lambda: {"fidelityTol": 400.0})
    md400, _ = _parts(st, rids, "[[chain fidelity]]")
    assert "beyond 30 %" in md30 and "beyond 400 %" in md400
    rows = lambda md: sum(1 for ln in md.splitlines() if ln.startswith("| ") and not ln.startswith("| ---"))  # noqa: E731
    assert rows(md400) < rows(md30)
