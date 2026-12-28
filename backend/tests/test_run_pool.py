"""EV1: the envelope as a pool (svcore/run_pool.py, /api/sweeps/pool, `study pool`, start.pick) - never listed out:
index <-> set, linked parameters, the conditions on the inputs, what is left after a round, the four ways to take
part of it, a continuous range, a pool of 10^10."""
import itertools
import json
import os

import numpy as np
import pytest
from study_clock import no_waiting  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from signalviewer.study import main as study_cli
from svcore import loop
from svcore import run_pool as R
from svcore import study as S


def _study(params, constraints=(), scenarios=None, folder=None):
    d = {"version": 1, "name": "pool", "tables": [{"id": "T1", "paths": ["T1/*.csv"], "roles": {"y": "output"},
                                                    "objective": {"expr": "y", "sense": "min"}}],
         "shared": [{"name": n} for n in params],
         "search": {"params": {n: ({"text": v} if isinstance(v, str) else v) for n, v in params.items()},
                    "constraints": list(constraints)},
         "start": {"grid": 3, "scenarios": {"T1": scenarios or {}}}}
    if folder is None:
        return S.loads(json.dumps(d))
    path = os.path.join(folder, "pool.svstudy.json")
    with open(path, "w") as f:
        json.dump(d, f)
    return S.load(path)


def test_the_values_as_typed_matlab_style():
    assert R.parse_values("1:1:4, 18") == [1, 2, 3, 4, 18]
    assert R.parse_values("0:0.5:1; 3") == [0, 0.5, 1, 3]
    assert R.parse_values("calm, gusty") == ["calm", "gusty"]
    with pytest.raises(R.PoolError, match="away from the end"):
        R.parse_values("5:1:1")


def test_index_and_set_are_one_to_one_in_product_order():
    s = _study({"a": "1, 2, 3", "b": "10:10:40", "c": "0, 1"})
    p = R.of_study(s)
    assert p.radix == [3, 4, 2] and p.count()["sets"] == 24
    idx = np.arange(24)
    df = p.values_of(p.digits_of(idx))
    assert [tuple(r) for r in df.itertuples(index=False)] == list(itertools.product([1, 2, 3], [10, 20, 30, 40], [0, 1]))
    assert (p.index_of(p.digits_of(idx)) == idx).all()


def test_linked_parameters_move_together_and_need_equal_counts():
    s = _study({"Kp": {"text": "1, 2, 3", "link": "g"}, "Ki": {"text": "0.1:0.1:0.3", "link": "g"}, "Kd": "5, 6"})
    p = R.of_study(s)
    assert p.radix == [3, 2] and p.count()["sets"] == 6
    df = p.pick("all")["sets"]
    assert sorted(zip(df.Kp, df.Ki)) == sorted([(1, 0.1), (2, 0.2), (3, 0.3)] * 2)
    with pytest.raises(R.PoolError, match="same number of values"):
        R.of_study(_study({"Kp": {"text": "1, 2", "link": "g"}, "Ki": {"text": "1, 2, 3", "link": "g"}}))


def test_conditions_on_the_inputs_and_scenarios_count_runs():
    s = _study({"a": "1:1:10", "b": "1:1:10"}, constraints=["a + b <= 10"], scenarios={"wind": [0, 5, 10]})
    c = R.of_study(s).count()
    assert c["sets"] == 45 and c["runs"] == 135 and not c["estimated"] and c["raw"] == 100


def test_the_four_ways_to_take_and_what_is_left(tmp_path):
    s = _study({"a": "1:1:10", "b": "1:1:10"}, constraints=["a != b"], folder=str(tmp_path))
    p = R.of_study(s)
    first = p.pick("first", 5)["sets"]
    assert list(zip(first.a, first.b)) == [(1, 2), (1, 3), (1, 4), (1, 5), (1, 6)]
    sp = p.pick("spread", 20)["sets"]
    assert len(sp) == 20 and len({tuple(r) for r in sp.itertuples(index=False)}) == 20 and (sp.a != sp.b).all()
    assert sp.equals(R.of_study(s).pick("spread", 20)["sets"])                     # deterministic
    assert sp.a.nunique() >= 8                                                      # spread over the range
    w = p.pick("where", None, "a == 3 and b > 7")["sets"]
    assert list(zip(w.a, w.b)) == [(3, 8), (3, 9), (3, 10)]
    assert len(p.pick("all")["sets"]) == 90
    # round 1 takes the first 5: they are no longer left, and never taken again
    s.start.extra["pick"] = {"how": "first", "n": 5}
    r = loop.start_round(s)
    assert r["candidates"] == 5 and s.history[0].extra["pick"] == {"how": "first", "n": 5}
    p2 = R.of_study(S.load(s.path))
    assert p2.count()["remaining"] == 85
    nxt = p2.pick("first", 2)["sets"]
    assert list(zip(nxt.a, nxt.b)) == [(1, 7), (1, 8)]


def test_a_continuous_range_has_no_count_and_only_spread_samples_it():
    s = _study({"a": "0:10", "b": "1, 2"})
    p = R.of_study(s)
    assert p.continuous == ["a"] and p.count()["sets"] is None
    with pytest.raises(R.PoolError, match="continuous"):
        p.pick("first", 3)
    sp = p.pick("spread", 8)["sets"]
    assert len(sp) == 8 and sp.a.between(0, 10).all() and sp.a.nunique() == 8


def test_a_pool_of_ten_billion_is_never_listed():
    s = _study({f"p{i}": "0:1:99" for i in range(5)}, constraints=["p0 + p1 < 150"])
    p = R.of_study(s)
    c = p.count()
    assert c["raw"] == 10 ** 10 and c["estimated"] and 0.8e10 < c["sets"] < 0.95e10
    assert len(p.pick("first", 100)["sets"]) == 100 and len(p.pick("spread", 100)["sets"]) == 100
    r = p.pick("where", 50, "p2 == 99 and p3 == 99 and p4 == 99")
    assert r["capped"] and r["checked"] == R.CHECK_CAP and len(r["sets"]) < 50
    with pytest.raises(R.PoolError, match="too many"):
        p.pick("all")


def test_the_route_and_the_command_line(tmp_path, capsys):
    s = _study({"Kd": "1:1:15, 18", "Kp": {"text": "1, 2", "link": "g"}, "Ki": {"text": "1, 5", "link": "g"}},
               scenarios={"wind": [0, 5, 10]}, folder=str(tmp_path))
    c = TestClient(app)
    r = c.post("/api/sweeps/pool", json={"study_path": s.path, "pick": {"how": "first", "n": 4}, "preview": 2}).json()
    assert r["sets"] == 32 and r["runs"] == 96 and r["combos"] == 3 and r["remaining"] == 32
    assert [p["count"] for p in r["params"]] == [16, 2, 2] and r["params"][1]["link"] == "g"
    assert r["pick"]["sets"] == 4 and r["pick"]["runs"] == 12 and len(r["pick"]["preview"]) == 2
    bad = c.post("/api/sweeps/pool", json={"study_path": s.path, "pick": {"how": "first"}})
    assert bad.status_code == 400 and "how many" in bad.json()["detail"]
    assert study_cli(["pool", s.path, "--pick", "spread", "--n", "3"]) == 0
    out = capsys.readouterr().out
    assert "32 combinations x 3 scenarios = 96 runs" in out and "Take spread 3: 3 combinations = 9 runs" in out


def test_a_start_block_with_only_a_pick_keeps_the_demos_scenarios():
    """The Sweeps page writes `start: {pick}` into a copy of the demo (whose scenarios are in its demo block): round 1
    still runs every scenario (it ran one per table before this was fixed)."""
    d = {"version": 1, "name": "d", "tables": [{"id": "A", "paths": ["A/*.csv"]}, {"id": "B", "paths": ["B/*.csv"]}],
         "shared": [{"name": "Kp"}], "search": {"params": {"Kp": {"min": 1, "max": 2, "step": 0.5}}},
         "demo": {"scenarios": {"A": {"wind": [0, 5]}, "B": {"mass": [2, 5], "wind": [0, 5]}}},
         "start": {"pick": {"how": "first", "n": 2}}}
    s = S.loads(json.dumps(d))
    assert s.start_plan().scenarios == d["demo"]["scenarios"] and s.start_plan().extra["pick"]["n"] == 2
    assert R.of_study(s).count() == {"sets": 3, "runs": 18, "remaining": 3, "remaining_runs": 18, "estimated": False, "raw": 3}


def test_every_line_of_the_rounds_log_is_kept_when_runs_say_theirs_at_once(tmp_path):
    """On Windows two that add to a file at one moment write over each other: a run's line was missing from submit.log (GitHub, 61 lines of which 60 came)."""
    import concurrent.futures as cf
    from svcore.launch import processes
    log = str(tmp_path / "submit.log")
    with cf.ThreadPoolExecutor(16) as pool:
        list(pool.map(lambda i: processes._note(log, f"line {i}\n"), range(800)))
    with open(log, encoding="utf-8") as f:
        assert sorted(f.read().split("\n")[:-1]) == sorted(f"line {i}" for i in range(800))
