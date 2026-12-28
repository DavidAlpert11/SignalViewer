"""SX3: the next round of a study with design choices - every engine per branch, the round their union; a branch
stopped by hand or by the rule; a parameter outside its branch empty ("not applicable")."""
import json
import os
import sys

import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import branches
from svcore import loop
from svcore import study as S

PROGRAM = r'''
import json, os, sys
p = json.load(open(sys.argv[1]))
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
c, a = p["controller"], p["a"]
y = (p["kp"] - 2) ** 2 + a if c == "PID" else (p["q"] - 30) ** 2 / 100 + a + 1
kp = "" if p["kp"] is None else p["kp"]
q = "" if p["q"] is None else p["q"]
open(p["out"], "w").write("controller,kp,q,a,y,run_id\n%s,%s,%s,%s,%s,%s\n" % (c, kp, q, a, y, p["run_id"]))
'''
TREE = {"column": "controller", "values": {"PID": {"params": ["kp"]}, "LQR": {"params": ["q"]}}}


def _study(tmp, **nxt):
    (tmp / "prog.py").write_text(PROGRAM)
    d = {"version": 1, "name": "sx3", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                  "objective": {"expr": "y", "sense": "min"}}],
         "search": {"params": {"controller": {"text": "PID, LQR"}, "kp": {"text": "0:1:4"}, "q": {"text": "10:10:50"},
                               "a": {"text": "0, 1"}}},
         "options": TREE,
         "start": {"scenarios": {"T1": {}}, "pick": {"how": "spread", "n": 4}},
         "next": {"batch": 3, **nxt},
         "launcher": {"submit": [sys.executable, str(tmp / "prog.py"), "{{params_file}}"], "submit_mode": "run", "local_workers": 2,
                      "params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "controller": "{{controller}}", "kp": {{kp}}, "q": {{q}}, '
                                         '"a": {{a}}, "out": "{{results_file}}"}',
                      "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}}}
    path = tmp / "sx3.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def _by_branch(rnd):
    out = {}
    for p in rnd.proposals:
        out.setdefault(p.values["controller"], []).append(p.values)
    return out


@pytest.mark.parametrize("how", ["pool", "near", "genetic"])
def test_every_engine_per_branch(tmp_path, how):
    path = _study(tmp_path, strategy=how)
    loop.run_round(S.load(path))
    r1 = S.load(path).history[0]
    b1 = _by_branch(r1)
    assert set(b1) == {"PID", "LQR"} and r1.extra["branches"] == {"controller=PID": 4, "controller=LQR": 4}
    assert all(v["q"] is None and v["kp"] is not None for v in b1["PID"])         # not applicable: empty
    assert all(v["kp"] is None and v["q"] is not None for v in b1["LQR"])
    loop.run_round(S.load(path))
    r2 = S.load(path).history[-1]
    b2 = _by_branch(r2)
    assert set(b2) == {"PID", "LQR"} and r2.extra["strategy"] == how
    assert all(v["q"] is None for v in b2["PID"]) and all(v["kp"] is None for v in b2["LQR"])
    done = [p for r in S.load(path).history for p in r.proposals if p.state == "done"]
    assert len(done) == len(r1.proposals) + len(r2.proposals)


def test_a_branch_stopped_by_hand_and_by_the_rule(tmp_path):
    path = _study(tmp_path, strategy="pool", branches={"controller=LQR": {"stopped": True}})
    loop.run_round(S.load(path))
    assert set(_by_branch(S.load(path).history[0])) == {"PID"}
    s = S.load(path)
    s.next.extra["branches"] = {}
    s.next.extra["branch_rule"] = {"pct": 10, "rounds": 2}
    pts = [{"branches": {"controller=PID": 0.5, "controller=LQR": 2.0}}] * 2
    assert branches.apply_rule(s, pts, "min") == ["controller=LQR"]
    assert S.load(path).next.extra["branches"]["controller=LQR"]["stopped"]


def test_view_keeps_the_branch_only(tmp_path):
    s = S.load(_study(tmp_path))
    b = branches.view(s, [("controller", "LQR")])
    assert list(b.search.params) == ["q", "a"] and "options" not in b.extra


def test_my_optimizer_and_the_hand_envelope_per_branch(tmp_path):
    opt = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_envelope", "my_optimizer.py")
    path = _study(tmp_path, strategy="external", external={"command": [sys.executable, opt, "{{state}}", "{{out}}"]})
    loop.run_round(S.load(path))
    loop.run_round(S.load(path))
    s = S.load(path)
    assert s.history[-1].extra["strategy"] == "external"
    rdir = tmp_path / "next" / "round_2"
    assert (rdir / "optimizer_state_controller-PID.json").is_file() and (rdir / "optimizer_state_controller-LQR.json").is_file()
    assert set(_by_branch(s.history[-1])) <= {"PID", "LQR"} and s.history[-1].proposals
    # a new envelope by hand: each branch takes what is its own (kp for PID, q for LQR)
    loop.run_round(S.load(path), manual={"envelope": {"kp": "3, 4", "q": "50"}, "pick": {"how": "all"}})
    b = _by_branch(S.load(path).history[-1])
    assert S.load(path).history[-1].extra["strategy"] == "manual"
    assert {v["kp"] for v in b["PID"]} <= {3.0, 4.0} and {v["q"] for v in b["LQR"]} == {50.0}


def test_the_loop_measures_each_branch_and_drops_the_worse(tmp_path):
    path = _study(tmp_path, strategy="pool", branch_rule={"pct": 10, "rounds": 1}, stop={"max_rounds": 2})
    loop.run_until(S.load(path))
    pts = loop.points(S.load(path))
    assert set(pts[0]["branches"]) == {"controller=PID", "controller=LQR"}
    s = S.load(path)
    assert s.next.extra["branches"]["controller=LQR"]["stopped"]             # LQR's best is worse by more than 10 %
    assert set(_by_branch(s.history[-1])) == {"PID"}


def test_envelope_json_says_the_branch(tmp_path):
    path = _study(tmp_path, strategy="pool")
    s = S.load(path)
    s.launcher.extra["envelope"] = True
    loop.run_round(S.load(path))
    env = json.loads((tmp_path / "next" / "round_1" / "envelope.json").read_text())
    assert env["options"] == TREE
    lqr = [r for r in env["runs"] if r["controller"] == "LQR"]
    assert lqr and all(r["branch"] == "controller=LQR" and r["kp"] is None for r in lqr)


def test_the_space_counted_branch_by_branch(tmp_path):
    from svcore import run_pool
    s = S.load(_study(tmp_path))
    r = run_pool.summary(s, 5, {"how": "first", "n": 2})
    # PID: kp 5 x a 2 = 10; LQR: q 5 x a 2 = 10 - never kp x q
    assert r["sets"] == 20 and [b["sets"] for b in r["branches"]] == [10, 10]
    assert {p["name"]: p["count"] for p in r["params"]}["controller"] == 2
    assert r["pick"]["sets"] == 4 and {x["controller"] for x in r["pick"]["preview"]} == {"PID", "LQR"}
