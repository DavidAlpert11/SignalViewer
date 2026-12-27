"""B6: a round that was only written (*Only write the files*) is that, whatever ran after it - not runs that "did not come back"."""
import json
import sys

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from svcore import sweeps_common
from study_clock import no_waiting  # noqa: F401


def _study(tmp):
    (tmp / "p.py").write_text("import json, os, sys\np = json.load(open(sys.argv[1]))\nos.makedirs(os.path.dirname(p['out']), exist_ok=True)\n"
                              "open(p['out'], 'w').write('a,y,run_id\\n%s,%s,%s\\n' % (p['a'], p['a'] * 2, p['run_id']))\n")
    d = {"version": 1, "name": "w", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"}, "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1:1:30"}}}, "start": {"scenarios": {"T1": {}}, "pick": {"how": "first", "n": 3}},
         "next": {"strategy": "pool", "pick": {"how": "first", "n": 3}},
         "launcher": {"submit": [sys.executable, str(tmp / "p.py"), "{{params_file}}"], "submit_mode": "run", "local_workers": 2, "params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "out": "{{results_file}}"}', "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}}}
    (tmp / "w.svstudy.json").write_text(json.dumps(d))
    return str(tmp / "w.svstudy.json")


def test_a_round_only_written_stays_so_when_another_runs(tmp_path):
    path = _study(tmp_path)
    loop.run_round(S.load(path))
    loop.write_next(S.load(path))
    for last in (2, 3):
        on = sweeps_common.rank(S.load(path))
        got = on["computed_on"]
        assert got["written"] == {"rounds": [2], "runs": 3} and got["sent"] == got["back"] == 3 * (last - 1), (last, got)
        assert not [w for w in on["warnings"] if w["code"] == "runs_missing"], on["warnings"]
        if last == 2:
            loop.run_round(S.load(path))
    # sent and cut before its first run: not a written one - its runs are missed
    s = S.load(path)
    s.history[1].extra["sent"] = True
    S.save(s)
    on = sweeps_common.rank(S.load(path))
    assert "written" not in on["computed_on"] and [w["rounds"] for w in on["warnings"] if w["code"] == "runs_missing"] == [[2]]
    assert L.written(S.load(path)) is None


def test_what_was_only_written_is_among_the_runs_not_run_yet(tmp_path):
    from svcore import run_pool
    path = _study(tmp_path)
    loop.run_round(S.load(path))
    loop.write_next(S.load(path))
    got = run_pool.summary(S.load(path))
    assert got["remaining_runs"] == 24 and got["not_run_runs"] == 27, got       # (30 typed: 3 ran, 3 only written - and are not chosen again)
