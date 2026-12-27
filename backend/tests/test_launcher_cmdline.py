"""A1-A6: a run's values on the launcher's command line - {{column}}, {{run_index}}, {{param_pairs}}, {{param_count}},
launcher.pairs_exclude, numbers without losing precision, values never split or run by a shell; the default pool on
this PC (A4); the merge command's hint (A5); the example study for a program with its own command line (A6)."""
import json
import os
import shutil
import sys

import numpy as np
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import placeholders as ph
from svcore import study as studies

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "examples", "run_envelope")

# writes its argv (after the script) as JSON into <out>/argv_<per>.json - what the program really got
ECHO = """import json, os, sys
a = sys.argv[1:]
out = a[a.index("-o") + 1]
per = a[a.index("-per") + 1]
os.makedirs(out, exist_ok=True)
json.dump(a, open(os.path.join(out, "argv_%s.json" % per), "w"))
"""


def _study(tmp, submit, wind=(0, 5), **launcher):
    d = {"version": 1, "name": "cmdline", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"],
                                                       "roles": {"wind": "scenario", "miss_m": "output"},
                                                       "objective": {"expr": "miss_m", "sense": "min"}}],
         "shared": [{"name": "azimuth"}, {"name": "distance"}],
         "search": {"params": {"azimuth": {"text": "10, 30"}, "distance": {"text": "1000, 1500.5"}}},
         "start": {"grid": 2, "scenarios": {"T1": {"wind": list(wind)}}, "pick": {"how": "all"}},
         "launcher": {"submit": submit, "submit_mode": "run",
                      "results": {"dir": "{{round_dir}}/out", "pattern": "statistics_*.csv"}, **launcher}}
    path = tmp / "cmd.svstudy.json"
    path.write_text(json.dumps(d))
    s = studies.load(str(path))
    loop.start_round(s)
    return studies.load(str(path))


# ------------------------------------------------------------------ numbers and arguments

@pytest.mark.parametrize("v,text", [(30.0, "30"), (30, "30"), (-2.0, "-2"), (0.1, "0.1"), (1 / 3, repr(1 / 3)),
                                    (1e20, "1e+20"), (2.0 ** 53, repr(2.0 ** 53)), (np.float64(30.0), "30"),
                                    (np.int64(7), "7"), (np.float32(0.5), "0.5"), (True, "true"), (None, ""),
                                    ("a b", "a b")])
def test_a_number_on_the_command_line_keeps_its_value(v, text):
    assert ph.arg_text(v) == text
    if isinstance(v, float) and text:
        assert float(text) == v                              # repr-exact: reads back to the same float


def test_the_parameters_file_is_written_as_before():
    """The JSON / XML / raw escaping of a parameters template is unchanged (a float stays a float there)."""
    assert ph.render("{{a}}", {"a": 30.0}, "json") == "30.0"
    assert ph.render("{{a}}", {"a": 30.0}, "raw") == "30.0"
    assert ph.render_args(["{{a}}"], {"a": 30.0}) == ["30"]


@pytest.mark.parametrize("value", ["a b", "it's \"quoted\"", "x; rm -rf /", "$(echo hi)", "  spaced  ", ""])
def test_a_value_is_exactly_one_argument(value):
    args = ph.render_args(["prog", "{{v}}", "--name={{v}}", "{{pairs}}"], {"v": value}, {"pairs": ["n", value]})
    assert args == ["prog", value, f"--name={value}", "n", value]


# ------------------------------------------------------------------ every placeholder of a run

def test_every_placeholder_of_a_run(tmp_path):
    s = _study(tmp_path, ["prog", "{{azimuth}}", "{{distance}}", "{{wind}}", "-per", "{{run_index}}", "-perdata",
                          "{{param_count}}", "{{param_pairs}}", "{{run_id}}", "{{round}}", "{{table}}", "{{results_dir}}",
                          "{{results_file}}", "{{study_dir}}"], local_workers=1)
    out = L.submit(s, dry_run=True)
    p = s.history[0].proposals[0]
    assert studies.run_index(p) == 1
    a = out["command"]
    vals = p.values
    pairs = ["azimuth", ph.arg_text(vals["azimuth"]), "distance", ph.arg_text(vals["distance"]), "wind", ph.arg_text(vals["wind"])]
    assert a[:9] == ["prog", ph.arg_text(vals["azimuth"]), ph.arg_text(vals["distance"]), ph.arg_text(vals["wind"]),
                     "-per", "1", "-perdata", "3", *pairs[:1]]
    assert a[8:14] == pairs
    assert a[14:17] == [p.run_id, "1", "T1"]
    assert a[17] == L.results_dir(s, "T1", 1) and a[18] == L.results_file(s, "T1", p.run_id, 1) and a[19] == s.folder
    assert "." not in a[1] and vals["azimuth"] in (10.0, 30.0)   # the study's 10.0 written 10
    assert "1500.5" in [ph.arg_text(q.values["distance"]) for q in s.history[0].proposals]
    assert out["command_text"].startswith("prog ") and out["workers"] == 1 and out["workers_default"] is False
    assert out["params_files"] == []                              # no template, no {{params_file}}: no parameters file


def test_pairs_exclude_leaves_columns_out(tmp_path):
    s = _study(tmp_path, ["prog", "{{param_count}}", "{{param_pairs}}"], local_workers=1, pairs_exclude=["wind", "nope"])
    a = L.submit(s, dry_run=True)["command"]
    assert a[1] == "2" and a[2::2] == ["azimuth", "distance"]
    # by the common name too: the table calls the parameter `az`
    p = s.history[0].proposals[0]
    s.tables[0].rename = {"az": "azimuth"}
    p.values = {"az": 10.0, "distance": 1000.0, "wind": 0.0}
    s.launcher.extra["pairs_exclude"] = "azimuth"
    assert L.param_pairs(s, p) == ["distance", "1000", "wind", "0"]
    s.launcher.extra["pairs_exclude"] = []
    assert L.param_pairs(s, p) == ["az", "10", "distance", "1000", "wind", "0"]   # the shared order, the table's own names
    p.values["distance"] = None                                   # off its branch: no value, no pair
    assert L.param_pairs(s, p) == ["az", "10", "wind", "0"]


def test_an_unknown_name_says_what_to_do(tmp_path):
    s = _study(tmp_path, ["prog", "{{azimut}}"], local_workers=1)
    with pytest.raises(L.LauncherError, match=r"unknown placeholder \{\{azimut\}\}.*known here: .*azimuth"):
        L.submit(s, dry_run=True)
    # one command per table: a run's values are not there - said, with the fix
    s = _study(tmp_path, ["launcher", "{{params_files}}", "{{azimuth}}"], submit_mode="round",
               params_template="{{azimuth}}")
    with pytest.raises(L.LauncherError, match=r"set submit_mode to \"run\""):
        L.submit(s, dry_run=True)


def test_a_column_named_like_a_built_in(tmp_path):
    """Built-ins win; submit says so with what to do; the column still goes into {{param_pairs}}."""
    s = _study(tmp_path, ["prog", "{{round}}", "{{param_pairs}}"], local_workers=1)
    for p in s.history[0].proposals:
        p.values["round"] = 99.0
    out = L.submit(s, dry_run=True)
    assert out["command"][1] == "1"                              # the round's number, not the column
    assert out["command"][-2:] == ["round", "99"]
    assert len(out["warnings"]) == 1 and "'round'" in out["warnings"][0] and "rename the column" in out["warnings"][0]
    vals, _ = L.run_placeholders(s, s.history[0], s.history[0].proposals[0], L.round_dir(s, s.history[0]))
    assert vals["round"] == 1


def test_values_with_spaces_reach_the_program_whole(tmp_path):
    """No shell: a scenario value with spaces, quotes and `;` is one argument of the program - run for real."""
    (tmp_path / "echo.py").write_text(ECHO)
    s = _study(tmp_path, [sys.executable, str(tmp_path / "echo.py"), "-o", "{{results_dir}}", "-per", "{{run_index}}",
                          "-perdata", "{{param_count}}", "{{param_pairs}}"], wind=("gust; echo pwned", "it's \"calm\""),
               local_workers=2)
    L.submit(s, wait=True)
    got = {}
    for p in s.history[0].proposals:
        with open(os.path.join(L.results_dir(s, "T1", 1), f"argv_{studies.run_index(p)}.json")) as f:
            got[studies.run_index(p)] = json.load(f)
    assert len(got) == 8
    for p in s.history[0].proposals:
        a = got[studies.run_index(p)]
        assert a[a.index("-perdata") + 1:] == ["3", "azimuth", ph.arg_text(p.values["azimuth"]), "distance",
                                               ph.arg_text(p.values["distance"]), "wind", p.values["wind"]]
    assert not (tmp_path / "pwned").exists()
    log = open(os.path.join(L.round_dir(s, s.history[0]), "submit.log"), encoding="utf-8").read()
    assert "'gust; echo pwned'" in log or '"gust; echo pwned"' in log   # the log shows it quoted: one argument


# ------------------------------------------------------------------ run_index

def test_run_index_is_unique_and_kept_across_rounds_and_reruns(tmp_path):
    s = _study(tmp_path, ["prog", "{{run_index}}"], local_workers=1)
    first = {p.run_id: studies.run_index(p) for p in s.history[0].proposals}
    assert sorted(first.values()) == list(range(1, 9))
    # stored with the run (in the study file, not in its values: the run_id and the table row stay as they were)
    d = json.load(open(s.path))
    assert d["history"][0]["proposals"][0]["run_index"] == 1 and "run_index" not in d["history"][0]["proposals"][0]["values"]
    # a later round continues the count; the first round's numbers do not move
    loop.round_from_sets(s, 2, ["azimuth", "distance"], [[20.0, 1200.0]], "manual", {})
    s = studies.load(s.path)
    assert {p.run_id: studies.run_index(p) for p in s.history[0].proposals} == first
    assert sorted(studies.run_index(p) for p in s.history[1].proposals) == [9, 10]
    # a rerun (the failed runs sent again) keeps them
    for p in s.history[0].proposals:
        p.state = "failed"
    L.submit(s, 1, dry_run=True)
    assert {p.run_id: studies.run_index(p) for p in s.history[0].proposals} == first
    assert studies.assign_run_indices(s) == 0


def test_an_old_study_gets_the_same_indices_every_time(tmp_path):
    s = _study(tmp_path, ["prog", "{{run_index}}"], local_workers=1)
    d = json.load(open(s.path))
    for p in d["history"][0]["proposals"]:
        del p["run_index"]                                       # written before A2
    d["history"][0]["proposals"][3]["run_index"] = 3             # and one duplicate written by hand
    d["history"][0]["proposals"][5]["run_index"] = 3
    old = tmp_path / "old.svstudy.json"
    old.write_text(json.dumps(d))
    a, b = studies.load(str(old)), studies.load(str(old))
    studies.assign_run_indices(a)
    studies.assign_run_indices(b)
    ia = [studies.run_index(p) for p in a.history[0].proposals]
    assert ia == [studies.run_index(p) for p in b.history[0].proposals]
    assert sorted(ia) == sorted(set(ia)) and ia[3] == 3 and ia[5] != 3
    # submit numbers them and saves them, the same numbers
    s = studies.load(str(old))
    s.launcher.submit = [sys.executable, "-c", "pass", "{{run_index}}"]
    L.submit(s, wait=True)
    assert [studies.run_index(p) for p in studies.load(str(old)).history[0].proposals] == ia


# ------------------------------------------------------------------ A4: the default pool

def test_the_default_number_of_workers(tmp_path, monkeypatch):
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    s = _study(tmp_path, ["prog", "{{run_index}}"])
    assert s.launcher.local_workers is None
    assert L.default_workers(s) == 7 and L.workers(s) == 7
    out = L.submit(s, dry_run=True)
    assert out["mode"] == "run" and out["workers"] == 7 and out["workers_default"] is True
    assert loop.progress(s)["launcher"]["default_workers"] == 7          # Run settings shows it
    monkeypatch.setattr(os, "cpu_count", lambda: 1)
    assert L.default_workers(s) == 1
    monkeypatch.setattr(os, "cpu_count", lambda: None)
    assert L.default_workers(s) == 1
    s.launcher.local_workers = 1                                 # set: one at a time stays one at a time
    assert L.default_workers(s) is None and L.workers(s) == 1
    s.launcher.local_workers = None
    for key, v in (("submit_returns", "queued"), ("poll", ["squeue"]), ("cancel", ["scancel"])):
        s.launcher.extra[key] = v                                # a farm: unaffected
        assert L.default_workers(s) is None and L.workers(s) is None
        del s.launcher.extra[key]
    s.launcher.submit_mode = "round"                             # one command per table
    assert L.default_workers(s) is None
    s.launcher.run_as = "wrapper"
    assert L.default_workers(s) is None


def test_a_farm_per_run_command_runs_one_after_another_as_before(tmp_path):
    s = _study(tmp_path, [sys.executable, "-c", "pass", "{{run_index}}"], submit_returns="done", local_workers=None)
    out = L.submit(s)                                            # no pool: the commands ran before submit returned
    assert out["workers"] is None and out["exit_code"] == 0


def test_the_merge_command_hint_names_the_study_folder(tmp_path):
    s = _study(tmp_path, ["prog"], local_workers=1, merge={"by": "command", "command": []})
    with pytest.raises(L.LauncherError, match=r"\{\{study_dir\}\}/merge\.py"):
        L.run_merge(s, 1)


# ------------------------------------------------------------------ A6: the example study

def test_the_stand_in_takes_exactly_the_owners_format(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("own_program", os.path.join(SRC, "own_program.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = tmp_path / "st"
    assert mod.main(["-o", str(out), "-per", "1", "-perdata", "2", "azimuth", "30", "distance", "1000"]) == 0
    lines = (out / "statistics_1.csv").read_text().splitlines()
    assert lines[0] == "azimuth,distance,miss_m" and lines[1].startswith("30,1000,")
    assert mod.main(["-o", str(out), "-mc", "3", "-seed", "123", "-per", "2", "-perdata", "1", "azimuth", "30"]) == 0
    rows = [r.split(",") for r in (out / "statistics_2.csv").read_text().splitlines()]
    assert rows[0] == ["azimuth", "seed", "mc", "miss_m"] and [r[1] for r in rows[1:]] == ["123", "124", "125"]
    assert len({r[3] for r in rows[1:]}) == 3                    # each sample its own noise
    # the same seed, the same sample (common random numbers); the smooth part is best near azimuth 40, distance 1800
    assert mod.miss({"azimuth": 30, "distance": 1000}, 5) == mod.miss({"azimuth": 30, "distance": 1000}, 5)
    assert mod.miss({"azimuth": 40, "distance": 1800}, 5) < mod.miss({"azimuth": 120, "distance": 600}, 5)
    for bad in (["-per", "1", "-perdata", "1", "a", "1"], ["-o", "x", "-per", "1", "-perdata", "2", "a", "1"],
                ["-o", "x", "-zz", "1", "-per", "1", "-perdata", "0"]):
        assert mod.main(bad) == 2


def test_the_example_study_runs_a_round_with_parallel_runs(tmp_path, monkeypatch):
    """examples/run_envelope/own_format.svstudy.json, round 1 end to end with the default pool (no local_workers):
    each run started as `program -o <dir> -mc 1 -seed <s> -per <n> -perdata 3 azimuth a distance d wind w` (MC per_run:
    4 sets x 2 winds x 5 seeds; the seed by -seed, not in the pairs), its rows matched by their inputs, several runs at
    once."""
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    for f in ("own_format.svstudy.json", "own_program.py"):
        shutil.copy(os.path.join(SRC, f), tmp_path / f)
    path = str(tmp_path / "own_format.svstudy.json")
    s = studies.load(path)
    assert s.launcher.local_workers is None and L.pairs_exclude(s) == [] and L.pairs_skipped(s) == ["seed"]
    # the program itself (not {{study_cli}} wrap): a process per run from the thread pool, its times recorded
    s.launcher.submit = [sys.executable, "{{study_dir}}/own_program.py"] + s.launcher.submit[3:]
    studies.save(s)
    loop.start_round(s)
    s = studies.load(path)
    out = L.submit(s, wait=True)
    assert out["workers"] == 3 and out["workers_default"] and out["submitted"] == 40
    code, st = L.wait(s, timeout=120)
    assert st["counts"]["done"] == 40 and st["counts"]["failed"] == 0
    rdir = L.round_dir(s, s.history[0])
    rec = json.load(open(os.path.join(rdir, "submit.json")))
    spans = sorted(tuple(v) for v in rec["times"].values())
    assert len(spans) == 40
    most = max(sum(1 for a, b in spans if a <= t < b) for t, _ in spans)
    assert most >= 2                                             # runs overlapped: a pool, not one after another
    log = open(os.path.join(rdir, "submit.log"), encoding="utf-8").read()
    assert " -mc 1 -seed 1 -per 1 -perdata 3 azimuth " in log and " seed " not in log
    import pandas as pd
    df = pd.read_csv(os.path.join(rdir, "collected_T1.csv"))
    assert len(df) == 40 and df["miss_m"].notna().all() and sorted(set(df["seed"])) == [1, 2, 3, 4, 5]
