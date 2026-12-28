"""What the screens say of the rounds after *Continue: the best of those that came back*, a scenario value added, a rename undone (a third signer, 2026-12-25)."""
import json

import pytest
from study_clock import no_waiting  # noqa: F401
from test_buttons_send import _edit, _study

from svcore import counted, loop, study_edit, sweeps_common, whole
from svcore import launcher as L
from svcore import study as S
from app.boss_file import words
from svcore.sweep.boss_page import Words, _tried
from svcore.sweep.evaluate import answer, prepare
from svcore.sweep.from_study import conclusion_of_study, question_of_table
from svcore.sweep.strip import _each, strip


def _raw(path):
    with open(path) as f:
        return json.load(f)


def _strip(path):
    table, q = question_of_table(S.load(path))
    p = prepare(table, q)
    a = answer(p, q)
    return strip(table, p, a, q, _each(table, q, p.counting)), a


def test_the_count_of_results_after_going_on_without_some(tmp_path):
    """9: "42 of 46 have their result": the 6 that had failed and were gone on without were counted as results."""
    path = _study(tmp_path)
    loop.run_round(S.load(path))
    _edit(path, gone_on_without=[1])
    loop.run_round(S.load(path), manual={"sets": [{"feed": 2}, {"feed": 6}]})
    r = sweeps_common.computed_on(sweeps_common.load_tables(S.load(path)))
    on, w = r["computed_on"], next(w for w in r["warnings"] if w["code"] == "runs_missing")
    assert (on["sent"], on["back"], on["have"]) == (10, 6, 6) and (w["rounds"], w["again"]) == ([2], 2)


@pytest.fixture
def at_a_new_wind(tmp_path):
    """1, 2 and 3 ran at wind 2 and 6; 5 failed; then wind 9 was added, and only the best ran there."""
    path = _study(tmp_path, "1, 2, 3, 5")
    loop.run_round(S.load(path))
    d = _raw(path)
    d["start"]["scenarios"]["T1"]["wind"] = [2, 6, 9]
    _edit(path, start=d["start"], gone_on_without=[1])
    loop.run_round(S.load(path), manual={"missing": [{"feed": 3}]})
    return path


def test_never_sent_somewhere_is_said_beside_all_tried(at_a_new_wind):
    """10, 11: "Nothing is left to run", "All 28 combinations tried" with 6 never sent at wind 8; "22 of 35 were also run at wind 8" when 5 were."""
    s = S.load(at_a_new_wind)
    w = next(w for w in sweeps_common.rank(s)["warnings"] if w["code"] == "never_sent")
    assert (w["completed"], w["combinations"]) == (1, 2)                                 # (1 and 2: 5 never worked, and was gone on without)
    c = conclusion_of_study(s)
    assert c["tried"]["short"]["text"] == "2 of them did not run at wind 9."
    assert "2 of them did not run at \u2068wind 9\u2069." in _tried(Words(words("en"), "en"), c)
    _t, a = _strip(at_a_new_wind)
    assert next(x for x in a["warnings"] if x["code"] == "never_sent")["completed"] == 1
    assert whole.short_said(s)["text"] == c["tried"]["short"]["text"]


def test_the_stars_number_on_its_chip_is_the_stars(at_a_new_wind):
    """16: "Round 3 ★ 7.65" beside ★ 7.4: the round had only completed it."""
    r, a = _strip(at_a_new_wind)
    star = next(c for c in r["chips"] if c["star"])
    c = conclusion_of_study(S.load(at_a_new_wind))
    assert star["round"] == 2 and star["best"]["goal"] == c["best"]["goal"] and star["best"]["values"] == c["best"]["values"]


def test_a_rename_undone_is_not_another_goal(tmp_path):
    """12: "The goal changed: everything was ranked again", after Undo of a rename."""
    path = _study(tmp_path, "1, 2, 3")
    loop.run_round(S.load(path))
    before = _raw(path)
    with open(path, "w") as f:
        json.dump(study_edit.rename_column(before, "spill", "spilled mass [kg]"), f)
    loop.run_round(S.load(path), manual={"sets": [{"feed": 4}]})
    now = S.load(path)
    assert loop.goal_since(now, loop.points(now)) == (None, None)
    _edit(path, tables=before["tables"])                                                  # Undo
    s = S.load(path)
    assert loop.goal_since(s, loop.points(s)) == (None, None)
    _edit(path, tables=[{**before["tables"][0], "constraints": ["spill <= 9"]}])          # ... and a goal that did change is told
    s = S.load(path)
    assert loop.goal_since(s, loop.points(s))[0] == 2


def test_a_weighted_goal_is_its_shares_not_how_it_is_written():
    a = "T1: min 0.75*((miss)-1.5)/7.854389000000001 | miss<=30 ## T1: over=worst weights=[[\"miss\", \"min\", 0.75]]".replace(" ## ", loop.GOAL_MORE)
    b = a.replace("((miss)-1.5)/7.854389000000001", "(miss-1.5)/7.854389")
    assert loop.goal_same(a, b) and not loop.goal_same(a, b.replace("0.75]]", "0.5]]")) and not loop.goal_same(a, b.replace("<=30", "<=20"))


def test_a_written_round_says_it_is_written(tmp_path):
    """15: "Round 1 - sent", "as it was sent" of a round nobody sent."""
    path = _study(tmp_path)
    loop.write_next(S.load(path))
    s = S.load(path)
    assert loop._sent_table(s, 0, 50, "")["written"] is True and counted.written(s)
    L.submit(s, 1, wait=True)
    assert loop._sent_table(S.load(path), 0, 50, "")["written"] is False
