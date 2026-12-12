"""The exterior-ballistics lecture example (Help > Examples): the model's physics, the recordings it writes, the
lecture's template and its written report."""
import csv
import json
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore.example_data import ballistic_model as bm  # noqa: E402
from svcore.example_data import make_ballistics as mb  # noqa: E402

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "ballistics"))


def test_vacuum_meets_the_analytic_parabola():
    """No air: the range is v0^2 sin(2 theta) / g, the apex v0^2 sin^2(theta) / (2 g), to the integrator's precision."""
    for v0, el in ((800.0, 45.0), (300.0, 30.0), (550.0, 62.5)):
        sh = bm.Shell(v0=v0, elevation=el, azimuth=123.0)
        f = bm.facts(bm.fly(sh, bm.Conditions(drag=False), 0.01, 1), sh)
        th = math.radians(el)
        assert f["range"] == pytest.approx(v0 ** 2 * math.sin(2 * th) / bm.G0, rel=1e-10, abs=1e-6)
        assert f["tof"] == pytest.approx(2 * v0 * math.sin(th) / bm.G0, rel=1e-10)
        assert f["apex"] == pytest.approx((v0 * math.sin(th)) ** 2 / (2 * bm.G0), rel=1e-6)
        assert f["impact_speed"] == pytest.approx(v0, rel=1e-9) and f["impact_angle"] == pytest.approx(el, abs=1e-6)
        assert abs(f["drift"]) < 1e-6


def test_energy_balance_and_step_halving():
    """With drag, wind and Coriolis: e(t) - e(0) - W_drag(t) stays at round-off; halving the step moves the impact by
    under a millimetre (RK4 at 0.01 s has converged)."""
    sh = bm.Shell(v0=800.0, elevation=45.0, azimuth=285.0, cd_scale=1.02)
    cond = bm.Conditions(wind_east=10.0, wind_north=-6.0, coriolis=True, latitude=32.6)
    tr = bm.fly(sh, cond, 0.01, 5)
    ch = bm.channels(tr, sh, cond)
    assert abs(ch["energy_resid"]).max() < 1e-6 * ch["energy"][0]
    assert ch["energy"][-1] < 0.25 * ch["energy"][0]                     # most of it went to the air
    a, b = bm.facts(tr, sh), bm.facts(bm.fly(sh, cond, 0.005, 10), sh)
    assert abs(a["range"] - b["range"]) < 1e-3 and abs(a["drift"] - b["drift"]) < 1e-3 and abs(a["tof"] - b["tof"]) < 1e-6
    assert tr.r[-1, 2] == pytest.approx(0.0, abs=1e-6)                   # the last step ends on the ground


def test_physics_points_the_right_way():
    """Drag shortens the range; a tail wind lengthens it; a cross wind to the right drifts right; Coriolis in the
    northern hemisphere drifts right; the standard atmosphere carries further than sea-level air everywhere."""
    sh = bm.Shell(v0=800.0, elevation=45.0, azimuth=0.0)
    f = lambda c: bm.facts(bm.fly(sh, c, 0.02, 50), sh)                  # noqa: E731
    still, tail, right, cor, dense = (f(bm.Conditions()), f(bm.Conditions(wind_north=10)), f(bm.Conditions(wind_east=10)),
                                      f(bm.Conditions(coriolis=True, latitude=32.6)), f(bm.Conditions(uniform_air=True)))
    assert 15000 < still["range"] < 30000 and still["impact_angle"] > 45
    assert tail["range"] > still["range"] and right["drift"] > 10 and cor["drift"] > 10 and dense["range"] < still["range"]
    assert bm.atmosphere(0.0)[1] == pytest.approx(1.225, abs=1e-3) and bm.atmosphere(11000.0)[0] == pytest.approx(216.65)
    assert bm.drag_coefficient(1.05) > bm.drag_coefficient(0.5) and bm.drag_coefficient(3.0) < bm.drag_coefficient(1.2)


def test_the_example_files():
    """The source beside the data is svcore's; the recordings name their objects so the map finds them; the radar
    misses the model by a visible amount and the met message closes most of it; the firing table's best elevations."""
    text = lambda p: open(p, "rb").read().replace(b"\r\n", b"\n")      # git gives svcore's file CRLF on Windows
    assert text(os.path.join(EX, "ballistic_model.py")) == text(bm.__file__), \
        "examples/ballistics/ballistic_model.py differs from svcore's: run tools/make_ballistics.py"
    from app.store import Store
    from svcore.objects import addable, detect
    st = Store()
    found = {}
    for f in mb.FILES:
        lr = st.open_file(os.path.join(EX, f))
        names = list(lr.run.signals)
        found[f] = {c["prefix"]: c.get("aim") for c in detect([(f"r/{n}", n) for n in names], "r", f)["candidates"] if addable(c)}
    assert found == {"vacuum.csv": {"vacuum": None}, "model_nominal.csv": {"model": None, "target": "target"},
                     "radar_track.csv": {"radar": None, "impact": "impact"}, "model_with_met.csv": {"met": None, "met_impact": "impact"}}

    def last(f, col):
        with open(os.path.join(EX, f), newline="") as fh:
            return float(list(csv.DictReader(fh))[-1][col])
    model, radar, met = last("model_nominal.csv", "model.downrange [m]"), last("radar_track.csv", "radar.downrange [m]"), last("model_with_met.csv", "met.downrange [m]")
    assert 500 < model - radar < 2000 and abs(met - radar) < 0.5 * (model - radar)
    assert abs(last("radar_track.csv", "radar.crossrange [m]") - last("model_with_met.csv", "met.crossrange [m]")) < 30
    assert abs(last("vacuum.csv", "check.range_error [m]")) < 1e-6
    with open(os.path.join(EX, "firing_table.csv"), newline="") as fh:
        rows = list(csv.DictReader(fh))
    best = {}
    for r in rows:
        k = (r["atmosphere"], float(r["v0_mps"]))
        if k not in best or float(r["range_m"]) > float(best[k]["range_m"]):
            best[k] = r
    assert all(float(best[("uniform", v)]["elevation_deg"]) < 45 for v in (400.0, 600.0, 800.0, 1000.0))     # drag pulls it down
    assert float(best[("standard", 1000.0)]["elevation_deg"]) > 45                                          # thin air up high


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_lecture_template_and_report_fit_the_recordings(lang, suffix):
    """The layout opens every plot and object on the example's files, and every value, plot and part of the written
    report (the same text as the .md the command line reads) is filled - none left with an error."""
    from app.autoreport import prepare
    from app.reportdoc import field_context
    from app.store import Store
    from svcore import templates as tplm
    from svcore.docfields import evaluate_fields
    with open(os.path.join(EX, f"lecture.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"lecture_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    st = Store()
    rids = [st.open_file(os.path.join(EX, f)).id for f in mb.FILES]
    runs = st.list()
    e = tplm.expand(tpl, [tpl])
    bind = tplm.auto_bind(e, runs)
    assert [bind[s["id"]] for s in tpl["slots"]] == rids                 # each slot its own file
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and len(res["tabs"]) == 5
    assert len(res["tabs"][0]["plots"][0]["objects"]) == 7
    assert all(o["kind"] == "missile" for o in res["tabs"][0]["plots"][0]["objects"])
    _, items, problems = prepare(st, tpl["report"]["text"], rids, lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert {it["part"] for it in items if it["kind"] == "part"} == {"trajectory"}
    xy = [p for it in items if it["kind"] == "plots" for p in it["plots"] if p["mode"] == "xy"]
    assert len(xy) == 1 and xy[0]["xSignal"].endswith("model.downrange [m]")
    values = [it for it in items if it["kind"] == "value"]
    out = evaluate_fields(values, field_context(st))
    assert not [r for r in out if r.get("error")], [r for r in out if r.get("error")][:3]
    text = {v["src"].strip(): r["text"] for v, r in zip(values, out)}
    assert text["final({vacuum.downrange [m]}) :,.0f"] == "65,262" and text["final({model.downrange [m]}) :,.0f"] == "22,173"
