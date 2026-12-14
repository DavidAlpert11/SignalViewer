"""EX: the model-against-its-flight example's layout (Help > Examples): both languages bind to the .mat and the .bin,
the report is filled, and what it says about the differences is what the data holds once the clocks are aligned."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "sim_vs_flight"))
FILES = ["sim_attitude_doublets.mat", "flight_attitude_doublets.bin"]


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_layout_and_report_fit_the_recordings(lang, suffix):
    from app.autoreport import prepare
    from app.store import Store
    from svcore import templates as tplm
    with open(os.path.join(EX, f"sim_vs_flight.template{suffix}.json"), encoding="utf-8") as f:
        tpl = json.load(f)
    with open(os.path.join(EX, f"sim_vs_flight_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    assert tpl["id"].endswith("-" + lang)
    st = Store()
    rids = [st.open_file(os.path.join(EX, f)).id for f in FILES]
    runs = st.list()
    e = tplm.expand(tpl, [tpl])
    bind = tplm.auto_bind(e, runs)
    assert [bind[s["id"]] for s in tpl["slots"]] == rids
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and len(res["tabs"]) == 4
    assert [len(p["signals"]) for p in res["tabs"][0]["plots"]] == [2, 2, 2]      # both runs in each plot: apart before the align
    _, items, problems = prepare(st, tpl["report"]["text"], rids, lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert {it["part"] for it in items if it["kind"] == "part"} == {"fidelity", "differences"}


def test_the_differences_after_the_alignment():
    """Unaligned the files share no time; aligned (-104.37 s), roll is where they part: the central region 4.5 - 36.9 s,
    the roll rate first at 30.8 s - the numbers the report states."""
    from app.reportparts import expand_all
    from app.store import Store
    st = Store()
    a, b = (st.open_file(os.path.join(EX, f)).id for f in FILES)

    def diff():
        items = [{"kind": "part", "part": "differences", "arg": "", "opts": [], "runs": [a, b]}]
        return expand_all(st, "⟦0⟧", items, "en")[0]
    before = diff()                                   # FI 8: apart, the files are never called "the same"
    assert "no common time" in before and "the same" not in before and "Align time with another file" in before
    st.get(b).run.time_offset = -104.37
    md = diff()
    assert "4.5 – 36.9 s" in md and "First to diverge: **RATE.R** at 30.8 s" in md
