"""EX: the servo example (Help > Examples > a simulation against its requirements): its layout in both languages binds
to the .mat and the HDF5 file, its report is filled, and the answer it is built around is in the data."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore.example_data import make_servo_layout as ml  # noqa: E402

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "simulation"))


def test_the_story_is_in_the_data():
    """The servo overshoots 10.78 % against 8 % - the only failing requirement; the tank misses its tracking after the
    inflow disturbance by 7.2 degrees at 1738 s - the only failing one there; the report's numbers are these."""
    from app.checks import load_checks, run_checks
    from app.store import Store
    st = Store()
    out = {}
    for f in ml.FILES:
        r = st.open_file(os.path.join(EX, f))
        base = os.path.join(EX, f.rsplit(".", 1)[0] + ".checks.json")
        out[f] = {x["name"]: x for x in run_checks(os.path.join(EX, f), load_checks(base), st, r.id)["results"]}
    servo, plant = out["servo_step.mat"], out["process_plant.h5"]
    assert [n for n, x in servo.items() if x["status"] == "fail"] == ["Overshoot at most 8 %"]
    assert servo["Overshoot at most 8 %"]["value"] == pytest.approx(10.78, abs=0.01)
    assert servo["Rises in 0.6 s"]["value"] == pytest.approx(0.478, abs=0.001)
    assert servo["Settles within 2 % in 1.5 s"]["value"] == pytest.approx(1.127, abs=0.001)
    assert servo["Steady-state error at most 0.05"]["value"] < 0.001
    assert [n for n, x in plant.items() if x["status"] == "fail"] == ["Temperature within 1 °C of the set point"]
    assert plant["Temperature within 1 °C of the set point"]["value"] == pytest.approx(7.17, abs=0.01)
    assert plant["Reaches the new set point in 6 minutes"]["value"] == pytest.approx(351.8, abs=0.1)


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_layout_and_report_fit_the_recordings(lang, suffix):
    """Every plot opens on the two files with nothing missing, the written report is the same text as the .md, and
    its parts and values are all filled."""
    from app.autoreport import prepare
    from app.reportdoc import field_context
    from app.store import Store
    from svcore import templates as tplm
    from svcore.docfields import evaluate_fields
    with open(os.path.join(EX, f"servo_step.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"servo_step_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    assert tpl["id"].endswith("-" + lang)
    st = Store()
    rids = [st.open_file(os.path.join(EX, f)).id for f in ml.FILES]
    runs = st.list()
    e = tplm.expand(tpl, [tpl])
    bind = tplm.auto_bind(e, runs)
    assert [bind[s["id"]] for s in tpl["slots"]] == rids
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and len(res["tabs"]) == 4
    _, items, problems = prepare(st, tpl["report"]["text"], rids, lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert {it["part"] for it in items if it["kind"] == "part"} == {"toc", "requirements"}
    values = [it for it in items if it["kind"] == "value"]
    out = evaluate_fields(values, field_context(st))
    assert not [r for r in out if r.get("error")], [r for r in out if r.get("error")][:3]
    text = {v["src"].strip(): r["text"] for v, r in zip(values, out)}
    assert text["max({plant.pos}) :.2f"] == "11.08" and text["max({drive.current}) :.1f"] == "60.0"
