"""GEN round 5, C: two people read a fin that jammed as "limited - behind its command's steps for a moment ... delay 0.33 s" in the report's tables
and as "no fault" under the finding itself. What the one list accuses is said in its words, with its mark, everywhere."""
import os
import re
import sys

import pytest

from app.departures import front, kept
from app.reportparts import expand_all
from app.reportparts_chain import run_chain
from app.reportparts_health import checked
from app.run_line import line as run_line
from app.stage_cards import OFF, agree
from app.store import Store
from test_said_numbers import matrix  # noqa: F401

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
STEPS = "behind its command's steps|slower than its steps|follows its command"


def _open(path):
    s = Store()
    return s, s.open_file(path).id


def _part(s, rid, text, lang="en"):
    from app.autoreport import prepare
    body, items, _ = prepare(s, text, [rid], lang)
    return re.sub("[\u2066-\u2069]", "", expand_all(s, body, items, lang)[0])


@pytest.mark.parametrize("k", ["03", "05", "07", "08", "16"])
def test_what_the_list_accuses_is_never_a_step_nor_limited_nor_sound(matrix, k):  # noqa: F811
    s, rid = _open(matrix[k])
    raw = run_chain(s, rid, None, "en")
    d = kept(s, rid)
    off = {x["signals"][-1]: x for q in d["items"] for x in [q, *q["with"]] if x["kind"] in OFF}
    r = agree(raw, d)
    seen = 0
    for e in [e for st in r["stages"].values() for e in st.get("elements") or []]:
        ids = e.get("ids") or []
        if len(ids) == 2 and ids[1].split("/", 1)[1] in off and e.get("kind") not in ("units", "sweep", "pid") and "(achieved)" not in e["element"]:
            seen += 1
            assert e["status"] == "error" and not re.search(STEPS, e["text"]), e
            if off[ids[1].split("/", 1)[1]]["kind"] in ("stopped", "against", "lost"):
                assert e["numbers"]["delay"] is None and e["numbers"]["overshoot"] is None
    assert seen
    for stage in {x["stage"] for x in off.values()}:
        assert r["stages"][stage]["status"] == "error"
    text = _part(s, rid, "[[chain]]\n\n[[chain table]]")
    for n in off:
        bare = n.split(" [")[0]
        for ln in text.split("\n"):
            if ln.startswith("| ") and re.search(r"\| \*{0,2}%s\*{0,2} \|" % re.escape(bare), ln):
                assert not re.search(STEPS + "|limited|sound", ln), ln
    assert raw["stages"] and any(re.search(STEPS, e["text"]) for st in raw["stages"].values() for e in st.get("elements") or [])          # (the check's own words stay in its answer)


def test_nothing_that_stands_out_is_also_no_fault(matrix):  # noqa: F811
    s, rid = _open(matrix["05"])
    ln = run_line(s, rid)
    named = set(ln["list"]["named"])
    assert {"Fins.fin2 [deg]", "Guidance.acc_z [m/s^2]"} <= named
    assert not [x for x in ln["notes"] if x["signal"] in named]
    assert not [x for x in s.overview(rid)["notes"] if x.get("signal") == "Physics.yaw [deg]"], "a heading that passes north did not change its level"
    for f in checked(s, rid)["findings"]:                # one count: what is about a signal of the list is a detail of it
        if f["level"] == "warning" and f["code"] != "rule" and set(f["signals"]) & named:
            assert f.get("said"), f


def test_a_page_of_no_jumps_says_what_the_step_of_the_heading_is(matrix):  # noqa: F811
    s, rid = _open(matrix["05"])
    ok = front(s, rid, "en", run_chain(s, rid, None, "en"))["cards"]["sixdof"]["ok"]
    assert "no jumps" in ok and "is the heading passing north" in ok


def test_a_recording_that_ends_in_the_air_did_not_land(matrix):  # noqa: F811
    said = 0
    for k in ("01", "02", "12"):
        s, rid = _open(matrix[k])
        text = _part(s, rid, "[[moments | run]]")
        down = "Back on the ground" in text
        said += "leaving the ground" in text
        assert ("leaving the ground and coming back" in text) == down, text[:300]
    assert said


class _Page:
    """A report's page that only keeps what is drawn."""
    lang = "en"

    def __init__(self, s):
        self.store, self.lines = s, []

    def series(self, label, t, y):
        return (label, t, y)

    def plot(self, title, lines, rng=None, **_k):
        self.lines, self.rng = lines, rng


def test_the_level_line_is_drawn_only_where_something_crosses_it(matrix):  # noqa: F811
    import numpy as np
    from app.departures import departures
    from app.reportparts_gaps import draw
    n = 0
    for k in ("03", "06", "08", "16"):
        s, rid = _open(matrix[k])
        for q in [x for it in departures(s, rid)["items"] for x in [it, *it["with"]] if x.get("channel")]:
            p = _Page(s)
            assert draw(p, rid, q)
            sigs = [x["id"] for x in p.lines]
            level = next((x for x in sigs if "usual level" in x[0]), None)
            n += level is None
            assert level is None or np.nanmax(sigs[0][2]) > level[2][0], (k, q["id"])
    assert n                                             # (35 over a roll that is 6 off)


def test_a_late_receiver_is_drawn_beside_what_it_is_late_against(matrix):  # noqa: F811
    from app.departures import departures
    from app.reportparts_gaps import _late
    s, rid = _open(matrix["13"])
    q = next(x for x in departures(s, rid)["items"] if x["kind"] == "late")
    p = _Page(s)
    assert _late(p, rid, q)
    lines, rng = p.lines, p.rng
    assert [x["id"].split("/")[-1] for x in lines] in (["lat", "lat"], ["lon", "lon"]) and lines[0]["id"] != lines[1]["id"]
    assert 5 * q["lag"] < rng[1] - rng[0] < 20 * q["lag"]
