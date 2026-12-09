"""EX: "a report and its template" (Help > Examples): the two runs of one test mission, the layout and the written
report that open with them (the same text as the .md the command line reads), the requirements file beside the
reference run - and what the example's story rests on: the gust and the lost receiver are really in the second run."""
import json
import os

import pandas as pd
import pytest

from svcore.example_data import make_report_demo as mr

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "report_demo"))


def _runs():
    return pd.read_csv(os.path.join(EX, "mission_ref.csv")), pd.read_csv(os.path.join(EX, "mission_gust.csv"))


def test_the_gust_is_in_the_second_run_only():
    ref, gust = _runs()
    t = ref["time"].to_numpy()
    d = (gust["ctrl.roll [deg]"] - ref["ctrl.roll [deg]"]).abs().to_numpy()
    assert d[(t >= 140) & (t < 165)].max() > 8 and d[(t < 130) | (t > 190)].max() < 2      # the roll leaves its command in the gust
    assert (gust["gps.status"] == "LOST").sum() > 150 and (ref["gps.status"] == "LOST").sum() == 0
    lost = (t >= 150) & (t < 170)
    assert gust["gps.lat [deg]"][lost].isna().all()
    err = (gust["nav.lat [deg]"] - gust["sim.lat [deg]"]).abs().to_numpy() * 111_000
    assert err[(t >= 160) & (t < 172)].max() > 5 and (ref["nav.lat [deg]"] - ref["sim.lat [deg]"]).abs().max() * 111_000 < 3


def test_the_requirements_verdict():
    """The bank angle is the one requirement both runs break - by a little in the reference, by much more in the gust
    run (the ready report's [[requirements]] reads the same verdict)."""
    from app.checks import load_checks, run_checks
    from app.store import Store
    cks = json.load(open(os.path.join(EX, "mission_ref.checks.json"), encoding="utf-8"))
    assert cks == mr.CHECKS and len(cks["checks"]) == 5
    st = Store()
    out = []
    for n in mr.FILES:
        path = os.path.join(EX, n)
        res = run_checks(path, load_checks(os.path.join(EX, "mission_ref.checks.json")), st, st.open_file(path).id)["results"]
        out.append({r["name"]: r["status"] for r in res})
    bank = "Bank angle at most 25 deg"
    for o in out:
        assert [k for k, v in o.items() if v == "fail"] == [bank] and sum(v == "pass" for v in o.values()) == 4
    ref, gust = _runs()
    over = [float(df["ctrl.roll [deg]"].abs().max()) - 25 for df in (ref, gust)]
    assert 0 < over[0] < 3 and over[1] > 8


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_template_and_report_fit_the_recordings(lang, suffix):
    """The layout opens every plot and object on the example's two files, and every part of the written report is
    filled - none left with an error."""
    from app.autoreport import prepare
    from app.store import Store
    from svcore import templates as tplm
    with open(os.path.join(EX, f"mission.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"mission_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    assert tpl["id"] == f"report-demo-{lang}"
    st = Store()
    rids = [st.open_file(os.path.join(EX, n)).id for n in mr.FILES]
    runs = st.list()
    bind = tplm.auto_bind(tplm.expand(tpl, [tpl]), runs)
    assert [bind[s["id"]] for s in tpl["slots"]] == rids                 # each slot its own file
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and len(res["tabs"]) == 4
    geo = res["tabs"][1]["plots"][0]
    assert geo["mode"] == "geo" and len(geo["objects"]) == 3
    assert res["tabs"][0]["sharedStates"] and len(res["tabs"][0]["plots"]) == 3
    _, items, problems = prepare(st, tpl["report"]["text"], rids, lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    parts = {it["part"] for it in items if it["kind"] == "part"}
    assert {"toc", "summary", "requirements", "overview", "health", "states", "trajectory", "moments", "tracking", "navigation",
            "differences"} <= parts


def test_the_two_languages_say_the_same_things():
    en, he = mr.template("en"), mr.template("he")
    strip = lambda t: [[(p["mode"] if "mode" in p else "time", len(p["signals"]), len(p.get("objects", []))) for p in tab["plots"]] for tab in t["tabs"]]
    assert strip(en) == strip(he) and en["slots"][0]["file"] == he["slots"][0]["file"]
    assert [s for s in mr.REPORT["en"].splitlines() if s.startswith("[[")] == [s for s in mr.REPORT["he"].splitlines() if s.startswith("[[")]
    assert "~" not in mr.REPORT["he"]
