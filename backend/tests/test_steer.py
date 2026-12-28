"""SWP-1: the next runs chosen by the limits and the goal together (svcore/steer.py, how_far.py, reach.py). What it reaches on
problems with a known answer is in test_steer_cases.py; here: what "far" means, what is unknown, words, the end of a space."""
import json
import math

import numpy as np
import pandas as pd
import pytest

from svcore import genetic, how_far, loop, next_sets, reach, steer
from svcore import study as S
from svcore import sweeps_common as C


def _study(limits, params, scenarios=None, outs=("y",), goal="cost", batch=8, **more):
    return S.from_dict(S.Study, {
        "version": 1, "name": "t", "shared": [{"name": n} for n in params],
        "tables": [{"id": "T1", "paths": ["x/*.csv"], "roles": {**{o: "output" for o in (*outs, "cost")}, **{k: "scenario" for k in scenarios or ()}},
                    "constraints": limits, "objective": {"expr": goal, "sense": "min"}}],
        "search": {"params": {n: {"text": t} for n, t in params.items()}}, "next": {"batch": batch, **more}})


def test_far_is_each_limit_on_its_own_scale_in_its_worst_scenario():
    rows = [{"a": a, "wind": w, "y": 10 * a + w, "z": 1000 * (5 - a), "cost": a} for a in range(1, 9) for w in (0, 4)]
    s = _study(["y < 20", "z < 0"], {"a": "1:1:8"}, {"wind": [0, 4]}, outs=("y", "z"))
    rk = C.rank(s, {"T1": pd.DataFrame(rows)}, detail=True)
    at = {r["values"]["a"]: r["away"] for r in rk["rows"]}
    assert at[3]["margins"] == [14.0, 2000.0] and at[3]["where"][0] == {"wind": 4}            # 34 against 20, in the wind
    assert at[6]["margins"] == [44.0, -1000.0]                                                # - : met, by so much
    ky, kz = (x["scale"] for x in rk["limits"])
    assert 20 < ky < 40 and 2000 < kz < 4000                                                  # what each changes by, not its unit
    assert at[3]["total"] == pytest.approx(math.hypot(14 / ky, 2000 / kz)) and at[6]["total"] == pytest.approx(44 / ky)
    assert "away" not in C.rank(s, {"T1": pd.DataFrame(rows)})["rows"][0]                     # the page's ranking is as it was


def test_a_run_with_no_result_is_unknown_not_far():
    rows = [{"a": float(a), "y": np.nan if a == 7 else 10.0 * a, "cost": float(a)} for a in range(1, 9)]
    s = _study(["y < 5"], {"a": "0:0.5:9"})
    rk = C.rank(s, {"T1": pd.DataFrame(rows)}, detail=True)
    away = next(r["away"] for r in rk["rows"] if r["values"]["a"] == 7)
    assert math.isnan(away["total"]) and away["failed"]
    said = reach.of(rk)
    assert said["unknown"] == 1 and said["meets"] == 0 and said["closest"]["values"] == {"a": 1.0}
    assert said["closest"]["limits"] == [{"limit": "y < 5", "by": 5.0, "far": pytest.approx(5 / rk["limits"][0]["scale"])}]


def test_the_scale_stays_the_first_rounds():
    m = np.concatenate([np.linspace(-50, 50, 12), np.full(30, 0.1)])[:, None]
    assert how_far.scales(m, np.r_[np.ones(12), np.full(30, 2)]) == how_far.scales(m[:12])
    assert how_far.spread(np.array([3.0, 3.0, 3.0])) == 3.0 and how_far.spread(np.array([np.nan])) == 1.0


def _run(rows, limit=5.0):
    return pd.DataFrame([{**r, "y": math.hypot(r["a"] - 8, r["b"] - 2) * 10, "cost": r["a"] + r["b"]} for r in rows])


def test_nothing_meets_the_limit_the_round_goes_towards_it_and_says_why():
    s = _study(["y < 5"], {"a": "0:0.5:10", "b": "0:0.5:10"})
    first = _run([{"a": a, "b": b} for a in (0.0, 3.0, 6.0) for b in (4.0, 7.0, 10.0)])
    out = next_sets.next_runs(s, {"T1": first})
    assert not out["exhausted"] and len(out["candidates"]) == 8
    towards = [c for c in out["candidates"] if c["reason"] == "limits"]
    assert len(towards) >= 5 and out["counts"]["limits"] == len(towards) and out["counts"]["explore"] >= 1
    why = towards[0]["why"]
    assert why["limit"] == "y < 5" and why["expected"] < why["now"] == pytest.approx(math.hypot(2, 2) * 10 - 5)
    assert why["from"] == {"a": 6.0, "b": 4.0} and "towards the limits (y < 5: 23.3 over in the closest so far" in towards[0]["note"]
    near = min(math.hypot(c["values"]["a"] - 8, c["values"]["b"] - 2) for c in towards)
    assert near < 2.5                                              # (the closest so far is 2.8 away)
    again = next_sets.next_runs(s, {"T1": first})
    assert [c["values"] for c in again["candidates"]] == [c["values"] for c in out["candidates"]]           # the same runs, the same answer


def test_a_word_is_a_value_like_any_other():
    s = _study(["y < 5"], {"mode": "slow, fast", "a": "0:1:10"})
    rows = [{"mode": m, "a": float(a), "y": abs(a - 6) + (0 if m == "fast" else 20), "cost": float(a)} for m in ("slow", "fast") for a in (0, 5)]
    out = next_sets.next_runs(s, {"T1": pd.DataFrame(rows)})
    words = [c["values"]["mode"] for c in out["candidates"]]
    assert words.count("fast") > len(words) / 2 and set(words) <= {"slow", "fast"}
    assert all(r["values"]["mode"] in ("slow", "fast") for r in out["runs"])
    # a condition on the inputs reads the word too, and round 1's grid takes it
    s.search.constraints = ["mode == 'fast'"]
    assert {c["values"]["mode"] for c in next_sets.next_runs(s, {"T1": pd.DataFrame(rows)})["candidates"]} == {"fast"}
    names, sets, _ = loop.start_sets(_study(["y < 5"], {"mode": "slow, fast", "a": "0:1:10"}))
    assert {x[names.index("mode")] for x in sets} == {"slow", "fast"}


def test_it_goes_on_to_the_last_combination_and_only_then_has_nothing():
    s = _study(["y < 5"], {"a": "1, 2, 3, 4", "b": "1, 2, 3"}, batch=5)
    rows = [{"a": 1.0, "b": 1.0}]
    seen = []
    for _ in range(4):
        out = next_sets.next_runs(s, {"T1": _run(rows)})
        seen.append(len(out["candidates"]))
        rows += [c["values"] for c in out["candidates"]]
    assert seen == [5, 5, 1, 0] and out["exhausted"]
    assert len({(r["a"], r["b"]) for r in rows}) == 12


def test_linked_values_stay_together():
    s = _study(["y < 5"], {"a": "0, 2, 4, 6, 8", "b": "10, 8, 6, 4, 2"})
    s.search.params["a"].extra["link"] = s.search.params["b"].extra["link"] = "g"
    out = next_sets.next_runs(s, {"T1": _run([{"a": 0.0, "b": 10.0}, {"a": 4.0, "b": 6.0}])})
    assert sorted((c["values"]["a"], c["values"]["b"]) for c in out["candidates"]) == [(2, 8), (6, 4), (8, 2)]


def test_a_big_round_is_chosen_in_seconds_and_each_combination_is_new():
    rng = np.random.default_rng(0)
    x = rng.random((600, 4))
    runs = steer.Runs(x, ((x - 0.6) ** 2).sum(1)[:, None] * 20 - 0.4, x.sum(1), ((x - 0.6) ** 2).sum(1) < 0.02, np.zeros(600, bool))
    s = _study(["y < 5"], {n: "0:0.01:1" for n in "abcd"})
    space = next_sets.Space(s, list("abcd"), x)
    import time
    t = time.perf_counter()
    got = steer.Steer(space, space.words, runs).choose(2048, set())
    assert len({p.x for p in got}) == 2048 and time.perf_counter() - t < 60


def test_the_genetic_parents_are_those_nearest_to_the_limits():
    def row(a, d, feasible=False, rank=None):
        return {"values": {"a": float(a)}, "feasible": feasible, "rank": rank, "away": {"total": d}, "tables": []}
    from svcore import run_pool
    pool = run_pool.Pool(["a"], [run_pool.Axis("a", np.arange(0.0, 10))], [[0]], [10])
    par, _ = genetic.parents(pool, [row(1, 3.0), row(2, math.nan), row(3, 0.5), row(4, 0.0, True, 1)])
    assert pool.values_of(par)["a"].tolist() == [4, 3, 1, 2]


def test_an_outside_optimizer_is_told_how_far(tmp_path):
    rows = [{"a": float(a), "y": np.nan if a == 7 else 10.0 * a, "cost": float(a), "wind": w} for a in range(1, 9) for w in (0, 1)]
    (tmp_path / "x").mkdir()
    pd.DataFrame(rows).to_csv(tmp_path / "x" / "t.csv", index=False)
    s = _study(["y < 5"], {"a": "0:0.5:9"}, {"wind": [0, 1]})
    s.path = str(tmp_path / "s.svstudy.json")
    told = json.loads(json.dumps(loop._state(s, 2, ["a"], 4), allow_nan=False))
    by = {r["values"]["a"]: r for r in told["runs"]}
    assert told["limits"][0]["limit"] == "y < 5" and by[1]["limits"][0]["by"] == 5.0 and by[1]["limits"][0]["in"]["wind"] in (0, 1)
    assert by[1]["distance"] == pytest.approx(5 / told["limits"][0]["scale"]) and by[1]["goals"] == [1.0] and by[1]["score"] is None
    assert by[7]["distance"] is None and by[7]["failed"] and not by[7]["holds"]


def test_no_solution_is_said_and_is_never_converged():
    def pts(*away, meets=0):
        return [{"round": k + 1, "meets": meets, "away": a, "best": None, "values": None, "runs": 5} for k, a in enumerate(away)]
    s = _study(["y < 5"], {"a": "0:1:9"})
    on = pts(3, 2, 1, 1, 1, 1, 1, 1, 1)
    assert reach.stuck(on) and loop.stop_reason(s, on, 9, 0.0) == "no_solution" and not loop.converged(on)
    assert not reach.stuck(on[:7]) and not reach.stuck(pts(3, 2, 1, 1, 1, 1, 1, 1, 0.5)) and not reach.stuck(pts(*[1] * 9, meets=1))
    s.next.extra["stop"] = {"max_rounds": 30, "converge_rounds": 2}                     # his own end: he said how long to look
    assert loop.stop_reason(s, on, 9, 0.0) is None


def test_each_round_says_how_many_meet_and_whether_the_nearest_came_nearer():
    def row(k, d, a, ok=False):
        return {"values": {"a": a}, "feasible": ok, "away": {"round": k, "total": d, "margins": [d * 2, -1.0], "far": [d, 0.0], "where": [{"wind": 4}, None]}}
    lim = [{"table": "T1", "limit": "y < 5", "scale": 2.0}, {"table": "T1", "limit": "z < 1", "scale": 1.0}]
    got = reach.of({"limits": lim, "rows": [row(1, 3.0, 1), row(1, 4.0, 2), row(2, 3.0, 3), row(3, 1.0, 4), row(3, math.nan, 5)]})
    assert [(r["round"], r["sets"], r["meets"], r["total"], r["nearer"]) for r in got["rounds"]] == [(1, 2, 0, 3.0, None), (2, 1, 0, 3.0, False), (3, 2, 0, 1.0, True)]
    assert got["closest"]["blocks"] == 0 and got["closest"]["limits"][0] == {"limit": "y < 5", "by": 2.0, "far": 1.0, "in": {"wind": 4}} and got["unknown"] == 1
    assert reach.of({"limits": [], "rows": [row(1, 3.0, 1)]}) is None


# ------------------------------------------------------------------ what a second reader found (2026-12-28)

def _away(limit, ys, params=None):
    s = _study([limit], params or {"a": "0:1:9"})
    rk = C.rank(s, {"T1": pd.DataFrame([{"a": float(i), "y": float(y), "cost": 1.0} for i, y in enumerate(ys)])}, detail=True)
    return rk, [next(r["away"]["margins"][0] for r in rk["rows"] if r["values"]["a"] == i) for i in range(len(ys))]


def test_a_combination_that_failed_in_one_scenario_is_not_near():
    rows = [{"a": float(a), "wind": w, "y": y, "cost": 1.0, "state": st} for a, w, y, st in
            [(2, 0, 1.0, "done"), (2, 1, np.nan, "failed"), (8, 0, 9.0, "done"), (8, 1, 9.0, "done"), (9, 0, 12.0, "done"), (9, 1, np.nan, "failed")]]
    s = _study(["y < 5"], {"a": "0:1:9"}, {"wind": [0, 1]})
    s.tables[0].roles["state"] = "ignore"
    rk = C.rank(s, {"T1": pd.DataFrame(rows)}, detail=True)
    away = {r["values"]["a"]: r["away"] for r in rk["rows"]}
    assert math.isnan(away[2]["total"]) and math.isnan(away[2]["margins"][0])          # met in one wind, not known in the other
    assert math.isnan(away[9]["total"]) and away[9]["margins"] == [7.0]                # broken in one is broken
    assert reach.of(rk)["closest"]["values"] == {"a": 8.0} and steer.order_of(next_sets.known_of(s, ["a"], {"T1": pd.DataFrame(rows)}).runs)[0] != 0


def test_every_kind_of_limit_says_how_far():
    assert _away("0 < y < 10", [-3, 4, 12])[1] == [3.0, -4.0, 2.0]
    assert _away("y < 5 or y > 9", [4, 6, 8, 12])[1] == [-1.0, 1.0, 1.0, -3.0]
    assert _away("not y > 3", [1, 5])[1] == [-2.0, 2.0]
    assert _away("y == 3", [3, 4, 5])[1] == [-1.5, 1.0, 2.0]
    rk, m = _away("y != 0", [0, 2])
    assert m == [1.0, -1.0] and rk["limits"][0]["flag"]
    # a strict limit exactly at its value is broken, and it is said so
    rk, m = _away("y < 1", [1, 1, 2])
    assert 0 < m[0] < 1e-6 and "y < 1: exactly at it" in " ".join(reach.lines(reach.of(rk)))


def test_the_genetic_round_keeps_its_size_when_every_run_failed(monkeypatch):
    s = _study(["y < 5"], {"a": "0:1:50", "b": "0:1:50"}, batch=10)
    f = {"T1": pd.DataFrame([{"a": float(i), "b": 1.0, "y": np.nan, "cost": np.nan} for i in range(5)])}
    rank = C.rank
    monkeypatch.setattr(next_sets, "rank", lambda st, fr=None, **k: rank(st, f, **k))
    assert len(genetic.next_sets(s, 2, ["a", "b"])[0]) == 10


def test_no_solution_is_said_again_only_after_as_many_rounds_more():
    pts = [{"meets": 0, "away": 1.0, "asked": "x"} for _ in range(9)]
    assert reach.stuck(pts)
    pts[-1]["stop"] = "no_solution"
    assert not reach.stuck([*pts, pts[0]]) and reach.stuck([*pts, *pts[:8]])
    assert not reach.stuck([*pts[:8], {"meets": 0, "away": 5.0, "asked": "another limit"}])


def test_narrow_conditions_and_a_log_range_are_searched_to_their_end():
    s = _study(["y < 5"], {"a": "0:0.01:100", "b": "0:0.01:100"})
    s.search.constraints = ["a == b"]
    out = next_sets.next_runs(s, {"T1": _run([{"a": 1.0, "b": 1.0}])})
    assert len(out["candidates"]) == 8 and all(c["values"]["a"] == c["values"]["b"] for c in out["candidates"])
    s = _study(["y < 5"], {"a": "log 1:1000000"}, batch=30)
    out = next_sets.next_runs(s, {"T1": pd.DataFrame([{"a": 10.0, "y": 7.0, "cost": 1.0}])})
    got = [c["values"]["a"] for c in out["candidates"]]
    assert len(got) == 30 and min(got) < 100 and max(got) > 1e5


def test_words_and_mistakes():
    from svcore.run_pool import mistyped, parse_values
    assert not any(mistyped(parse_values(x)) for x in ("soft, hard", "1, 2, auto", "2stroke, 4stroke"))
    assert all(mistyped(parse_values(x)) for x in ("20, 40x", "20 m, 40 m"))


@pytest.mark.parametrize("how", ["near", "genetic"])
def test_linked_ranges_stay_together_as_the_screen_writes_them(how, monkeypatch):
    s = _study(["y < 5"], {"a": "1:0.01:5", "b": "1:0.01:5"})
    for n in "ab":                                             # (bounds and a step beside the text)
        s.search.params[n] = S.SearchParam(min=1.0, max=5.0, step=0.01, extra={"text": "1:0.01:5", "link": "g"})
    f = {"T1": _run([{"a": v, "b": v} for v in (1.0, 2.5, 4.0)])}
    if how == "near":
        got = [c["values"] for c in next_sets.next_runs(s, f)["candidates"]]
    else:
        rank = C.rank
        monkeypatch.setattr(next_sets, "rank", lambda st, fr=None, **k: rank(st, f, **k))
        got = genetic.next_sets(s, 2, ["a", "b"])[0].to_dict("records")
    assert len(got) == 8 and all(x["a"] == x["b"] for x in got)


def test_the_best_it_goes_around_are_those_that_meet_the_limits():
    s = _study(["y < 25"], {"a": "0:0.5:10", "b": "0:0.5:10"})
    f = {"T1": _run([{"a": a, "b": b} for a in (0.0, 3.0, 6.0, 9.0) for b in (1.0, 4.0, 7.0, 10.0)])}
    met = int((f["T1"]["y"] < 25).sum())
    assert 0 < met < 5 and len(next_sets.next_runs(s, f)["around"]["of"]) == met
