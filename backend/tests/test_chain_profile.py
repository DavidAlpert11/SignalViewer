"""GN8b: the end-to-end chain judged by the platform's profile (the map's icons)"""
import os

from app.reportparts_chain import run_chain
from app.store import Store

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")


def _run(profile):
    st = Store()
    rid = st.open_file(EX).id
    return run_chain(st, rid, profile=profile)


def test_a_chosen_profile_sets_the_bounds_and_a_guess_only_suggests():
    guess, drone, ship = _run(None), _run("drone"), _run("ship")
    assert guess["profile"] == {"kind": "uav", "chosen": False} and guess["options"]["rollMax"] == 75     # the defaults stay
    assert "suggest" in guess["thresholdsWords"][0]
    assert drone["options"]["rollMax"] == 45 and drone["options"]["alphaMax"] == 90
    mix = next(e for e in drone["stages"]["mixer"]["elements"] if e["element"] == "type")
    assert mix["status"] == "doubt" and any(c == "mixKind" for c, _ in mix["why"])        # a V-tail is no drone's
    assert "end of the recording" not in [e["element"] for e in ship["stages"]["sixdof"]["elements"]]   # a ship does not fall
    assert "not asked of it" in ship["thresholdsWords"][0]


def test_the_panel_sends_the_map_icons_kind():
    """AF2: *End to end* sends the kind the map's objects were set to (frontend/src/mapProfile.ts) - the route judges by it"""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    rid = store.open_file(EX).id
    c = TestClient(app, base_url="http://127.0.0.1")
    j = c.post("/api/chain", json={"runId": rid, "lang": "en", "profile": "drone"}).json()
    assert j["profile"] == {"kind": "drone", "chosen": True} and j["options"]["rollMax"] == 45
    assert c.post("/api/chain", json={"runId": rid, "lang": "en"}).json()["profile"]["chosen"] is False


def test_a_document_says_the_profile_line_once():
    """RG5: every [[chain STAGE]] of one document read the same thresholds - the line is said once, after the first
    stage's own text (it was the first sentence, the folded gist, of every stage's section)"""
    from app.reportparts import expand_all
    st = Store()
    rid = st.open_file(EX).id
    parts = ("sixdof", "sensors", "navigation", "table")
    items = [{"kind": "part", "part": "chain", "arg": a, "opts": [], "runs": [rid]} for a in parts]
    out = expand_all(st, "\n\n".join("## %s\n\n⟦%d⟧" % (a, k) for k, a in enumerate(parts)), items, "en")[0]
    import re
    sections = re.split(r"(?m)^## ", out)[1:]
    assert ["names suggest" in s for s in sections] == [True, False, False, True]        # the table says it again: its own
    assert not sections[0].split("\n\n")[1].startswith("*The names suggest")


def test_a_delivered_file_holds_no_editing_hint():
    """Follow-up 16: the guessed profile's line said "write [[profile uav]] (or choose its icon on the map)" in an
    exported / command-line report - a delivered file (final) says what judged it, not how to change it in the editor;
    the preview keeps the hint. [[profile]] the same."""
    from app.reportparts import expand_all
    st = Store()
    rid = st.open_file(EX).id
    for final in (False, True):
        for lang in ("en", "he"):
            items = [{"kind": "part", "part": n, "arg": a, "opts": [], "runs": [rid]} for n, a in (("chain", "table"), ("profile", ""))]
            md = expand_all(st, "⟦0⟧\n\n⟦1⟧", items, lang, final=final)[0]
            assert ("[[profile" in md) == (not final), (final, lang)
    md = expand_all(st, "⟦0⟧", [{"kind": "part", "part": "chain", "arg": "table", "opts": [], "runs": [rid]}], "en", final=True)[0]
    assert "it was not chosen, so its limits for" in md
