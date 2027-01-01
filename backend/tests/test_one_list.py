"""GEN (owner, 2026-12-25): one recording was said to have "12 findings", "7 findings", "5 errors" and "Nothing stands out" on one
screen. There is one list of what stands out (app/departures.py); every place that counts or marks reads it. Over the whole matrix
of recordings (tools/recordings/make.py): the page's list (with the chain's check and without it) and the report say one number."""
import os
import re
import sys

import pytest

from app.departures import departures, front, listed
from app.reportparts import _chain_files, expand_all
from app.reportparts_chain import run_chain
from app.run_line import line
from app.store import Store

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
import make  # noqa: E402

NAMES = ("01_", "02_", "03_", "04_", "05_", "06_", "07_", "08_", "09_", "10_", "11_", "12_", "13_", "14_", "15_", "16_")
SOME = NAMES if os.environ.get("SV_ALL") else ("02_", "05_", "07_", "12_", "15_", "16_")        # (the whole matrix: SV_ALL=1, six minutes)


@pytest.fixture(scope="module")
def matrix(matrix_folder):
    d = matrix_folder
    return {n: next(str(p) for p in sorted(d.rglob("%s*" % n)) if p.is_file()) for n in NAMES}


@pytest.mark.parametrize("name", SOME)
def test_every_count_is_the_lists(matrix, name):
    s = Store()
    rid = s.open_file(matrix[name]).id
    ln = line(s, rid)
    got = ln["list"]
    chain = run_chain(s, rid, None, "en") if _chain_files(s, [rid]) else None
    f = front(s, rid, "en", chain)
    assert ln["n"] == got["n"] == len(got["items"]) == f["list"]["n"], (ln["n"], got["n"], f["list"]["n"])
    assert [q["id"] for q in got["items"]] == [q["id"] for q in f["list"]["items"]] and got["flags"] == f["list"]["flags"]
    assert bool(ln["short"]) == bool(got["n"]) and ("Nothing stands out" in f["short"]) == (not got["n"])      # said and counted together
    # a mark is an item's, or a short event's with a name of its own: a healthy run has no item's mark
    flags = s.overview(rid)["flags"]
    assert set(got["flags"]) <= set(range(len(flags))) and (got["n"] or not got["flags"])
    assert (got["n"] == 0) == (name == "02_")                   # the healthy one
    if name == "14_":                                           # a height that left with nothing to judge it by: a fact, no verdict
        assert got["items"][0]["id"] == "left:up:est" and "stayed there" in got["items"][0]["text"] and "The height of" not in f["note"]
    if name in ("02_", "04_", "12_", "15_"):                                         # the report's table counts the same
        md = expand_all(s, "⟦0⟧", [{"kind": "part", "part": "gaps", "arg": "", "opts": [], "runs": [rid]}], "en")[0]
        k = re.search(r"- (\d+) departures", md)
        assert (int(k.group(1)) if k else 1 if "departure" in md and got["n"] == 1 else 0) == got["n"], md[:300]


def test_one_that_kept_coming_is_marked_each_time():
    """Motor3 at its limit and Roll away after it, three times: the line says three, one item, three places - none called a short event"""
    s = Store()
    rid = s.open_file(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "investigate", "heavy_payload.csv")).id
    got = listed(s, rid, departures(s, rid))
    assert got["n"] == 1 and len(got["items"][0]["spans"]) == 3, got
    assert got["flags"] == list(range(len(s.overview(rid)["flags"]))), got        # every flag of the file is of it, each of the three times
    assert "Vibe_Z" in got["items"][0]["also"], got                              # what shook each time is said with it, no item of its own


def test_what_led_is_said_first_and_each_signal_once():
    """The gust came first each time, then the motor at its limit - and the motor's level is no second thing beside its limit; what the
    sentence speaks of is not "one more finding" after it."""
    from app.run_line import line
    s = Store()
    a = line(s, s.open_file(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "investigate", "heavy_payload.csv")).id)
    said = (a["head"] + " " + a["brief"]).replace("\u2068", "").replace("\u2069", "")
    assert said.startswith("Wind out of its usual level, and 0.16 s after it Motor3 at its limit - 3 of 3 times."), said
    assert said.count("Motor3") == 1 and "Then Roll away from its command, 3 times" in said and "finding" not in said, said


def test_the_navigation_leads_the_line_only_where_it_leads_the_list():
    s = Store()
    rid = s.open_file(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")).id
    ln = line(s, rid)
    assert ln["list"]["items"][0]["id"].startswith("wp:") and "Waypoint 3" in ln["short"], ln["short"]


def test_what_can_be_out_is_read_once_for_one_line(monkeypatch):
    """One line asked five times for every channel, and twice what foretells each gap of every signal."""
    from app import run_gaps
    from app.run_line import line
    asked = []
    for name in ("_channels", "_largest"):
        own = getattr(run_gaps, name)
        monkeypatch.setattr(run_gaps, name, lambda *a, _own=own, _n=name: asked.append(_n) or _own(*a))
    s = Store()
    rid = s.open_file(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "investigate", "heavy_payload.csv")).id
    first = line(s, rid)
    assert sorted(asked) == ["_channels", "_largest"] and line(s, rid) == first
    a, b = run_gaps.channels(s, rid)[1], run_gaps.channels(s, rid)[1]
    a[0]["id"] = "changed"
    assert b[0]["id"] != "changed" and run_gaps.channels(s, rid)[1][0]["id"] != "changed"
