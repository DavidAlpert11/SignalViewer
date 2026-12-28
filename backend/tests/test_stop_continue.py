"""Stop now in the middle of a round run on this PC, then going on (the owner's example, run by hand): the study's own
command line in the local pool (`{{study_cli}} wrap program.py` per run - a process pool) is stopped at once - the
runs in it end, the runs not started never start, Merge now says the round is partial and lists them; continuing the
loop sends what did not run again in the same round, then proposes the next one (a Monte Carlo study's samples decided
on the rounds as they are, not on a point of an earlier round)."""
import json
import os
import sys
import threading

import pandas as pd

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from study_clock import no_waiting, real, time  # noqa: F401

# one run: slow while the study's folder holds `slow` (the round stopped in its middle), then writes its row
PROGRAM = r'''
import json, os, sys, time
if __name__ == "__main__":
    p = json.load(open(sys.argv[1]))
    if os.path.exists(os.path.join(p["study_dir"], "slow")):
        time.sleep(3)
    os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
    open(p["out"], "w").write("a,y,run_id\n%s,%s,%s\n" % (p["a"], p["a"] * 2, p["run_id"]))
'''


def _study(tmp, cli=True, n=12):
    (tmp / "program.py").write_text(PROGRAM)
    (tmp / "slow").write_text("")
    cmd = ["{{study_cli}}", "wrap", "{{study_dir}}/program.py", "{{params_file}}"] if cli else \
        [sys.executable, str(tmp / "program.py"), "{{params_file}}"]
    d = {"version": 1, "name": "stop", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                   "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1:1:100"}}},
         "start": {"grid": 4, "scenarios": {"T1": {}}, "pick": {"how": "all"}},
         "next": {"strategy": "pool", "pick": {"how": "first", "n": 3}},
         "launcher": {"submit": cmd, "submit_mode": "run", "local_workers": 2, "params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "study_dir": "{{study_dir}}", "out": "{{results_file}}"}',
                      "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}},
         "history": [{"round": 1, "proposals": [{"run_id": f"r{i:03d}", "table": "T1", "values": {"a": i}, "state": "pending"}
                                                for i in range(1, n + 1)]}]}
    path = tmp / "stop.svstudy.json"
    path.write_text(json.dumps(d))
    return S.load(str(path))


def _stop_in_the_middle(s):
    th = threading.Thread(target=lambda: L.submit(S.load(s.path), wait=True))
    t0 = time.time()
    th.start()
    rdir = L.round_dir(s, s.history[-1])
    while time.time() - t0 < 60 and len([f for f in os.listdir(os.path.join(rdir, "results")) if f != "round_1_runs.json"] if os.path.isdir(     # (SM-E7: not a result)
            os.path.join(rdir, "results")) else []) < 2:
        time.sleep(0.05)
    time.sleep(0.5)                                   # two runs back, the next two in the middle of their 3 s
    said = L.stop_now(S.load(s.path))
    th.join(30)
    return said, time.time() - t0, th


@real
def test_stop_now_ends_the_study_command_line_pool_at_once(tmp_path):
    s = _study(tmp_path)
    said, took, th = _stop_in_the_middle(s)
    assert not th.is_alive() and said["stopped"] >= 1                 # the runs in the pool's workers were ended
    assert took < 20                                                   # 12 runs of 3 s on 2 workers would take 18 s+
    rdir = L.round_dir(s, s.history[-1])
    codes = json.load(open(os.path.join(rdir, L.SUBMIT_JSON)))["exit_codes"]
    back = len([f for f in os.listdir(os.path.join(rdir, "results")) if f != "round_1_runs.json"])     # SM-E7
    assert 2 <= back <= 6 and sum(1 for c in codes.values() if c == L.STOPPED) == 12 - back   # the rest never ran
    rep = L.merge(S.load(s.path))
    assert rep["ended"]["reason"] == "stopped" and rep["partial"] and rep["back"] == back
    assert rep["no_result_count"] == 12 - back and len(pd.read_csv(os.path.join(rdir, "collected_T1.csv")).query("state != 'not_run'")) == back


@real
def test_after_a_stopped_round_the_loop_sends_what_did_not_run_then_goes_on(tmp_path):
    s = _study(tmp_path, cli=False, n=6)                               # an external program: the thread pool
    _stop_in_the_middle(s)
    os.remove(tmp_path / "slow")
    L.status(S.load(s.path))                                           # the states as the round ended
    s = S.load(s.path)
    left = {p.run_id for p in s.history[-1].proposals if p.state != "done"}
    assert left
    out = loop.run_round(s)                                            # Next round / Continue
    assert out.get("again") and sorted(out["resent"]) == sorted(left) and out["status"]["counts"]["done"] == 6
    s = S.load(s.path)
    assert len(s.history) == 1 and all(p.state == "done" for p in s.history[0].proposals)
    assert loop.resend_stopped(s) is None                              # sent once: the round has ended (runs_ended)
    out = loop.run_round(s)                                            # then the next round, as the study chooses
    assert out["round"] == 2 and out["runs"] == 3 and not out.get("again")


def test_a_stop_pressed_before_the_round_is_sent_stops_that_round(tmp_path, monkeypatch):
    """Found walking the app (2026-12-24): Stop right after Run ended the round before, which had ended, and the new one ran to its end."""
    s = _study(tmp_path, cli=False, n=2)
    os.remove(tmp_path / "slow")
    loop.run_round(s)
    s = S.load(s.path)
    (tmp_path / "slow").write_text("")
    s.next.extra["pick"] = {"how": "first", "n": 12}
    S.save(s)
    submit = L.submit
    monkeypatch.setattr(loop, "busy", lambda st: True)

    def late(st, *a, **k):
        loop.stop(S.load(s.path), now=True)                            # while the round is being written
        return submit(st, *a, **k)
    monkeypatch.setattr(L, "submit", late)
    t0 = time.time()
    loop.run_round(S.load(s.path))
    assert time.time() - t0 < 12                                       # 12 runs of 3 s, two at a time: 18 s
    s = S.load(s.path)
    assert loop.interrupted(s)["left"] > 0
    assert not L._read_record(L.round_dir(s, s.history[-2])).get("stopped_at")


def test_the_samples_decision_reads_the_rounds_as_they_are(tmp_path, monkeypatch):
    """MC adaptive: the last point is of an earlier round (a round run and merged by hand has none): the decision is
    made now - its stale `mc_open` does not ask for samples the leaders already have (which ended the loop with
    'Nothing left to propose')."""
    s = _study(tmp_path, cli=False, n=2)
    s.history.append(S.Round(round=2, proposals=[]))
    pts = [{"round": 1, "mc_open": True}]
    asked = []
    monkeypatch.setattr(loop, "wants_samples", lambda s2, rk=None: asked.append(1) or False)
    assert loop.samples_due(s, pts) is False and asked == [1]
    assert loop.samples_due(s, [{"round": 2, "mc_open": True}]) is True and asked == [1]


def test_samples_used_up_fall_back_to_the_studys_strategy(tmp_path, monkeypatch):
    s = _study(tmp_path, cli=False, n=2)
    monkeypatch.setattr(loop, "samples_due", lambda s2, pts=None: True)
    calls = []
    real = loop.propose

    def fake(s2, strategy=None, manual=None):
        calls.append(manual)
        if manual and manual.get("samples"):
            return {"round": 2, "candidates": 0, "runs": 0, "exhausted": True}
        return real(s2, strategy, manual)
    monkeypatch.setattr(loop, "propose", fake)
    p = loop.propose_next(s)
    assert calls == [{"samples": True}, None] and p["runs"] == 3 and not p["exhausted"]
