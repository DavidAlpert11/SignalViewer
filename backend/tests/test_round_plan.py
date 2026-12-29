"""SWP-5 (owner, 2026-12-28: "152 combinations, 3 scenarios, 7 at a time: keep 7 going, then the round has ended"; "run X rounds with so many runs each"):
how big a round is and how many rounds - exactly N rounds, N runs in all, and runs kept at the number at once."""
import json
import sys

from signalviewer import study as cli
from svcore import launcher as L
from svcore import loop, night, study_advice
from svcore import study as S

PROGRAM = r'''
import json, os, sys, time
p = json.load(open(sys.argv[1]))
time.sleep(float(sys.argv[2]))
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
open(p["out"], "w").write("a,wind,y,run_id\n%s,%s,1,%s\n" % (p["a"], p["wind"], p["run_id"]))
'''


def _study(tmp, *, n=4, sleep=0.0, workers=2, next_=None):
    """y is 1 whatever is run: no round ever gets better. 3 scenarios (wind), `n` combinations a round."""
    (tmp / "program.py").write_text(PROGRAM)
    d = {"version": 1, "name": "plan", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"}, "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1:1:400"}}}, "start": {"grid": 4, "scenarios": {"T1": {"wind": [0, 5, 10]}}, "pick": {"how": "first", "n": n}},
         "next": {"strategy": "pool", "pick": {"how": "first", "n": n}, "batch": n, **(next_ or {})},
         "launcher": {"submit": [sys.executable, "-S", str(tmp / "program.py"), "{{params_file}}", str(sleep)], "submit_mode": "run", "local_workers": workers,
                      "params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "wind": {{wind}}, "out": "{{results_dir}}/stat_{{run_id}}.csv"}',
                      "results": {"dir": "{{round_dir}}/results", "pattern": "stat_*.csv", "clean": "never"}}}
    path = tmp / "plan.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def _sizes(path):
    return [len(r.proposals) for r in S.load(path).history]


def test_a_round_of_152_combinations_keeps_7_runs_going(tmp_path):
    path = _study(tmp_path, n=152, sleep=0.25, workers=7)
    assert loop.run_round(S.load(path))["runs"] == 456 and _sizes(path) == [456]
    s = S.load(path)
    runs = night.read(L.round_dir(s, s.history[-1]))["runs"].values()
    steps = sorted([(r["t0"], 1) for r in runs] + [(r["t1"], -1) for r in runs])
    last_start = max(r["t0"] for r in runs)
    active, most, short, longest = 0, 0, None, 0.0
    for at, one in steps:
        if short is not None and (at >= last_start or active + one >= 7):
            longest, short = max(longest, min(at, last_start) - short), None
        active += one
        most = max(most, active)
        if most == 7 and active < 7 and short is None and at < last_start:        # full once, and runs are left to start
            short = at
    assert most == 7 and len(runs) == 456
    assert longest < 2.0, f"fewer than 7 going for {longest:.2f} s while runs were left"     # (the time a start takes, on a loaded machine)


def test_exactly_n_rounds_also_when_nothing_gets_better(tmp_path):
    path = _study(tmp_path, next_={"run": "rounds", "rounds": 3, "stop": {"converge_rounds": 1, "max_rounds": 1, "max_runs": 1}})
    assert loop.run_until(S.load(path)) == 0
    assert _sizes(path) == [12, 12, 12]
    assert loop.points(S.load(path))[-1]["stop"] == "max_rounds"
    assert loop._limit_said(S.load(path), None) == {"rounds": 3}


def test_so_many_runs_in_all_the_last_round_smaller(tmp_path):
    path = _study(tmp_path, next_={"run": "runs", "runs": 20})
    assert loop.run_until(S.load(path)) == 0
    assert _sizes(path) == [12, 6]                      # whole combinations: 18 of the 20
    assert loop.points(S.load(path))[-1]["stop"] == "max_runs"
    assert loop._limit_said(S.load(path), None) == {"runs": 20}


def test_the_command_line_runs_so_many_rounds(tmp_path, capsys):
    path = _study(tmp_path)
    assert cli.main(["loop", path, "--yes", "--rounds", "2"]) == 0
    assert _sizes(path) == [12, 12]
    capsys.readouterr()


def test_big_rounds_are_advised_against_when_more_than_one_follows(tmp_path):
    def said(**next_):
        path = _study(tmp_path, next_=next_)
        d = json.loads(open(path).read())
        return [x for x in study_advice.check(d, path) if x["code"] == "big_round"]

    assert not said(batch=152)                                          # one round: nothing to say
    assert not said(run="rounds", rounds=4, batch=60)
    got = said(run="converge", batch=152)
    assert got[0]["level"] == "info" and got[0]["args"] == {"rounds": 4, "size": 38, "n": 152}
