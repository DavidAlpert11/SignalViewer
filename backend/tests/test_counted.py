"""SF-1, "one truth" (docs/dev/RUN_SWEEPS_FLOW.md, the agreed rules A1-A4, C1, D1, D2, E4): which rows of a study's table
count is decided once (svcore/counted.py), so the loop, Next runs, the study's report and the Results screen say the same
best; and near the best neither leaves the typed range nor refines a typed list."""
import json
import os

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from svcore import counted, launcher, loop, next_sets, run_pool, study_edit
from svcore import study as S
from svcore import sweeps_common as SC
from svcore.sweep.evaluate import answer, prepare

client = TestClient(app)
ROLES = {"az": "param", "wind": "hold", "miss": "output"}


def study(tmp, rows, text="0:20:100", limits=("miss < 40",), winds=True, columns=None, **top):
    """A study whose rounds ran already: rows = (round, az, wind, miss or None, state)."""
    tab, hist = [], {}
    for i, (k, az, w, miss, state) in enumerate(rows):
        rid = f"r{i}"
        tab.append({"miss": np.nan if miss is None else miss, "az": az, **({"wind": w} if winds else {}), "run_id": rid, "round": k, "state": state,
                    **{c: v[i] for c, v in (columns or {}).items()}})
        hist.setdefault(k, []).append({"run_id": rid, "table": "T1", "values": {"az": az, **({"wind": w} if winds else {})},
                                       "reason": "start", "state": "done" if state == "done" else "failed" if state == "failed" else "submitted"})
    os.makedirs(tmp / "next", exist_ok=True)
    pd.DataFrame(tab).to_csv(tmp / "next" / "collected_T1.csv", index=False)
    for k in hist:                                    # each round has ended
        os.makedirs(tmp / "next" / f"round_{k}", exist_ok=True)
        (tmp / "next" / f"round_{k}" / "submit.json").write_text(json.dumps({"ended": {"reason": "finished"}}))
    d = {"version": 1, "name": "t", "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "constraints": list(limits),
                                                "roles": {"miss": "output", **({"wind": "scenario"} if winds else {})},
                                                "objective": {"expr": "miss", "sense": "min"}}],
         "shared": [{"name": "az"}], "search": {"params": {"az": {"text": text}}},
         "start": {"grid": 3, "scenarios": {"T1": {"wind": sorted({r[2] for r in rows})} if winds else {}}},
         "history": [{"round": k, "folder": f"next/round_{k}", "proposals": p} for k, p in hist.items()], "next": {"batch": 6}, **top}
    p = tmp / "t.svstudy.json"
    p.write_text(json.dumps(d))
    return S.load(str(p))


def loops(s):
    r = SC.rank(s)
    best = next((x for x in r["rows"] if x["feasible"]), None)
    return (None if best is None else (best["values"]["az"], round(best["score"], 6))), r


def results(s, winds=True, **q):
    """The Results screen on the study's whole table, as the page asks (the route finds the study by itself)."""
    r = client.post("/api/sweep/open", json={"path": os.path.join(s.folder, "next", "collected_T1.csv")}).json()
    q = {"roles": {k: v for k, v in ROLES.items() if winds or k != "wind"}, "goal": {"column": "miss", "direction": "min"},
         "conditions": [{"column": "miss", "op": "<", "value": 40, "mode": "all"}], **q}
    a = client.post("/api/sweep/evaluate", json={"id": r["id"], "question": q})
    assert a.status_code == 200, a.text
    from app.routes.sweep import _answer
    p, d = _answer(r["id"], q)
    rank = d["data"]["#rank"]
    if not np.isfinite(rank).any():
        return None, a.json()
    b = int(np.nanargmin(rank))
    return (float(p.df["az"].iloc[p.first_row[b]]), round(float(d["data"]["#goal"][b]), 6)), a.json()


def both(s, **kw):
    a, r = loops(s)
    b, e = results(s, **kw)
    assert a == b, (a, b)
    assert r["computed_on"] == e["computed_on"] and r["warnings"] == e["warnings"]
    return a, r


ONE = [(1, 40, 0, 15.67, "done"), (1, 60, 0, 2.35, "done"), (1, 100, 0, 28.0, "done")]


@pytest.mark.parametrize("again,best", [(22.35, (40, 15.67)), (1.0, (60, 1.0))])
def test_a_set_run_again_counts_by_its_newest_round_everywhere(tmp_path, again, best):
    got, r = both(study(tmp_path, [*ONE, (2, 60, 0, again, "done")], winds=False), winds=False)
    assert got == best
    on = r["computed_on"]
    assert on["rounds"] == [1, 2] and on["sent"] == 4 and on["back"] == 4 and on["repeated_differently"] == 1
    assert on["goal"] == "min miss" and on["limits"] == ["miss < 40"]


def test_round_10_is_newer_than_round_9(tmp_path):
    rows = [(k, 60, 0, float(k), "done") for k in (9, 10)] + [(1, 40, 0, 15.0, "done")]
    assert both(study(tmp_path, rows, winds=False), winds=False)[0] == (60, 10.0)


@pytest.mark.parametrize("state", ["failed", "not_run"])
def test_a_crash_never_replaces_a_result_and_is_said(tmp_path, state):
    got, r = both(study(tmp_path, [*ONE, (2, 60, 0, None, state)], winds=False), winds=False)
    assert got == (60, 2.35)
    w = next(x for x in r["warnings"] if x["code"] == "failed_again")
    assert (w["round"], w["used"], w["state"], w["values"]) == (2, 1, state, {"az": 60.0})
    assert "runs_missing" not in {x["code"] for x in r["warnings"]}          # the set has its answer: nothing to wait for


def test_a_run_with_no_result_makes_its_set_not_hold(tmp_path):
    """Every run of wind 5 crashed: no set was seen in every wind, none holds (each held at wind 0 alone)."""
    rows = [(1, a, w, None if w else m, "failed" if w else "done") for a, m in ((40, 15.0), (60, 2.0)) for w in (0, 5)]
    got, r = both(study(tmp_path, rows))
    assert got is None
    assert {x["tables"][0]["failed"]["code"] for x in r["rows"]} == {"failed"}
    assert r["computed_on"]["failed"] == 2
    miss = next(x for x in r["warnings"] if x["code"] == "runs_missing")
    assert miss["rounds"] == [1] and miss["failed"] == 2


def test_gone_on_without_the_missing_runs(tmp_path):
    rows = [*ONE, (1, 80, 0, None, "not_run")]
    s = study(tmp_path, rows, winds=False)
    assert "runs_missing" in {x["code"] for x in both(s, winds=False)[1]["warnings"]}
    s = study(tmp_path, rows, winds=False, gone_on_without=[1])
    got, r = both(s, winds=False)
    assert got == (60, 2.35) and "runs_missing" not in {x["code"] for x in r["warnings"]}


def test_an_empty_goal_in_a_finished_run_is_a_result_that_fails(tmp_path):
    got, r = both(study(tmp_path, [*ONE, (2, 60, 0, None, "done")], winds=False, limits=()), winds=False, conditions=[])
    assert got == (40, 15.67)
    row = next(x for x in r["rows"] if x["values"]["az"] == 60)
    assert row["tables"][0]["failed"]["code"] == "no_value"


@pytest.mark.parametrize("state", ["foreign", "far", "unmatched"])
def test_a_row_of_no_run_never_counts(tmp_path, state):
    assert both(study(tmp_path, [*ONE, (1, 80, 0, 0.1, state)], winds=False), winds=False)[0] == (60, 2.35)


def test_a_round_not_counted_and_that_it_holds_a_better_set(tmp_path):
    rows = [*ONE, (2, 80, 0, 1.0, "done")]
    assert both(study(tmp_path, rows, winds=False), winds=False)[0] == (80, 1.0)
    got, r = both(study(tmp_path, rows, winds=False, not_counted=[2]), winds=False)
    assert got == (60, 2.35) and r["computed_on"]["not_counted"] == [2] and r["computed_on"]["rounds"] == [1]
    w = next(x for x in r["warnings"] if x["code"] == "uncounted_better")
    assert (w["round"], w["values"]["az"], w["score"], w["best"]) == (2, 80, 1.0, 2.35)
    html = SC.report_html(S.load(str(tmp_path / "t.svstudy.json")), r, {})
    assert "Computed on round 1: 3 of 3 runs came back. Not counted: round 2." in html and "has a better set: az 80." in html
    assert both(study(tmp_path, rows, winds=False, left_out=[2]), winds=False)[0] == (60, 2.35)
    # the page's choice, not saved yet, wins over the file
    assert results(study(tmp_path, rows, winds=False), winds=False, study={"not_counted": [2]})[0] == (60, 2.35)


def test_every_round_out_of_the_calculation_is_said(tmp_path):
    with pytest.raises(SC.StudyError, match="out of the calculation"):
        SC.rank(study(tmp_path, ONE, winds=False, not_counted=[1]))


def test_a_text_column_nobody_set_does_not_make_a_scenario(tmp_path):
    rows = [*ONE, (1, 80, 0, 5.0, "done")]
    assert both(study(tmp_path, rows, winds=False, columns={"status": ["ok", "warn", "ok", "ok"]}), winds=False)[0] == (60, 2.35)


def test_runs_that_differ_in_an_input_removed_since_are_judged_by_the_worst(tmp_path):
    """A2: gain was varied and then taken out: the set is as good as its worst gain, and no gain replaces another."""
    s = study(tmp_path, [(1, 60, 0, 2.0, "done"), (1, 40, 0, 9.0, "done"), (2, 60, 0, 12.0, "done")], winds=False, columns={"gain": [1, 1, 2]})
    for k, g in ((0, 1), (1, 2)):
        for p in s.history[k].proposals:
            p.values["gain"] = g
    S.save(s)
    assert both(S.load(s.path), winds=False)[0] == (40, 9.0)


def test_fill_applies_in_every_ranking_and_an_empty_input_is_no_set(tmp_path):
    def with_gain(fill):
        s = study(tmp_path, [(1, 60, 0, 2.0, "done"), (2, 40, 0, 9.0, "done")], winds=False, columns={"gain": [np.nan, 3]})
        with open(s.path) as f:
            d = json.load(f)
        d["shared"].append({"name": "gain"})
        d["history"][1]["proposals"][0]["values"]["gain"] = 3
        d["search"]["params"]["gain"] = {"text": "1, 3"}
        if fill:
            d["tables"][0]["fill"] = {"gain": 1}
        with open(s.path, "w") as f:
            json.dump(d, f)
        return S.load(s.path)
    roles = {"az": "param", "gain": "param", "miss": "output"}
    for fill, best in ((False, (40, 9.0)), (True, (60, 2.0))):
        s = with_gain(fill)
        assert loops(s)[0] == best
        assert results(s, winds=False, roles=roles)[0] == best


def test_a_plain_table_with_a_round_column_stays_as_it_is():
    df = pd.DataFrame({"az": [60, 60], "round": [1, 2], "miss": [2.0, 9.0]})
    q = {"roles": {"az": "param", "miss": "output"}, "goal": {"column": "miss", "direction": "max"}}
    p = prepare(df, q)
    a = answer(p, q)
    assert len(p.df) == 2 and "computed_on" not in a and "warnings" not in a


def test_a_kept_table_opened_alone_counts_the_newest():
    df = pd.DataFrame({"az": [60, 60, 40], "round": [1, 2, 1], "run_id": ["a", "b", "c"], "miss": [2.0, 30.0, 9.0]})
    q = {"roles": {"az": "param", "miss": "output"}, "goal": {"column": "miss", "direction": "min"}}
    a = answer(prepare(df, q), q)
    assert a["data"]["#goal"].tolist() == [30.0, 9.0] and a["computed_on"]["repeated_differently"] == 1
    # E5: a session of before that shows round 1 alone keeps its answer (the filter first, then what counts)
    q1 = {**q, "rowFilter": "round == 1"}
    assert answer(prepare(df, q1), q1)["data"]["#goal"].tolist() == [2.0, 9.0]


def test_monte_carlo_a_repeated_seed_is_the_newest_and_the_rest_are_samples(tmp_path):
    df = pd.DataFrame({"az": [60] * 4 + [40] * 3, "seed": [1, 2, 3, 1, 1, 2, 3], "round": [1, 1, 1, 2, 1, 1, 1],
                       "run_id": list("abcdefg"), "miss": [1.0, 1.0, 1.0, 31.0, 5.0, 5.0, 5.0]})
    q = {"roles": {"az": "param", "seed": "mc_seed", "miss": "output"}, "goal": {"column": "miss", "direction": "min"},
         "monteCarlo": {"statistic": "mean"}}
    assert answer(prepare(df, q), q)["data"]["#goal"].tolist() == [11.0, 5.0]


# ------------------------------------------------------------------ the next runs

def proposed(s, col="az"):
    return sorted({r["values"][col] for r in next_sets.next_runs(s)["runs"]})


def test_near_does_not_move_a_set_outside_the_range_to_its_edge(tmp_path):
    s = study(tmp_path, [(1, 40, 0, 1.0, "done"), (1, 80, 0, 15.4, "done"), (1, 100, 0, 8.0, "done"), (1, 140, 0, 20.0, "done")],
              text="80:10:180", winds=False)
    got = proposed(s)
    assert got and min(got) > 80 and not {80, 100, 140} & set(got)
    assert any(90 < v < 110 for v in got)                       # around 100, the best inside - not around 80


def test_near_refines_a_range_in_whole_numbers_inside_it(tmp_path):
    s = study(tmp_path, ONE, text="40:20:100", winds=False)
    got = proposed(s)
    assert got and all(v == round(v) and 40 <= v <= 100 for v in got) and any(v % 20 for v in got)
    assert next_sets.Space(s, ["az"], np.zeros((0, 1)), refine=True).min_step(0) == 2
    s.search.params["az"].extra["fractions"] = True              # the user allows them
    assert next_sets.Space(s, ["az"], np.zeros((0, 1)), refine=True).min_step(0) == 2
    typed = {"text": "0:5:20", "fractions": True}
    assert next_sets._refined(S.SearchParam(values=[0, 5, 10, 15, 20], extra=typed)).step == 0.5
    assert loop.start_sets(study(tmp_path, ONE, text="40:20:100", winds=False))[1].ravel().tolist() == [40, 80, 100]     # round 1: what was typed


def test_near_refines_the_range_as_the_screen_writes_it(tmp_path):
    """The screen and the readers keep a range as its bounds and step beside the text (`20 to 100 step 20`), not as values:
    near the best said "nothing is left" when all of them were run."""
    rows = [(1, v, 0, abs(v - 60) + 2.0, "done") for v in (20, 40, 60, 80, 100)]
    s = study(tmp_path, rows, winds=False)
    d = study_edit.set_values(S.to_dict(s), "az", "20 to 100 step 20")
    assert d["search"]["params"]["az"]["step"] == 20 and not d["search"]["params"]["az"].get("values")
    r = client.post("/api/sweeps/round", json={"study": d, "study_path": s.path}).json()
    got = [x["values"]["az"] for x in r["rows"]]
    assert r["kind"] == "new" and got and all(20 <= v <= 100 and v == round(v) for v in got) and any(v % 20 for v in got)


def test_a_new_study_beside_another_starts_with_its_round_1(tmp_path):
    """E1 / A5: its folder is the other study's, whose results were read as its own - "no goal yet" instead of round 1."""
    study(tmp_path, ONE, winds=False)
    os.replace(tmp_path / "next" / "collected_T1.csv", tmp_path / "next" / "round_1" / "collected_T1.csv")
    (tmp_path / "next" / launcher.MARK).write_text(json.dumps({"study": "../t.svstudy.json", "path": str(tmp_path / "t.svstudy.json"), "name": "t"}))
    d = study_edit.set_values(study_edit.add_column(study_edit.new_study("b"), "x", "param", "1, 2"), "x", "1, 2")
    (tmp_path / "b.svstudy.json").write_text(json.dumps(d))
    up = loop.upcoming(S.load(str(tmp_path / "b.svstudy.json")))
    assert (up.round, [p.values["x"] for p in up.runs]) == (1, [1, 2])


def test_the_progress_of_a_running_round_with_no_goal(tmp_path):
    """The owner's first round has none: the first runs back while others run made the progress fail, and the page lost the round."""
    s = study(tmp_path, ONE, winds=False, limits=())
    s.tables[0].objective.expr = ""
    ranked: dict = {}
    loop.tried(s, ranked)
    assert ranked["computed_on"]["rounds"] == [1] and "counts" not in ranked
    assert loop.so_far(s, {"round": 1, "done": 1, "sent": 3}, ranked) is None


def test_near_never_refines_a_typed_list(tmp_path):
    s = study(tmp_path, ONE, text="40, 60, 80, 100", winds=False)
    assert proposed(s) == [80]
    assert next_sets.next_runs(study(tmp_path, [*ONE, (1, 80, 0, 9.0, "done")], text="40, 60, 80, 100", winds=False))["exhausted"]


@pytest.mark.parametrize("how", ["near", "pool", "genetic"])
def test_a_limit_on_an_input_filters_the_next_runs(tmp_path, how):
    s = study(tmp_path, ONE, text="0:10:100", winds=False, limits=["miss < 40", "az >= 50 and miss > 0"],
              next={"batch": 6, "strategy": how, "pick": {"how": "first", "n": 20}})
    assert run_pool.of_study(s).constraints == ["az >= 50"]
    up = loop.upcoming(s)                                       # the round the table shows is the round that is sent
    got = {p.values["az"] for p in up.runs}
    assert got and min(got) >= 50
    loop.propose(s)
    assert {p.values["az"] for p in S.load(s.path).history[-1].proposals} == got


def test_the_rounds_choices_read_whatever_was_written():
    assert counted.as_rounds(["1", 2, None, "x"]) == {1, 2} and counted.as_rounds("12") == set()


def test_near_the_best_goes_down_by_steps_a_person_would_write():
    """D2: 1500:500:2000 is refined by 50 (1750, 1850 ...), never by 62 (1996, 1748); the typed values stay on the grid."""
    for (lo, hi, step), want in (((1500, 2000, 500), 50), ((20, 100, 20), 2), ((0, 10, 5), 1), ((0, 16, 16), 2), ((0, 7, 7), 1), ((0, 1, 0.5), 0.05)):
        got = next_sets._refined(S.SearchParam(values=list(np.arange(lo, hi + step / 2, step)), extra={"text": f"{lo}:{step}:{hi}"}))
        assert got.step == pytest.approx(want)
        assert (step / got.step) == pytest.approx(round(step / got.step))


def test_a_goal_set_after_round_1_on_a_column_nobody_named(tmp_path):
    """The program wrote `miss` as whole numbers, guessed a scenario; the goal names it only after round 1."""
    s = study(tmp_path, [(1, 20, 0, 3, "done"), (1, 40, 0, 1, "done"), (1, 60, 0, 3, "done")], text="20:20:60", winds=False)
    s.tables[0].roles.pop("miss", None)
    td = SC.load_tables(s)[0]
    assert td.roles["miss"] == "output"
    best = [r for r in SC.rank(s)["rows"] if r["feasible"]][0]
    assert best["values"]["az"] == 40


def test_a_round_only_written_does_not_run(tmp_path):
    """`study-next` writes a round and sends nothing: "4 still running" was said of it, and the best had no star for runs nobody started."""
    from app.report_words import WORDS
    from signalviewer.cli import main
    from svcore.sweep.from_study import conclusion_of_study
    s = study(tmp_path, [(1, a, 0, abs(a - 60) + 5.0, "done") for a in range(20, 141, 20)], winds=False)
    assert main(["study-next", s.path]) == 0
    s = S.load(s.path)
    n = len(s.history[-1].proposals)
    r = SC.rank(s)
    on = r["computed_on"]
    assert len(s.history) == 2 and n and on["written"] == {"rounds": [2], "runs": n} and (on["sent"], on["back"], on["waiting"], on["rounds"]) == (7, 7, 0, [1])
    assert not [w for w in r["warnings"] if w["code"] == "so_far"]
    h = conclusion_of_study(s)["head"]
    assert h["state"] == "ok" and [x["code"] for x in h["notes"]] == ["h_written"]
    for how, said in (("study-show", f"Round 2 is written, not sent (runs: {n})"), ("study-show", "1 round(s) done")):
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main([how, s.path])
        assert said in out.getvalue() and "still running" not in out.getvalue(), out.getvalue()
    from svcore.launcher import round_dir
    # sent by hand and a run came back: the others are waited for
    os.makedirs(round_dir(s, s.history[-1]), exist_ok=True)
    with open(os.path.join(round_dir(s, s.history[-1]), "submit.json"), "w") as f:
        json.dump({"started": 1.0}, f)
    assert "written" not in SC.rank(S.load(s.path))["computed_on"] and SC.rank(S.load(s.path))["computed_on"]["waiting"] == n
    assert all("{k}" in WORDS[x]["cc_h_written"] for x in ("en", "he"))


def test_the_reports_study_says_what_is_assumed(tmp_path):
    """The whole report called payload a scenario though it is planned at 100."""
    from test_report_sweep_part import _expand
    s = study(tmp_path, [(1, a, w, abs(a - 60) + 5.0 + w, "done") for a in range(20, 141, 20) for w in (0, 5)], assumed={"wind": 5})
    out = _expand({"study": {"study_path": s.path, "labels": {}}})[0]
    assert "| wind | assumption | 0, 5 (judged at 5) |" in out, out[:900]
    d = json.load(open(s.path))
    del d["assumed"]
    json.dump(d, open(s.path, "w"))
    assert "| wind | scenario | 0, 5 |" in _expand({"study": {"study_path": s.path, "labels": {}}})[0]
