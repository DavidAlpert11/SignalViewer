"""D1 (the agreed rules): values changed since the last round are what the next one runs, and it says so; the usual way is
one choice away. And what the Run screen shows of a round: its new values, the runs of each set, its commands in the CSV."""
import csv
import glob
import io
import json
import os

import pandas as pd
import pytest
from study_clock import no_waiting, time  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from test_launcher_by_number import _case
from test_round_edit import _edit, _sent, _values, _with


def _params(s):
    return {n: p.extra["text"] for n, p in s.search.params.items()}


def _type(s, name, text):
    return _edit(s, lambda d: d["search"]["params"].__setitem__(name, {"text": text}))


@pytest.mark.parametrize("strategy", ["near", "pool", "genetic"])
def test_changed_values_are_the_next_round(tmp_path, strategy):
    s = _case(tmp_path, "bin_xml")
    s = _edit(s, lambda d: d.setdefault("next", {}).update(strategy=strategy))
    loop.run_round(s)
    s = S.load(s.path)
    was = _params(s)
    assert s.history[0].extra["typed"] == was
    assert loop.round_table(s)["typed"] is None                                     # nothing was typed: chosen as always
    s = _type(s, "azimuth", "333, 334")
    t = loop.round_table(s)
    assert t["typed"] == {"on": True, "changed": [{"column": "azimuth", "was": was["azimuth"], "now": "333, 334"}]}
    assert {r["values"]["azimuth"] for r in t["rows"]} == {333, 334} and t["new_values"] == {"azimuth": {"values": [333, 334], "count": 2}}
    loop.run_round(s, shown=t["proposal"])
    assert _sent(s, 2) == _values(t["rows"]) and len(_sent(s, 2)) == t["counts"]["runs"]
    s = S.load(s.path)
    assert s.history[1].extra["strategy"] == "typed" and loop.round_table(s)["typed"] is None       # once


def test_the_usual_way_is_one_choice_away(tmp_path):
    s = _case(tmp_path, "bin_xml")
    loop.run_round(s)
    s = _type(S.load(s.path), "azimuth", "80:5:170")
    assert loop.round_table(s)["typed"]["on"]
    s = _edit(s, lambda d: d.setdefault("next", {}).update(not_typed={"round": 1, "values": {n: p["text"] for n, p in d["search"]["params"].items()}}))
    t = loop.round_table(s)
    assert t["typed"]["on"] is False and t["typed"]["changed"][0]["column"] == "azimuth"
    assert loop.round_table(_type(s, "azimuth", "80:5:175"))["typed"]["on"]          # typed after the choice: it wins again
    s = _type(s, "azimuth", "80:5:170")
    loop.run_round(s, shown=t["proposal"])
    s = S.load(s.path)
    assert s.history[1].extra["strategy"] == loop.next_settings(s)["strategy"] and "not_typed" not in s.next.extra


def test_the_same_values_written_otherwise_and_fewer_values_are_no_new_round_of_mine(tmp_path):
    s = _type(_case(tmp_path, "bin_xml"), "azimuth", "90:10:110")
    loop.run_round(s)
    s = _type(S.load(s.path), "azimuth", "90, 100, 110")
    assert loop.round_table(s)["typed"] is None
    assert loop.round_table(_type(s, "azimuth", "90, 100"))["typed"] is None


def test_a_round_that_failed_is_made_again_of_the_values_typed_since(tmp_path):
    s = _case(tmp_path, "bin_xml")
    good = list(s.launcher.submit)
    s = _edit(s, lambda d: d["launcher"]["submit"].__setitem__(1, "nothere.py"))
    with pytest.raises(L.LauncherError):
        loop.run_round(s)

    def fix(d):
        d["launcher"]["submit"] = good
        d["search"]["params"]["azimuth"] = {"text": "121, 122"}
    s = _edit(s, fix)
    t = loop.round_table(s)
    assert t["round"] == 1 and {r["values"]["azimuth"] for r in t["rows"]} <= {121, 122}
    loop.run_round(s, shown=t["proposal"])
    assert len(S.load(s.path).history) == 1 and _sent(s, 1) == _values(t["rows"])


def test_the_runs_of_a_set_go_together(tmp_path):
    """D3: each set's runs, by number - also when one of them was changed by hand, or is on another page."""
    s = _case(tmp_path, "bin_xml")                                                # 4 sets x 2 winds
    t = loop.round_table(s, limit=3)
    assert t["set_runs"] == [[1, 2], [3, 4]]
    s = _with(s, t, set={"1": {"azimuth": 77}}, add=[{"values": {"azimuth": 1, "distance": 2, "wind": 0}}])
    assert loop.round_table(s)["set_runs"] == [[1, 2], [3, 4], [5, 6], [7, 8], [9]]


def test_the_csv_holds_the_whole_command_and_is_read_back(tmp_path):
    s = _case(tmp_path, "bin_xml")
    text = loop.round_file(s)
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 8 and rows[2]["run"] == "3"
    assert rows[2]["command"] == loop.command_preview(s, view="next", n=3)["runs"][0]["command_text"]
    assert set(loop.round_file(s, text)) == {"round", "proposal"}                  # the same runs: no change
    changed = loop.round_file(s, text.replace(rows[0]["command"], "anything"))
    assert set(changed) == {"round", "proposal"}
    json.dumps(changed)


@pytest.mark.parametrize("goal", [True, False])
def test_missing_runs_are_said_with_the_progress(tmp_path, goal):
    """C1: the progress carries what the best was computed on - before there is a goal too."""
    s = _case(tmp_path, "bin_xml")
    if not goal:
        s = _edit(s, lambda d: d["tables"][0].update(objective={"expr": "", "sense": "min"}, constraints=[]))
    loop.run_round(s)
    s = S.load(s.path)
    p = loop.progress(s)
    assert p["computed_on"]["back"] == p["computed_on"]["sent"] == 8 and not p["warnings"]
    # (a result once read is kept, also when its file is deleted: the run is made one that never came - no file, and in no table)
    os.remove(sorted(glob.glob(os.path.join(s.folder, "stat", "round_1", "stat_*.csv")))[0])
    for f in glob.glob(os.path.join(s.folder, "next", "**", "collected_*.csv"), recursive=True):
        os.remove(f)
    with open(s.path, encoding="utf-8") as f:
        d = json.load(f)
    for p in d["history"][0]["proposals"]:
        p["state"] = "submitted"
    with open(s.path, "w", encoding="utf-8") as f:
        json.dump(d, f)
    L.merge(S.load(s.path), 1)
    p = loop.progress(S.load(s.path))
    assert [(w["code"], w["back"], w["sent"]) for w in p["warnings"]] == [("runs_missing", 7, 8)]


def test_what_is_new_in_each_row_and_how_the_round_is_chosen(tmp_path):
    s = _type(_case(tmp_path, "bin_xml"), "azimuth", "90, 100, 110")
    t = loop.round_table(s)
    assert t["start"] and t["way"] == "start" and "fresh" not in t["rows"][0]
    loop.run_round(s)
    s = _type(S.load(s.path), "azimuth", "80, 90, 95, 100, 110, 120")
    t = loop.round_table(s)
    said = {r["values"]["azimuth"]: r["fresh"].get("azimuth") for r in t["rows"]}
    assert not t["start"] and t["way"] == "typed" and said[80] == "below" and said[95] == "between" and said[120] == "above"


def test_a_round_only_written_did_not_run(tmp_path):
    """U7: "Ki 1.438 between two that ran" when 1.436 was written into a round nobody sent."""
    s = _type(_case(tmp_path, "bin_xml"), "azimuth", "90, 100")
    loop.run_round(s)
    s = _type(S.load(s.path), "azimuth", "80, 90, 100, 130")
    loop.write_next(s)                                                                # round 2: 80 and 130 are written, nothing runs
    s = S.load(s.path)
    assert {p.state for p in s.history[-1].proposals} == {"pending"}
    s = _type(s, "azimuth", "80, 90, 100, 120, 130")
    said = {r["values"]["azimuth"]: r["fresh"].get("azimuth") for r in loop.round_table(s)["rows"]}
    assert said[120] == "above" and said.get(130, "above") == "above", said


def test_a_round_sent_by_hand_has_its_point_and_the_goal_it_was_judged_by(tmp_path):
    """U7: round 2 run by *Run the written files* had no best, and "the goal changed here" stood at round 1."""
    from svcore.sweep import strip
    s = _type(_case(tmp_path, "bin_xml"), "azimuth", "90, 100")
    loop.run_round(s)
    s = _type(S.load(s.path), "azimuth", "80, 90, 100")
    loop.write_next(s)
    s = S.load(s.path)
    loop.send(s, lambda: L.submit(s, wait=False))
    for _ in range(600):
        if not loop.progress(S.load(s.path))["running"]:
            break
        time.sleep(.1)
    s = S.load(s.path)
    pts = loop.points(s)
    assert [p["round"] for p in pts] == [1, 2] and pts[1]["best"] is not None and pts[1]["runs"] > pts[0]["runs"]
    assert all(q.state == "done" for q in s.history[1].proposals)
    s = _edit(s, lambda d: d["tables"][0].update(constraints=[*d["tables"][0]["constraints"], "azimuth <= 95"], aggregate="mean"))
    loop.run_round(s)
    s = S.load(s.path)
    said = strip.rounds_said(s, s.tables[0].id, loop.points(s))
    assert not (said[2]["changed"] or {}).get("goal")
    g = said[3]["changed"]["goal"]
    assert "##" not in str(g) and [x for x in g["now"]["limits"] if x not in g["was"]["limits"]] == ["azimuth<=95"] and (g["was"]["over"], g["now"]["over"]) == ("worst", "mean")


def test_a_round_sent_again_counts_its_combinations_not_its_runs(tmp_path):
    s = _case(tmp_path, "bin_xml")
    first = loop.round_table(s)["counts"]
    loop.start_round(s)
    s = S.load(s.path)
    for p in s.history[-1].proposals:
        p.state = "failed"
    S.save(s, s.path)
    t = loop.round_table(S.load(s.path))
    assert t["kind"] == "again" and t["counts"]["sets"] == first["sets"] < t["counts"]["runs"]


def test_the_best_is_said_by_its_own_results(tmp_path):
    """A goal of several results with weights: what each is for the best combination, its worst over the scenarios."""
    s = _case(tmp_path, "bin_xml")
    loop.run_round(s)
    p = loop.progress(S.load(s.path))
    from svcore import sweeps_common
    s = S.load(s.path)
    td, terms = sweeps_common.load_tables(s)[0], s.tables[0].objective.extra["terms"]
    best = p["best"]
    of = td.df[(td.df[list(best["values"])] == pd.Series(best["values"])).all(axis=1)]
    assert set(best["results"]) == {t["column"] for t in terms} and len(of) == 2
    for t in terms:
        assert best["results"][t["column"]] == pytest.approx(of[t["column"]].min() if t.get("direction") == "max" else of[t["column"]].max())
