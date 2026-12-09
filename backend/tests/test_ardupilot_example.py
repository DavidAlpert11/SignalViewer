"""The ArduPilot example (Help > Examples > a flight log, start to finish): its two layouts and written report fit the
log, and the story the log holds - modes, a mission, one vibration burst - is in the data."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore.example_data import make_example_bin as mk  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples"))
EX = os.path.join(ROOT, "ardupilot")
BIN = os.path.join(ROOT, "copter_flight.bin")


def test_the_log_holds_the_story():
    """Six modes in the order of the flight, a track that leaves home and returns, and ONE vibration burst mid-leg that
    the health check marks (and nothing else of the health is wrong)."""
    from app.store import Store
    st = Store()
    lr = st.open_file(BIN)
    r = lr.run
    t, mode = st.signal(f"{lr.id}/MODE.Mode")
    labels = r.signals["MODE.Mode"].labels
    assert [labels[int(m)] for m in mode] == ["STABILIZE", "ALT_HOLD", "LOITER", "AUTO", "RTL", "LAND"]
    tv, vz = st.signal(f"{lr.id}/VIBE[0].VibeZ [m/s/s]")
    assert vz.max() > 30 and mk.VIB[0] < tv[np.argmax(vz)] < mk.VIB[1]
    assert np.all(vz[(tv < mk.VIB[0] - 1) | (tv > mk.VIB[1] + 1)] < 30)                 # outside the burst the copter is smooth
    _, clip = st.signal(f"{lr.id}/VIBE[0].Clip")
    assert clip.max() > 10
    _, alt = st.signal(f"{lr.id}/CTUN.Alt [m]")
    assert 39 < alt.max() < 42 and alt[-1] < 1                                            # up to 40 m, down again


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_template_and_report_fit_the_log(lang, suffix):
    """The layout opens every plot and the copter object on the log with nothing missing, and every part and value of the
    written report (the same text as the .md the command line reads) is filled."""
    from app.autoreport import prepare
    from app.reportdoc import field_context
    from app.store import Store
    from svcore import templates as tplm
    from svcore.docfields import evaluate_fields
    with open(os.path.join(EX, f"flight.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"flight_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    assert tpl["id"] == f"ardupilot-flight-{lang}"
    st = Store()
    rid = st.open_file(BIN).id
    runs = st.list()
    e = tplm.expand(tpl, [tpl])
    bind = tplm.auto_bind(e, runs)
    assert bind["log"] == rid
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and len(res["tabs"]) == 4
    assert [len(t["plots"]) for t in res["tabs"]] == [4, 1, 4, 4]
    assert [p["mode"] for p in (res["tabs"][0]["plots"][0], res["tabs"][1]["plots"][0], res["tabs"][2]["plots"][0])] == ["geo", "3d", "att"]
    for tab in res["tabs"][:3]:
        obj = tab["plots"][0]["objects"][0]
        assert obj["kind"] == "drone" and obj["trackColor"] == "state" and obj["colorSig"].endswith("MODE.Mode") and obj["roll"] and obj["alt"]
    assert all(t["sharedStates"] for t in (res["tabs"][0], res["tabs"][2], res["tabs"][3]))
    _, items, problems = prepare(st, tpl["report"]["text"], [rid], lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert {it["part"] for it in items if it["kind"] == "part"} == {"toc", "summary", "trajectory", "states", "tracking", "health"}
    values = [it for it in items if it["kind"] == "value"]
    out = evaluate_fields(values, field_context(st))
    assert not [r for r in out if r.get("error")], [r for r in out if r.get("error")][:3]
    text = {v["src"].strip(): r["text"] for v, r in zip(values, out)}
    assert text["max({CTUN.Alt [m]}) :.1f"] == "40.5" and text["max({VIBE[0].Clip}) :.0f"] == "21"
