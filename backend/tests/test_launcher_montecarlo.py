"""MC x the launcher's submit side: Monte Carlo's {{seed}} {{mc_index}} {{mc_count}} on a run's command line (both modes,
whole numbers), the seed column left out of {{param_pairs}} by itself, precedence against a column / a demo's seed /
the caller's extra, clashes said; a study without the block renders exactly as before; the owner's example
(examples/run_envelope/own_format.svstudy.json) run end to end - per_run with its more-samples round, and inside; and
`study-set --run-on farm` written as a farm explicitly (submit_returns "done")."""
import json
import os
import shutil
import sys
from types import SimpleNamespace

import pandas as pd
import pytest

from svcore import launcher as L
from svcore import loop, montecarlo, study_cases, sweeps_common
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
OWNER = ["-o", "{{results_dir}}", "-mc", "1", "-seed", "{{seed}}", "-per", "{{run_index}}", "-perdata", "{{param_count}}",
         "{{param_pairs}}"]


def _study(tmp, submit, mc=None, **launcher):
    """2 x 2 sets x 2 winds (x the seeds, per_run); a command per run; `mc`: the monte_carlo block."""
    d = {"version": 1, "name": "mc-cmd", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"],
                                                      "roles": {"wind": "scenario", "miss_m": "output"},
                                                      "objective": {"expr": "miss_m", "sense": "min"}}],
         "shared": [{"name": "azimuth"}, {"name": "distance"}],
         "search": {"params": {"azimuth": {"text": "10, 30"}, "distance": {"text": "1000, 1500.5"}}},
         "start": {"grid": 2, "scenarios": {"T1": {"wind": [0, 5]}}, "pick": {"how": "all"}},
         "launcher": {"submit": submit, "submit_mode": "run", "local_workers": 2,
                      "results": {"dir": "{{round_dir}}/out", "pattern": "statistics_*.csv"}, **launcher}}
    if mc is not None:
        d["monte_carlo"] = mc
    path = tmp / "mc.svstudy.json"
    path.write_text(json.dumps(d))
    s = studies.load(str(path))
    loop.start_round(s)
    return studies.load(str(path))


def _argv(s):
    """Each run's argv as the program got it, by run_index."""
    out = {}
    for p in s.history[-1].proposals:
        with open(os.path.join(L.results_dir(s, "T1", s.history[-1].round), f"argv_{studies.run_index(p)}.json")) as f:
            out[studies.run_index(p)] = json.load(f)
    return out


def _flag(a, f):
    return a[a.index(f) + 1]


# ------------------------------------------------------------------ the placeholders on a real command line

def test_per_run_seed_index_and_count_reach_the_program(tmp_path):
    (tmp_path / "echo.py").write_text(ECHO)
    s = _study(tmp_path, [sys.executable, str(tmp_path / "echo.py"), "-mcc", "{{mc_count}}", "-i", "{{mc_index}}", *OWNER],
               mc={"count": 3, "seeds": "7:9"})
    assert len(s.history[0].proposals) == 4 * 2 * 3
    L.submit(s, wait=True)
    got = _argv(s)
    assert len(got) == 24
    seen = set()
    for p in s.history[0].proposals:
        a = got[studies.run_index(p)]
        seed = p.values["seed"]
        # whole numbers as the program reads them: "8", never "8.0"
        assert _flag(a, "-seed") == str(seed) and _flag(a, "-i") == str([7, 8, 9].index(seed) + 1)
        assert _flag(a, "-mcc") == "3" and _flag(a, "-mc") == "1"
        # the seed is not a parameter: not in the pairs, not counted
        assert a[a.index("-perdata") + 1:] == ["3", "azimuth", L.ph.arg_text(p.values["azimuth"]), "distance",
                                               L.ph.arg_text(p.values["distance"]), "wind", L.ph.arg_text(p.values["wind"])]
        seen.add((p.values["azimuth"], p.values["distance"], p.values["wind"], _flag(a, "-seed")))
    assert len(seen) == 24


def test_inside_the_base_seed_and_the_count(tmp_path):
    (tmp_path / "echo.py").write_text(ECHO)
    cmd = [sys.executable, str(tmp_path / "echo.py"), "-o", "{{results_dir}}", "-mc", "{{mc_count}}", "-seed", "{{seed}}",
           "-per", "{{run_index}}", "-perdata", "{{param_count}}", "{{param_pairs}}"]
    s = _study(tmp_path, cmd, mc={"count": 50, "mode": "inside", "seeds": "100"})
    assert len(s.history[0].proposals) == 8
    L.submit(s, wait=True)
    for a in _argv(s).values():
        # the same base seed for every set: their samples are the same draws (common random numbers)
        assert _flag(a, "-mc") == "50" and _flag(a, "-seed") == "100" and _flag(a, "-perdata") == "3"
    # {{mc_index}} is per_run's: one run draws every sample inside - an unknown placeholder, said
    s = _study(tmp_path, ["prog", "{{mc_index}}"], mc={"count": 5, "mode": "inside"})
    with pytest.raises(L.LauncherError, match=r"unknown placeholder \{\{mc_index\}\}"):
        L.submit(s, dry_run=True)


def test_one_command_per_table_gets_the_count(tmp_path):
    s = _study(tmp_path, ["launcher", "{{params_files}}", "-mc", "{{mc_count}}"], mc={"count": 4},
               submit_mode="round", local_workers=None, params_template="{{azimuth}} {{seed}} {{mc_index}}")
    out = L.submit(s, dry_run=True)
    assert out["mode"] == "round" and out["command"][-2:] == ["-mc", "4"]
    # each run's parameters file has its own sample
    rdir = L.round_dir(s, s.history[0])
    p = s.history[0].proposals[1]
    with open(os.path.join(rdir, "T1", f"{p.run_id}.json")) as f:
        assert f.read().split()[1:] == [str(p.values["seed"]), str(montecarlo.settings(s).seeds.index(p.values["seed"]) + 1)]
    # a run's own sample on the round's command: said, with the fix
    s = _study(tmp_path, ["launcher", "{{params_files}}", "{{seed}}"], mc={"count": 4}, submit_mode="round",
               local_workers=None, params_template="{{azimuth}}")
    with pytest.raises(L.LauncherError, match=r"set submit_mode to \"run\""):
        L.submit(s, dry_run=True)


# ------------------------------------------------------------------ the pairs, precedence, clashes

def test_the_seed_is_left_out_of_the_pairs_by_itself(tmp_path):
    s = _study(tmp_path, ["prog", "{{param_count}}", "{{param_pairs}}"], mc={"count": 2})
    assert L.pairs_exclude(s) == [] and L.pairs_skipped(s) == ["seed"]
    a = L.submit(s, dry_run=True)["command"]
    assert a[1] == "3" and a[2::2] == ["azimuth", "distance", "wind"]
    # pairs_exclude still leaves out the others; the seed once even when named there too
    s.launcher.extra["pairs_exclude"] = ["wind", "seed"]
    assert L.pairs_skipped(s) == ["wind", "seed"]
    assert L.param_pairs(s, s.history[0].proposals[0])[::2] == ["azimuth", "distance"]
    # a renamed seed column: that column is the seed - out of the pairs, {{seed}} its value, {{iteration}} too
    s = _study(tmp_path, ["prog", "{{seed}}", "{{iteration}}", "{{mc_index}}", "{{param_pairs}}"],
               mc={"count": 2, "seeds": "11, 12", "column": "iteration"})
    p = s.history[0].proposals[1]
    assert p.values["iteration"] == 12 and "seed" not in p.values
    a = L.submit(s, dry_run=True)["command"]
    vals, lists = L.run_placeholders(s, s.history[0], p, L.round_dir(s, s.history[0]))
    assert (vals["seed"], vals["iteration"], vals["mc_index"], vals["mc_count"]) == (12, 12, 2, 2)
    assert "iteration" not in lists["param_pairs"] and a[1:4] == ["11", "11", "1"]


def test_who_wins(tmp_path):
    """Monte Carlo's seed wins over a demo's seed and over a column named like it; the caller's extra wins over all."""
    s = _study(tmp_path, ["prog", "{{seed}}"], mc={"count": 3, "mode": "inside", "seeds": "40"})
    r, p = s.history[0], s.history[0].proposals[0]
    rdir = L.round_dir(s, r)
    s.demo = SimpleNamespace(sleep_ms=0, noise=0.0, seed=99)
    p.values["seed"] = 5.0                                    # a column of that name (said by placeholder_clashes)
    assert L.run_placeholders(s, r, p, rdir)[0]["seed"] == 40
    assert L.run_placeholders(s, r, p, rdir, {"seed": 7})[0]["seed"] == 7
    assert L.run_placeholders(s, r, p, rdir, {"mc_count": 9})[0]["mc_count"] == 9
    w = L.placeholder_clashes(s, [p])
    assert len(w) == 1 and "Monte Carlo's seed" in w[0]
    # without the block: the demo's seed, overridden by a column of that name, as before
    del s.extra["monte_carlo"]
    assert L.run_placeholders(s, r, p, rdir)[0]["seed"] == 5.0
    del p.values["seed"]
    assert L.run_placeholders(s, r, p, rdir)[0]["seed"] == 99
    assert "mc_count" not in L.run_placeholders(s, r, p, rdir)[0] and L.placeholder_clashes(s, [p]) == []


def test_clashes_know_the_monte_carlo_names(tmp_path):
    s = _study(tmp_path, ["prog"], mc={"count": 2})
    p = s.history[0].proposals[0]
    assert L.placeholder_clashes(s, [p]) == []                 # per_run's own seed column is the seed: no clash
    p.values["mc_count"] = 1.0
    w = L.placeholder_clashes(s, [p])
    assert len(w) == 1 and "'mc_count'" in w[0] and "Monte Carlo's" in w[0] and "rename the column" in w[0]
    vals, _ = L.run_placeholders(s, s.history[0], p, L.round_dir(s, s.history[0]))
    assert vals["mc_count"] == 2
    del s.extra["monte_carlo"]
    assert L.placeholder_clashes(s, [p]) == []                 # no block: an ordinary column


def test_without_the_block_everything_renders_as_before(tmp_path):
    """No monte_carlo block: the same placeholders as before this round - no {{mc_count}}, a column `seed` is a column
    (its own placeholder, in the pairs), the parameters file and the command line unchanged."""
    s = _study(tmp_path, ["prog", "{{seed}}", "{{param_count}}", "{{param_pairs}}"], params_template="{{azimuth}};{{seed}}",
               params_name="{{run_id}}.txt")
    for i, p in enumerate(s.history[0].proposals):
        p.values["seed"] = i + 1
    r, p = s.history[0], s.history[0].proposals[2]
    rdir = L.round_dir(s, r)
    vals, lists = L.run_placeholders(s, r, p, rdir)
    assert set(vals) == {"round_dir", "study_dir", "round", "table", "results_dir", "envelope", "sim_exe", "results_file",
                         "run_index", "param_count", "run_id", "azimuth", "distance", "wind", "seed"}
    assert L.pairs_skipped(s) == [] and lists["param_pairs"][-2:] == ["seed", "3"]
    out = L.submit(s, dry_run=True)
    assert out["command"][:3] == ["prog", "1", "4"] and out["warnings"] == []
    with open(os.path.join(rdir, f"{p.run_id}.txt")) as f:
        assert f.read() == f"{p.values['azimuth']};3"


# ------------------------------------------------------------------ the owner's example, end to end

def _example(tmp_path, monkeypatch, mode="per_run"):
    """The case own_format written out (its study, own_program.py), run by this Python (not {{study_cli}} wrap: a
    process per run from the local pool, as the owner's program would)."""
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    r = study_cases.make("own_format", SRC, str(tmp_path / "ex"))
    s = studies.load(r["path"])
    assert s.launcher.submit[:3] == ["{{study_cli}}", "wrap", "{{study_dir}}/own_program.py"]
    s.launcher.submit = [sys.executable, "{{study_dir}}/own_program.py"] + s.launcher.submit[3:]
    if mode == "inside":
        # the documented switch: the samples drawn inside the program - mode inside and -mc {{mc_count}} (+ more samples)
        s.extra["monte_carlo"].update({"mode": "inside", "count": 20, "seeds": "1:20"})
        s.launcher.submit[s.launcher.submit.index("-mc") + 1] = "{{mc_count}}"
    studies.save(s)
    return r["path"]


def test_the_example_runs_per_run_then_more_samples_then_on(tmp_path, monkeypatch):
    path = _example(tmp_path, monkeypatch)
    s = studies.load(path)
    mc = montecarlo.settings(s)
    assert (mc.count, mc.seeds, mc.mode, mc.adaptive.top, mc.adaptive.up_to) == (5, [1, 2, 3, 4, 5], "per_run", 2, 10)
    # round 1: 4 sets x 2 winds x 5 seeds, each its own run of the program
    out = loop.run_round(s)
    assert out["code"] == 0 and out["runs"] == 40 and out["status"]["counts"]["done"] == 40
    rdir = L.round_dir(s, studies.load(path).history[0])
    log = open(os.path.join(rdir, "submit.log"), encoding="utf-8").read()
    assert " -mc 1 -seed 1 -per 1 -perdata 3 azimuth " in log and " -seed 5 -per 5 " in log
    df = pd.read_csv(os.path.join(rdir, "collected_T1.csv"))
    assert len(df) == 40 and sorted(set(df["seed"])) == [1, 2, 3, 4, 5]
    rk = sweeps_common.rank(studies.load(path))
    top = rk["rows"][0]
    assert top["mc"]["n"] == 5 and top["mc"]["ci_low"] <= top["score"] <= top["mc"]["ci_high"]
    assert rk["monteCarlo"]["compare"]["verdict"] == "too_few"            # 5 samples: too few to tell them apart
    assert loop.points(studies.load(path))[-1]["mc_open"]
    # Run until: the two leaders get 5 more seeds each (told apart at 10), then the envelope's next part; the stop
    assert loop.run_until(studies.load(path)) == 0
    s = studies.load(path)
    assert [len(r.proposals) for r in s.history] == [40, 20, 40]
    assert [r.extra.get("strategy") for r in s.history][1] == "samples" and s.history[1].extra["seeds"] == [6, 7, 8, 9, 10]
    pts = loop.points(s)
    assert [bool(p.get("samples")) for p in pts] == [False, True, False] and pts[-1]["stop"] == "max_rounds"
    assert pts[1]["mc_verdict"] == "better"
    rk = sweeps_common.rank(s)
    cmp = rk["monteCarlo"]["compare"]
    assert cmp["verdict"] == "better" and cmp["n"] == 10 and cmp["ci_low"] <= cmp["ci_high"] < 0
    assert rk["rows"][0]["mc"]["n"] == 10 and rk["rows"][0]["values"] == pts[1]["values"]
    assert "better than the runner-up with 95 % confidence" in montecarlo.verdict_text(cmp, "mean")


@pytest.mark.xfail(strict=False, reason="WP-B: today's collection keeps one row per run (launcher._collect by_id) - the "
                                        "inside mode's several rows per run (one per sample) come with WP-B's merge")
def test_the_example_inside_one_run_per_set_a_row_per_sample(tmp_path, monkeypatch):
    path = _example(tmp_path, monkeypatch, "inside")
    out = loop.run_round(studies.load(path))
    assert out["code"] == 0 and out["runs"] == 8 and out["status"]["counts"]["done"] == 8
    s = studies.load(path)
    rdir = L.round_dir(s, s.history[0])
    log = open(os.path.join(rdir, "submit.log"), encoding="utf-8").read()
    assert " -mc 20 -seed 1 -per 1 -perdata 3 azimuth " in log
    df = pd.read_csv(os.path.join(rdir, "collected_T1.csv"))
    assert len(df) == 8 * 20 and sorted(set(df["seed"])) == list(range(1, 21))      # every sample kept
    rk = sweeps_common.rank(s)
    assert rk["rows"][0]["mc"]["n"] == 20
    assert rk["monteCarlo"]["compare"]["verdict"] == "better"


# ------------------------------------------------------------------ choosing farm is written in the file

def test_choosing_farm_says_so_in_the_file(tmp_path, capsys):
    from signalviewer.cli import main
    r = study_cases.make("own_format", SRC, str(tmp_path / "ex"))
    path = r["path"]
    assert L.workers(studies.load(path)) is not None                     # the case: a pool here
    assert main(["study-set", path, "--run-on", "farm", "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    raw = json.load(open(path))["launcher"]
    assert raw["submit_returns"] == "done" and raw["local_workers"] is None and d["show"]["run"]["on"] == "farm"
    s = studies.load(path)
    assert L.default_workers(s) is None and L.workers(s) is None and L.farm_settings(s)["returns"] == "done"
    # a farm that already says how it returns keeps it
    raw = json.load(open(path))
    raw["launcher"]["submit_returns"] = "queued"
    open(path, "w").write(json.dumps(raw))
    assert main(["study-set", path, "--run-on", "farm"]) == 0
    assert json.load(open(path))["launcher"]["submit_returns"] == "queued"
    # back to this PC: the marker goes (a "queued" farm's would too, were it "done")
    raw["launcher"]["submit_returns"] = "done"
    open(path, "w").write(json.dumps(raw))
    assert main(["study-set", path, "--run-on", "pc", "--workers", "2"]) == 0
    raw = json.load(open(path))["launcher"]
    assert "submit_returns" not in raw and raw["local_workers"] == 2


def test_a_new_command_alone_keeps_the_default_pool(tmp_path, capsys, monkeypatch):
    from signalviewer.cli import main
    monkeypatch.setattr(os, "cpu_count", lambda: 4)
    r = study_cases.make("own_format", SRC, str(tmp_path / "ex"))
    raw = json.load(open(r["path"]))
    raw["launcher"]["local_workers"] = None
    open(r["path"], "w").write(json.dumps(raw))
    assert main(["study-set", r["path"], "--command", "prog -o {{results_dir}} -per {{run_index}} {{param_pairs}}",
                 "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    raw = json.load(open(r["path"]))["launcher"]
    assert "submit_returns" not in raw and raw["submit_mode"] == "run"
    assert d["show"]["run"]["on"] == "pc" and d["show"]["run"]["workers"] == 3 and d["show"]["run"]["workers_default"]


def test_a_farm_done_runs_one_after_another_and_ends_when_they_return(tmp_path):
    """submit_returns "done" is today's farm: no pool, each submit command run in turn, the round's record finished
    when submit returns (before any poll)."""
    s = _study(tmp_path, [sys.executable, "-c", "import time; time.sleep(0.05)"], submit_returns="done", local_workers=None)
    out = L.submit(s)
    assert out["workers"] is None and out["mode"] == "run" and out["exit_code"] == 0
    rec = json.load(open(os.path.join(L.round_dir(s, s.history[0]), "submit.json")))
    assert rec["finished"] is not None and len(rec["exit_codes"]) == 8 and rec["mode"] == "run"
