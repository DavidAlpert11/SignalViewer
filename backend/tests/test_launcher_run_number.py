"""SM-E6 / E7 (owner, 2026-12-22): one results folder per round, every run told its number by `-per`; a program that
writes that number as a column and nothing of its inputs - and the round's json kept beside its results."""
import json
import os
import sys

import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as studies

# names its files by a counter of its own (the runs end in another order than sent); MODE: what `per` holds
PROG = """import os, sys, time
a = sys.argv[1:]
mode = a[0]; out = a[a.index("-o") + 1]; per = int(a[a.index("-per") + 1]); kv = a[a.index("-perdata") + 2:]
time.sleep(0.05 * (4 - per % 4))
j = 0
while True:
    j += 1
    try:
        f = open(os.path.join(out, "stat_%d.csv" % j), "x"); break
    except FileExistsError:
        pass
names, vals = kv[::2], kv[1::2]
if mode == "given":
    head, row = ["Per"], [str(per)]
else:
    head, row = names + ["per"], vals + [str(j)]
f.write(",".join(head + ["miss_m"]) + "\\n" + ",".join(row + [str(sum(map(float, vals)))]) + "\\n"); f.close()
"""


def _study(tmp, mode, **launcher):
    (tmp / "prog.py").write_text(PROG)
    d = {"version": 1, "name": "per", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"],
                                                  "roles": {"wind": "scenario", "miss_m": "output"},
                                                  "objective": {"expr": "miss_m", "sense": "min"}}],
         "shared": [{"name": "azimuth"}, {"name": "distance"}],
         "search": {"params": {"azimuth": {"text": "10, 30"}, "distance": {"text": "1000, 1500"}}},
         "start": {"grid": 2, "scenarios": {"T1": {"wind": [0, 5]}}, "pick": {"how": "all"}},
         "launcher": {"submit": [sys.executable, "{{study_dir}}/prog.py", mode, "-o", "{{results_dir}}", "-per", "{{run_index}}",
                                 "-perdata", "{{param_count}}", "{{param_pairs}}"],
                      "submit_mode": "run", "local_workers": 4,
                      "results": {"dir": "stat/round_{{round}}", "pattern": "*.csv"}, **launcher}}
    p = tmp / "p.svstudy.json"
    p.write_text(json.dumps(d))
    return studies.load(str(p))


def _two_rounds(s):
    loop.start_round(s)
    L.submit(s, wait=True)
    assert L.status(s)["counts"]["done"] == 8
    loop.round_from_sets(s, 2, ["azimuth", "distance"], [[20.0, 1200.0], [25.0, 1300.0]], "near", {})
    L.submit(s, wait=True)
    assert L.status(s)["counts"]["done"] == 4
    return pd.read_csv(L.whole_table(s, "T1"))


@pytest.mark.parametrize("mode", ["given", "counter"])
def test_each_row_goes_to_its_run_whatever_the_files_are_called(tmp_path, mode):
    df = _two_rounds(_study(tmp_path, mode))
    assert len(df) == 12 and list(df["round"]) == [1] * 8 + [2] * 4
    assert (df.azimuth + df.distance + df.wind).tolist() == pytest.approx(df.miss_m.tolist())
    if mode == "given":                                # the number goes on in round 2: never twice in the whole table
        assert sorted(df["Per"]) == list(range(1, 13))
    assert sorted(f for f in os.listdir(tmp_path / "stat" / "round_1") if os.path.isdir(tmp_path / "stat" / "round_1" / f)) == []


def test_a_counter_that_disagrees_with_the_known_runs_is_not_the_runs_number(tmp_path):
    s = _study(tmp_path, "given")
    loop.start_round(s)
    ps = s.history[0].proposals
    df = pd.DataFrame({"per": [2, 1, 3], "__run": [ps[0].run_id, ps[1].run_id, None]})
    assert L._by_index_column(s, df, ps, df["__run"].isna()).isna().all()
    df["per"] = [1, 2, 3]
    assert L._by_index_column(s, df, ps, df["__run"].isna()).tolist() == [ps[2].run_id]


@pytest.mark.parametrize("args, col", [(["-per", "{{run_index}}"], "per"), (["--Per={{run_index}}"], "per"), (["/n:{{ run_index }}"], "n"),
                                       (["x", "{{run_index}}"], None), (["-o", "a_{{run_index}}"], None)])
def test_the_column_is_named_by_the_commands_option(tmp_path, args, col):
    s = _study(tmp_path, "given", submit=["prog", *args])
    assert L.index_columns(s) == ["run_index"] + ([col] if col else [])


def test_the_rounds_json_is_kept_beside_its_results_and_never_read_or_emptied(tmp_path):
    s = _study(tmp_path, "given", results={"dir": "stat/round_{{round}}", "pattern": "*"})
    _two_rounds(s)
    one = tmp_path / "stat" / "round_1" / "round_1_runs.json"
    env = json.loads(one.read_text(encoding="utf-8"))
    assert [r["run_index"] for r in env["runs"]] == list(range(1, 9)) and env["round"] == 1
    assert "-per 1 -perdata 3 azimuth" in env["runs"][0]["command"]
    assert [r["run_index"] for r in json.loads((tmp_path / "stat" / "round_2" / "round_2_runs.json").read_text(encoding="utf-8"))["runs"]] == [9, 10, 11, 12]
    assert L.empty_results(s, 1) == 8 and one.is_file()


def test_no_json_where_the_users_own_merge_would_read_it(tmp_path):
    s = _study(tmp_path, "given", results={"dir": "stat/round_{{round}}", "pattern": "*.json"},
               merge={"by": "command", "command": [sys.executable, "-c", "pass"]})
    loop.start_round(s)
    L.submit(s, wait=True)
    assert not (tmp_path / "stat" / "round_1" / "round_1_runs.json").exists()
