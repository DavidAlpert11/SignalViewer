"""The *find what went wrong* example (Help > Examples): three runs of one quadcopter mission with a known answer, its
layout (tabs, two conditions) and its written report."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore.example_data import make_investigation_demo as mi  # noqa: E402

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "investigate"))


def _open_all():
    from app.store import Store
    st = Store()
    return st, [st.open_file(os.path.join(EX, f)).id for f in mi.FILES]


def test_the_story_is_in_the_data():
    """The heavy run's roll leaves its command at the three gusts, with motor 3 at its limit; the light run and the
    fix (the same payload, larger propellers) hold - the two conditions count 3 / 0 / 0; the chain's order holds."""
    st, rids = _open_all()
    for text in ("abs({Roll} - {DesRoll}) > 5", "{Motor3} > 1990"):
        res = st.evaluate_condition(text, "", 0.0, 0.0, rids)
        assert [res[r]["count"] for r in rids] == [3, 0, 0], text
    sig = {n: st.signal(f"{rids[0]}/{n}") for n in ("Wind", "Vibe_Z", "Motor3", "Roll", "DesRoll")}
    t = sig["Wind"][0]
    first = {}
    for n, thr in (("Wind", 6.0), ("Vibe_Z", 2.0), ("Motor3", 1995.0)):
        y = np.asarray(sig[n][1])
        first[n] = float(t[np.argmax((t > 30) & (y > thr))])
    err = np.abs(np.asarray(sig["Roll"][1]) - np.asarray(sig["DesRoll"][1]))
    first["Roll"] = float(t[np.argmax((t > 30) & (err > 5))])
    assert 37.5 < first["Wind"] < first["Vibe_Z"] < first["Motor3"] < first["Roll"] < 39.5, first
    props = st.signal(f"{rids[2]}/Motor3")[1]
    assert 1900 < float(np.max(props)) < 1990                        # the fix: close, not at the limit


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_layout_and_report_fit_the_runs(lang, suffix):
    """Every plot of the layout finds its signals in its own file, the conditions come with it, and every value and
    part of the report (the .md the command line reads: the same text without the app's investigation part) is filled."""
    from app.autoreport import prepare
    from app.reportdoc import field_context
    from svcore import templates as tplm
    from svcore.docfields import evaluate_fields
    with open(os.path.join(EX, f"investigate.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"investigate_report{suffix}.md"), encoding="utf-8") as f:
        md = f.read()
    assert tpl["id"].endswith("-" + lang) and "[[investigation]]" in tpl["report"]["text"] and "[[investigation]]" not in md
    assert tpl["report"]["text"] == mi.report(lang, app=True) and md == mi.report(lang, app=False)
    assert [c["text"] for c in tpl["conditions"]] == ["abs({Roll} - {DesRoll}) > 5", "{Motor3} > 1990"]
    st, rids = _open_all()
    runs = st.list()
    e = tplm.expand(tpl, [tpl])
    bind = tplm.auto_bind(e, runs)
    assert [bind[s["id"]] for s in tpl["slots"]] == rids
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and len(res["tabs"]) == 3
    assert [len(t["plots"]) for t in res["tabs"]] == [3, 4, 4] and res["tabs"][0]["sharedStates"]
    assert len(res["tabs"][0]["plots"][0]["signals"]) == 4             # three runs' roll and the command
    _, items, problems = prepare(st, md, rids, lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert {it["part"] for it in items if it["kind"] == "part"} == {"toc", "tracking", "differences", "runs"}
    assert all(it.get("plots") and it["plots"][0]["range"] == [36.0, 42.0] for it in items if it["kind"] == "plots")
    values = [it for it in items if it["kind"] == "value"]
    out = evaluate_fields(values, field_context(st))
    assert not [r for r in out if r.get("error")], [r for r in out if r.get("error")][:3]
    text = {v["src"].strip(): r["text"] for v, r in zip(values, out)}
    assert text["max({heavy_payload.csv:Motor3}) :.0f"] == "2000"
    assert float(text["absmax({heavy_payload.csv:Roll} - {heavy_payload.csv:DesRoll}) :.1f"]) > 10
    assert float(text["absmax({light_payload.csv:Roll} - {light_payload.csv:DesRoll}) :.1f"]) < 3
    assert 1 < float(text["integral({heavy_payload.csv:Motor3} > 1990) :.1f"]) < 4


def test_a_value_of_one_file_among_several():
    """{file:name} in a report's value reads that file's signal, as the app writes it and [[plot]] reads it (the
    command line read the first file's, whatever the file)."""
    from app.autoreport import prepare
    from app.reportdoc import field_context
    from svcore.docfields import evaluate_fields
    st, rids = _open_all()
    _, items, problems = prepare(st, "{{ max({light_payload.csv:Motor3}) :.0f }} {{ max(Motor3) :.0f }}", rids, "en")
    assert problems == []
    out = evaluate_fields([it for it in items if it["kind"] == "value"], field_context(st))
    assert [r["text"] for r in out] == ["1885", "2000"]
