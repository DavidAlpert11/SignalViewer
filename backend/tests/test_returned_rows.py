"""What comes back (the agreed rules B1 - B7, C3 and the kept table): each returned row is given to its run by its number
or by its inputs, checked against what was sent, and kept with its state; a round whose rows are not its runs' counts
nothing. Through the real path: loop.run_round with a program like the owner's (its number, its folder, name-value pairs)."""
import json
import os
import sys

import pandas as pd
import pytest

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from svcore import sweeps_common as C

# ./program -o <folder> -per <number> -perdata <n> <name> <value> ...; how it answers: case.json beside it
PROGRAM = r'''
import csv, json, math, os, sys
a = sys.argv[1:]
how = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "case.json")))
out, per, pairs, i = ".", "0", {}, 0
while i < len(a):
    if a[i] == "-perdata":
        n = int(a[i + 1]); i += 2
        for _ in range(n):
            pairs[a[i]] = float(a[i + 1]); i += 2
    else:
        if a[i] == "-o": out = a[i + 1]
        if a[i] == "-per": per = a[i + 1]
        i += 2
az, dist = pairs["azimuth"], pairs["distance"]
if az in how.get("fails", []):
    print("starting"); sys.exit("azimuth out of range")
if az in how.get("silent", []):
    sys.exit(0)
back = math.radians(az) if how.get("radians") else az + how.get("add", 0) + how.get("far", {}).get(str(az), 0)
row = {"per": int(per) + how.get("shift", 0), how.get("name", "azimuth"): back, "distance": dist, "miss": abs(az - 60) + how.get("plus", 0)}
if how.get("no_inputs"):
    row = {"miss": row["miss"]}
if how.get("no_number"):
    row.pop("per", None)
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "result_%s.csv" % (int(per) + how.get("shift", 0))), "w", newline="") as f:
    w = csv.DictWriter(f, row); w.writeheader(); w.writerow(row)
sys.exit(3 if az in how.get("odd_exit", []) else 0)
'''


def _study(tmp, az="0, 40, 60, 90", folder="", how=None, results="{{round_dir}}/results", command=None, **launcher):
    d = tmp / folder if folder else tmp
    d.mkdir(parents=True, exist_ok=True)
    (tmp / "program.py").write_text(PROGRAM)
    _how(tmp, **(how or {}))
    st = {"version": 1, "name": "study", "tables": [{"id": "T1", "name": "T", "paths": ["next/round_*/collected_T1.csv"],
                                                     "roles": {"miss": "output"}, "objective": {"expr": "miss", "sense": "min"}}],
          "shared": [{"name": "azimuth"}, {"name": "distance"}],
          "search": {"params": {"azimuth": {"text": az}, "distance": {"text": "1800"}}},
          "start": {"grid": 3, "scenarios": {"T1": {}}, "pick": {"how": "all"}},
          "next": {"batch": 4, "folder": "next/round_{{round}}", "strategy": "pool", "pick": {"how": "all"}},
          "launcher": {"submit": command or [sys.executable, str(tmp / "program.py"), "-o", "{{results_dir}}", "-per", "{{run_index}}",
                                             "-perdata", "{{param_count}}", "{{param_pairs}}"],
                       "submit_mode": "run", "local_workers": 2,
                       "results": {"dir": results, "pattern": "result_*.csv", "clean": "ask"}, **launcher}}
    p = d / "study.svstudy.json"
    p.write_text(json.dumps(st))
    return S.load(str(p))


def _how(tmp, **how):
    (tmp / "case.json").write_text(json.dumps(how))


def _table(s):
    return pd.read_csv(L.whole_table(S.load(s.path), "T1"))


def _best(s):
    ok = [r for r in C.rank(S.load(s.path))["rows"] if r["feasible"]]
    return ok[0]["values"]["azimuth"] if ok else None


def _again(s):
    return S.load(s.path)


# ------------------------------------------------------------------ B3 - B5, B7

def test_a_value_a_little_different_is_counted_as_sent(tmp_path):
    """truth 2: azimuth comes back 0.3 more: 4 of 4 back, the best is 60 (never 60.3), one notice."""
    s = _study(tmp_path, how={"add": 0.3})
    st = loop.run_round(s)["status"]
    assert st["counts"]["done"] == 4 and st["round_state"] == "ok"
    df = _table(s)
    assert sorted(df["azimuth"]) == [0, 40, 60, 90] and set(df["state"]) == {"done"}
    assert sorted(df["azimuth_returned"]) == [0.3, 40.3, 60.3, 90.3] and "distance_returned" not in df.columns
    m = st["report"]["match"]
    assert m["returned"]["rows"] == 4 and m["returned"]["column"] == "azimuth"
    assert m["returned"]["back"] == pytest.approx(m["returned"]["sent"] + 0.3)
    assert _best(s) == 60


def test_most_rows_far_the_round_is_not_matched(tmp_path):
    """truth 3: radians: nothing counted, no best, one example - and not a failed round."""
    s = _study(tmp_path, how={"radians": True})
    with pytest.raises(L.LauncherError, match="came back.*do not match") as e:
        loop.run_round(s)
    assert e.value.code == "unmatched"
    st = L.status(_again(s))
    m = st["report"]["match"]
    assert st["round_state"] == "unmatched" and st["counts"]["done"] == 0 and st["counts"]["failed"] == 0
    assert m["example"]["column"] == "azimuth" and set(m["example"]) >= {"run", "column", "sent", "back"}
    df = _table(s)
    assert set(df["state"]) == {"unmatched"} and len(df) == 4 and sorted(df["azimuth"]) == [0, 40, 60, 90]
    # *Count by number*: the user says so, and it stays so
    assert loop.progress(_again(s))["best"] is None
    st = loop.choose_unmatched(_again(s), 1, "by_number")
    assert loop.progress(_again(s))["best"]["values"]["azimuth"] == 60          # the star is back, as for a round that came back well
    assert st["counts"]["done"] == 4 and set(_table(s)["state"]) == {"done"} and _best(s) == 60
    assert L.status(_again(s))["counts"]["done"] == 4 and json.load(open(s.path))["by_number"] == [1]
    st = L.choose_unmatched(_again(s), 1, "left_out")
    assert st["counts"]["done"] == 0 and set(_table(s)["state"]) == {"unmatched"}
    assert json.load(open(s.path))["left_out"] == [1] and "by_number" not in json.load(open(s.path))
    # left out: the next press is a round of its own, not round 1 again
    assert not loop.nothing_back(_again(s))
    t = loop.round_table(_again(s))
    assert t["round"] == 2 and t["counts"]["runs"] == 4 and {r["values"]["azimuth"] for r in t["rows"]} == {0, 40, 60, 90}, t["error"]


def test_the_goal_s_column_is_a_result_though_the_study_never_named_it(tmp_path):
    """The first round run before the outputs were named, then the goal chosen in the table: its column has few values, and
    was guessed a scenario - no set held, and nothing was left to run after round 1."""
    s = _study(tmp_path, az="0:10:90")
    d = json.load(open(s.path))
    d["tables"][0]["roles"] = {}
    d["start"]["pick"] = {"how": "first", "n": 6}
    d["next"]["strategy"] = "near"
    json.dump(d, open(s.path, "w"))
    loop.run_round(S.load(s.path))
    s = _again(s)
    assert C.load_tables(s)[0].roles["miss"] == "output" and _best(s) == 50
    assert loop.round_table(s)["counts"]["runs"] > 0


def test_one_far_row_is_kept_and_not_counted(tmp_path):
    s = _study(tmp_path, how={"far": {"60.0": 25}})
    st = loop.run_round(s)["status"]
    assert st["counts"]["done"] == 3 and st["round_state"] == "ok"
    df = _table(s).set_index("azimuth")
    assert df.loc[60, "state"] == "far" and df.loc[60, "azimuth_returned"] == 85 and len(df) == 4
    run = next(x for x in st["runs"] if x["live"] == "far")
    assert run["why"] == {"code": "far", "column": "azimuth", "sent": 60.0, "back": 85.0}


# ------------------------------------------------------------------ B2, B6

def test_numbers_shifted_but_inputs_exact(tmp_path):
    s = _study(tmp_path, how={"shift": 1})
    st = loop.run_round(s)["status"]
    assert st["counts"]["done"] == 4 and st["report"]["match"]["by_inputs"] >= 3
    df = _table(s)
    assert all(abs(a - 60) == m for a, m in zip(df["azimuth"], df["miss"]))


def test_a_number_and_no_inputs_is_counted_and_said(tmp_path):
    s = _study(tmp_path, how={"no_inputs": True})
    st = loop.run_round(s)["status"]
    assert st["counts"]["done"] == 4 and st["report"]["match"]["unchecked"] == 4 and _best(s) == 60


def test_a_row_of_no_run_is_kept_and_never_counted(tmp_path):
    s = _study(tmp_path)
    loop.run_round(s)
    s = _again(s)
    (tmp_path / "next" / "round_1" / "results" / "result_900.csv").write_text("azimuth,distance,miss\n61.5,1800,0\n")
    L.merge(s)
    df = _table(s)
    row = df[df["state"] == "foreign"]
    assert len(df) == 5 and list(row["azimuth"]) == [61.5] and _best(s) == 60


def test_a_name_in_another_case_is_the_same_column(tmp_path):
    s = _study(tmp_path, how={"name": "Azimuth"})
    assert loop.run_round(s)["status"]["counts"]["done"] == 4
    df = _table(s)
    assert "Azimuth" not in df.columns and "azimuth_returned" not in df.columns and _best(s) == 60


# ------------------------------------------------------------------ B1

def test_a_shared_folder_never_emptied(tmp_path):
    """Round 1's files are still there when round 2 is sent; a program that numbers its files from 1 again."""
    s = _study(tmp_path, results="{{study_dir}}/all")
    loop.run_round(s, clean=False)
    st = loop.run_round(_again(s), clean=False, manual={"sets": [{"azimuth": a, "distance": 1800} for a in (50, 70)]})["status"]
    assert st["counts"]["done"] == len(_again(s).history[-1].proposals) and st["report"]["match"]["far"] == 0
    df = _table(s)
    assert not (df["state"] == "foreign").any() and df["run_id"].is_unique


def test_an_older_file_is_not_this_rounds_result(tmp_path):
    s = _study(tmp_path, results="{{study_dir}}/all", how={"silent": [60.0]})
    loop.start_round(s)
    s = _again(s)
    p = next(q for q in s.history[0].proposals if q.values["azimuth"] == 60)
    folder = L.results_dir(s, "T1", 1)
    os.makedirs(folder)
    L.mark_folders(s)
    old = os.path.join(folder, f"result_{S.run_index(p)}.csv")
    open(old, "w").write("azimuth,distance,miss\n60,1800,-99\n")
    os.utime(old, (os.stat(old).st_mtime - 3600,) * 2)          # (made since the round was written, it would be the user's own launcher's: test_results_kept.py)
    L.submit(s, 1, wait=True, clean=False)
    st = L.status(_again(s))
    assert st["counts"]["done"] == 3 and _best(s) == 40


# ------------------------------------------------------------------ the kept table, C3, 13

def test_every_sent_run_has_a_row_and_a_reason(tmp_path):
    s = _study(tmp_path, how={"fails": [90.0], "silent": [0.0], "odd_exit": [40.0]})
    st = loop.run_round(s)["status"]
    df = _table(s).set_index("azimuth")
    assert dict(df["state"]) == {0: "failed", 40: "done", 60: "done", 90: "failed"} and df.loc[[0, 90], "miss"].isna().all()
    by = {x["values"]["azimuth"]: x for x in st["runs"] if "values" in x}
    assert by[90.0]["why"] == {"code": "exit", "exit": 1, "said": "azimuth out of range"} and by[90.0]["run_index"]
    assert by[0.0]["why"]["code"] == "no_file"
    odd = [x for x in st["runs"] if x.get("note")]
    assert len(odd) == 1 and odd[0]["note"] == {"code": "exit_with_result", "exit": 3} and st["report"]["exit_with_result"]["count"] == 1


def test_rounds_in_the_order_of_their_numbers_and_the_fill_written(tmp_path):
    s = _study(tmp_path)
    for k in (1, 2, 10):
        d = tmp_path / "next" / f"round_{k}"
        d.mkdir(parents=True)
        (d / "collected_T1.csv").write_text(f"azimuth,distance,miss,run_id,round,matched\n{k},1800,1,r{k},{k},1\n5,1800,1,,{k},0\n")
    s.tables[0].extra["fill"] = {"wind": 0}
    S.save(s)
    df = _table(s)
    assert list(df["round"]) == [1, 1, 2, 2, 10, 10] and list(df["state"]) == ["done", "foreign"] * 3
    assert list(df["wind"][df["state"] == "done"]) == [0, 0, 0] and df["wind"][df["state"] == "foreign"].isna().all()


# ------------------------------------------------------------------ the runs sent again

def test_failed_runs_are_sent_again_with_the_command_of_now(tmp_path):
    s = _study(tmp_path, how={"fails": [90.0]})
    loop.run_round(s)
    _how(tmp_path)
    s = _again(s)
    s.launcher.submit = [*s.launcher.submit, "-extra", "now"]
    S.save(s)
    L.rerun_failed(_again(s))
    st = L.wait(_again(s), timeout=30, poll=0.1)[1]
    assert st["counts"]["done"] == 4 and set(_table(s)["state"]) == {"done"}
    bad = next(x for x in st["runs"] if x["run_id"] == next(p.run_id for p in s.history[0].proposals if p.values["azimuth"] == 90))
    assert "-extra now" in open(os.path.join(s.folder, bad["log"])).read()


def test_an_edited_round_is_matched_like_any_other(tmp_path):
    s = _study(tmp_path, how={"add": 0.3})
    out = loop.run_round(s, manual={"sets": [{"azimuth": 60, "distance": 1800}, {"azimuth": 61, "distance": 1800}]})
    assert out["status"]["counts"]["done"] == 2 and sorted(_table(s)["azimuth"]) == [60, 61]
