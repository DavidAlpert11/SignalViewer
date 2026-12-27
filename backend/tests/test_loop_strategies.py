"""EV5: the next round chosen by - the next part of the envelope (pool + pick), near the best (the next-sets engine),
my optimizer (ask / tell: {{state}} -> {{out}}, snapped to the envelope, tried sets dropped), a new envelope by hand
(kept in the round's record) - and the loop's stop conditions (`next.stop`), the progress saying which one stopped it."""
import json
import os
import sys

import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as S

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OPT = os.path.join(ROOT, "examples", "run_envelope", "my_optimizer.py")
PROGRAM = r'''
import json, os, sys
p = json.load(open(sys.argv[1]))
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
open(p["out"], "w").write("a,b,y,run_id\n%s,%s,%s,%s\n" % (p["a"], p["b"], (p["a"] - 2.5) ** 2 + (p["b"] - 1) ** 2, p["run_id"]))
'''


def _study(tmp, **nxt):
    (tmp / "prog.py").write_text(PROGRAM)
    d = {"version": 1, "name": "ev5", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                  "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": "a"}, {"name": "b"}],
         "search": {"params": {"a": {"text": "0:0.5:5", "min": 0, "max": 5, "step": 0.5}, "b": {"text": "0:0.5:3", "min": 0, "max": 3, "step": 0.5}}},
         "start": {"grid": 3, "scenarios": {"T1": {}}, "pick": {"how": "spread", "n": 6}},
         "next": {"batch": 5, **nxt},
         "launcher": {"submit": [sys.executable, str(tmp / "prog.py"), "{{params_file}}"], "submit_mode": "run", "local_workers": 2,
                      "params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "b": {{b}}, "out": "{{results_file}}"}',
                      "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}}}
    path = tmp / "ev5.svstudy.json"
    path.write_text(json.dumps(d))
    return str(path)


def _sets(rnd):
    return {(p.values["a"], p.values["b"]) for p in rnd.proposals}


def test_the_next_part_of_the_envelope(tmp_path):
    path = _study(tmp_path, strategy="pool", pick={"how": "first", "n": 4})
    loop.run_round(S.load(path))
    loop.run_round(S.load(path))
    s = S.load(path)
    r2 = s.history[-1]
    assert r2.extra["strategy"] == "pool" and r2.extra["pick"] == {"how": "first", "n": 4} and len(r2.proposals) == 4
    assert not _sets(r2) & _sets(s.history[0])                    # never a set proposed before
    assert {p.reason for p in r2.proposals} == {"pool"}


def test_near_the_best_is_the_default(tmp_path):
    path = _study(tmp_path)
    loop.run_round(S.load(path))
    loop.run_round(S.load(path))
    assert S.load(path).history[-1].extra["strategy"] == "near"


def test_a_new_envelope_by_hand(tmp_path):
    path = _study(tmp_path)
    loop.run_round(S.load(path))
    loop.run_round(S.load(path), manual={"envelope": {"a": "2, 2.5, 3"}, "pick": {"how": "where", "where": "b <= 1"}})
    r2 = S.load(path).history[-1]
    assert r2.extra["strategy"] == "manual" and r2.extra["envelope"] == {"a": "2, 2.5, 3"}
    assert {a for a, _ in _sets(r2)} <= {2.0, 2.5, 3.0} and all(b <= 1 for _, b in _sets(r2))
    with pytest.raises(L.LauncherError, match="not a parameter"):
        loop.propose(S.load(path), manual={"envelope": {"c": "1"}, "pick": {"how": "all"}})


def test_the_hand_envelope_kept_in_next_runs(tmp_path):
    """SX2: the envelope edited in Next runs (next.manual) is the round's when the strategy is manual - from the app's
    *Next round* and from the command line alike; a parameter it does not name runs as in the space."""
    path = _study(tmp_path, strategy="manual", manual={"envelope": {"a": "1, 1.5", "b": ""}, "pick": {"how": "first", "n": 3}})
    loop.run_round(S.load(path))
    loop.run_round(S.load(path))
    r2 = S.load(path).history[-1]
    assert r2.extra["strategy"] == "manual" and r2.extra["envelope"] == {"a": "1, 1.5"} and r2.extra["pick"] == {"how": "first", "n": 3}
    assert len(r2.proposals) == 3 and {a for a, _ in _sets(r2)} <= {1.0, 1.5}
    assert S.load(path).search.params["a"].extra["text"] == "0:0.5:5"           # the space is not changed by the round


def test_my_optimizer_ask_and_tell(tmp_path):
    path = _study(tmp_path, strategy="external", external={"command": [sys.executable, OPT, "{{state}}", "{{out}}"]})
    loop.run_round(S.load(path))
    loop.run_round(S.load(path))
    s = S.load(path)
    r2 = s.history[-1]
    rdir = os.path.join(s.folder, r2.folder)
    state = json.load(open(os.path.join(rdir, "optimizer_state.json")))
    assert state["want"] == 5 and len(state["runs"]) == 6 and state["names"] == ["a", "b"] and len(state["tried"]) == 6
    assert r2.extra["strategy"] == "external" and 0 < len(r2.proposals) <= 5
    grid_a = {x * 0.5 for x in range(11)}
    assert all(a in grid_a for a, _ in _sets(r2)) and not _sets(r2) & _sets(s.history[0])


def test_my_optimizer_snapped_or_not(tmp_path):
    prog = tmp_path / "opt.py"
    prog.write_text("import sys, json\nopen(sys.argv[2], 'w').write(json.dumps([{'a': 1.26, 'b': 0.1}, {'a': 9, 'b': 2.9}]))\n")
    path = _study(tmp_path, strategy="external", external={"command": [sys.executable, str(prog), "{{state}}", "{{out}}"]})
    loop.run_round(S.load(path))
    loop.propose(S.load(path))
    assert _sets(S.load(path).history[-1]) == {(1.5, 0.0), (5.0, 3.0)}          # to the envelope's nearest values
    bad = tmp_path / "bad.py"
    bad.write_text("import sys\nsys.exit(4)\n")
    s = S.load(path)
    s.next.extra["external"] = {"command": [sys.executable, str(bad)]}
    S.save(s)
    with pytest.raises(L.LauncherError, match="exited with 4"):
        loop.propose(S.load(path))


@pytest.mark.parametrize("stop, why", [({"max_rounds": 2}, "max_rounds"), ({"max_runs": 8}, "max_runs"),
                                       ({"target": 0.3}, "target")])
def test_stop_conditions(tmp_path, stop, why):
    path = _study(tmp_path, strategy="pool", pick={"how": "first", "n": 3}, stop=stop)
    loop.run_until(S.load(path), max_rounds=6)
    p = loop.progress(S.load(path))
    assert p["state"] == why
    if why == "max_rounds":
        assert len(p["points"]) == 2
    if why == "target":
        assert p["best"]["score"] <= 0.3


def test_converged_by_a_share(tmp_path):
    path = _study(tmp_path, stop={"converge_rounds": 1, "converge_pct": 50, "max_rounds": 8})
    loop.run_until(S.load(path))
    p = loop.progress(S.load(path))
    assert p["state"] == "converged" and len(p["points"]) < 8


def test_the_study_after_these_rounds_fits_its_schema(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.load(open(os.path.join(ROOT, "docs", "dev", "study.schema.json"), encoding="utf-8"))
    path = _study(tmp_path, strategy="pool", pick={"how": "first", "n": 2}, stop={"max_rounds": 3, "target": 0.1},
                  external={"command": ["python", "x.py"], "snap": False})
    loop.run_round(S.load(path))
    loop.run_round(S.load(path))
    loop.run_round(S.load(path), manual={"envelope": {"a": "1, 2"}, "pick": {"how": "all"}})
    jsonschema.validate(json.load(open(path, encoding="utf-8")), schema)
