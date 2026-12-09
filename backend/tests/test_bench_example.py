"""The test-bench example (Help > Examples > a pump on a test bench): run 08's requirements, its two layouts and its
written report, and the story the data holds - one worn impeller, seen in four signals."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore.example_data import make_bench_example as mb  # noqa: E402

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "bench"))
RUN = os.path.join(EX, "pump_run_08.parquet")


def test_the_verdict_and_the_planted_cause():
    """Two requirements fail (the flow, the motor temperature), three pass - and they fail late, after the wear starts
    at 330 s; the wear shows as less flow, more current, more vibration and a worse efficiency at the same speed."""
    from app.checks import load_checks, run_checks
    out = run_checks(RUN, load_checks(os.path.join(EX, "pump_run_08.checks.json")))
    res = {r["name"]: r for r in out["results"]}
    assert {k: v["status"] for k, v in res.items()} == {
        "Speed 2850 - 2950 rpm while steady": "pass", "Flow at least 115 l/min while steady": "fail", "Pressure below 25 bar": "pass",
        "Motor temperature below 85 °C": "fail", "Vibration below 0.7 g": "pass"}
    assert mb.WEAR_FROM < res["Flow at least 115 l/min while steady"]["first"] < res["Motor temperature below 85 °C"]["first"] < 560
    from app.store import Store
    st = Store()
    lr = st.open_file(RUN)
    r = lr.run

    def series(name):
        return st.signal(f"{lr.id}/" + next(n for n in r.signals if n.startswith(name)))

    def mean(name, a, b):
        t, y = series(name)
        return float(np.mean(y[(t >= a) & (t < b)]))

    def eff(a, b):
        return mean("Flow", a, b) * mean("Pressure", a, b) / 600 / (mean("Voltage", a, b) * mean("Current", a, b) / 1000) * 100
    assert mean("Flow", 520, 560) < 0.92 * mean("Flow", 100, 300)
    assert mean("Current", 520, 560) > 1.08 * mean("Current", 100, 300) and mean("Vibration", 520, 560) > 1.35 * mean("Vibration", 100, 300)
    assert abs(mean("RPM", 520, 560) - mean("RPM", 100, 300)) < 5                 # the speed does not move: the cause is the pump
    assert eff(100, 300) - eff(520, 560) > 8
    t, p = series("Pressure")
    assert 20 < p.max() < 25 and 411.9 < t[np.argmax(p)] < 412.2                  # the water-hammer spike: inside its limit
    assert np.max(np.diff(np.asarray(r.time, float))) > 1.9                       # the 2 s gap


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_template_and_report_fit_the_recording(lang, suffix):
    """The layout opens every plot on the recording with nothing missing, and every part and value of the written
    report (the same text as the .md the command line reads) is filled."""
    from app.autoreport import prepare
    from app.reportdoc import field_context
    from app.store import Store
    from svcore import templates as tplm
    from svcore.docfields import evaluate_fields
    with open(os.path.join(EX, f"pump_run_08.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"pump_run_08_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    assert tpl["id"] == f"bench-run-{lang}"
    st = Store()
    rid = st.open_file(RUN).id
    runs = st.list()
    e = tplm.expand(tpl, [tpl])
    bind = tplm.auto_bind(e, runs)
    assert bind["run"] == rid
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and len(res["tabs"]) == 3
    assert [len(t["plots"]) for t in res["tabs"]] == [4, 3, 2] and res["tabs"][0]["sharedStates"]
    _, items, problems = prepare(st, tpl["report"]["text"], [rid], lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert {it["part"] for it in items if it["kind"] == "part"} == {"summary", "requirements", "states", "moments", "tracking", "overview"}
    values = [it for it in items if it["kind"] == "value"]
    out = evaluate_fields(values, field_context(st))
    assert not [r for r in out if r.get("error")], [r for r in out if r.get("error")][:3]
    text = {v["src"].strip(): r["text"] for v, r in zip(values, out)}
    assert text["mean(Flow, 100, 300) :.1f"] == "121.8" and float(text["mean(Flow, 520, 560) :.1f"]) < 112
