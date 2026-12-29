"""FIN-1 C6: a note to a round and a star on a run: kept beside the rounds, in both reports, gone with their round; an old study has none."""
import json

import pytest
from test_trial_counts import study, web

from svcore import loop, study_check, study_merge, sweeps_common
from svcore import study as S


def _with(path, **said):
    d = json.loads(open(path).read())
    d.update(said)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f)
    return d


def test_they_are_kept_said_in_the_report_and_go_with_their_round(tmp_path):
    path = study(tmp_path)
    loop.run_round(S.load(path))
    assert "Note" not in sweeps_common.report_html(S.load(path), None, {})                       # no note: no column of them
    d = _with(path, round_notes={"1": "a first <look>"}, starred={"1": [3], "2": [9]})
    assert not [x for x in study_check.problems(d) if x[0].startswith(("round_notes", "starred"))]
    s = S.load(path)
    assert S.round_notes(s) == {1: "a first <look>"}
    html = sweeps_common.report_html(s, None, {})
    assert "<th>Note</th>" in html and "a first &lt;look&gt;" in html and "הערה" in sweeps_common.report_html(s, None, {}, "he")
    S.save(s)
    assert json.loads(open(path, encoding="utf-8").read())["starred"] == {"1": [3], "2": [9]}
    assert [r["n"] for r in loop.round_table(s, "sent", runs=[3])["rows"]] == [3] and loop.round_table(s, "sent")["total"] == 4
    S.forget_choices(s, 1)
    assert s.extra["starred"] == {"2": [9]} and "round_notes" not in s.extra
    S.forget_choices(s)
    assert "starred" not in s.extra


def test_a_note_written_while_the_round_ran_is_merged():
    base = {"round_notes": {"1": "a"}}
    out = study_merge.merge(base, {"round_notes": {"1": "a", "2": "mine"}}, {"round_notes": {"1": "theirs"}})
    assert (out[0] if isinstance(out, tuple) else out)["round_notes"] == {"1": "theirs", "2": "mine"}


@pytest.mark.parametrize("bad", [None, [], "x", {"a": "b", "1": 5, "2": " "}])
def test_something_else_there_is_no_note(tmp_path, bad):
    path = study(tmp_path)
    _with(path, round_notes=bad)
    assert S.round_notes(S.load(path)) == {}


def test_the_starred_runs_alone_by_the_page_s_own_call(tmp_path):
    path = study(tmp_path)
    loop.run_round(S.load(path))
    r = web.post("/api/sweeps/round", json={"study_path": path, "view": "sent", "offset": 0, "limit": 100, "only": "", "runs": [2, 3]})
    assert r.status_code == 200 and [x["n"] for x in r.json()["rows"]] == [2, 3] and r.json()["all"] == 4


def test_a_failed_round_sent_again_keeps_its_note_and_stars(tmp_path):
    path = study(tmp_path)
    good = (tmp_path / "prog.py").read_text()
    (tmp_path / "prog.py").write_text("import sys; sys.exit(3)\n")
    with pytest.raises(loop.L.LauncherError):
        loop.run_round(S.load(path))
    _with(path, round_notes={"1": "first check of the new motor"}, starred={"1": [2]}, not_counted=[1])
    (tmp_path / "prog.py").write_text(good)
    loop.run_round(S.load(path))
    s = S.load(path)
    assert [r.round for r in s.history] == [1] and all(p.state == "done" for p in s.history[0].proposals)
    assert S.round_notes(s) == {1: "first check of the new motor"} and s.extra["starred"] == {"1": [2]}
    loop.forget_last(s)                                                                          # its number goes to other runs
    assert "round_notes" not in s.extra and "starred" not in s.extra
