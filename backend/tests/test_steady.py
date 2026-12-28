"""SWP-2: *is it steady?* (svcore/steady.py) - what a round around the best runs, and what its answer says."""

import pandas as pd
import pytest

from svcore import next_sets, steady
from svcore import study as S
from svcore import sweeps_common as C


def _study(params, **steady_):
    return S.from_dict(S.Study, {
        "version": 1, "name": "t", "shared": [{"name": n} for n in params],
        "tables": [{"id": "T1", "paths": ["x/*.csv"], "roles": {"y": "output", "cost": "output"}, "constraints": ["y < 10"], "objective": {"expr": "cost", "sense": "min"}}],
        "search": {"params": {n: {"text": t} for n, t in params.items()}}, "next": {"batch": 8, **({"steady": steady_} if steady_ else {})}})


def _run(rows):
    return pd.DataFrame([{**r, "y": r["a"] / 10 + 4 * abs(r["b"] - 1), "cost": 100 - r["a"]} for r in rows])


def _kn(s, rows):
    return next_sets.known_of(s, [p.name for p in s.shared], {"T1": _run(rows)})


GRID = [{"a": float(a), "b": b} for a in (20, 40, 60, 80, 96) for b in (0.5, 1.0, 1.5)]


def test_each_parameter_a_little_to_both_sides_then_together():
    s = _study({"a": "0:4:120", "b": "0:0.5:2"})
    got = steady.look(s, kn=_kn(s, GRID))
    assert got["values"] == {"a": 96.0, "b": 1.0} and got["change"] == {"a": 5.0, "b": pytest.approx(0.05)}        # 5 % of 96, a whole number stays whole
    alone = [x for x in got["sets"] if (x["a"] != 96) != (x["b"] != 1)]
    assert sorted((x["a"], round(x["b"], 3)) for x in alone) == [(91, 1), (96, 0.95), (96, 1.05), (101, 1)]
    assert len(got["sets"]) == 8 and any(x["a"] != 96 and x["b"] != 1 for x in got["sets"])                      # and the four corners


def test_a_word_and_a_typed_list_stay_and_a_tolerance_of_ones_own_wins():
    s = _study({"a": "0:4:120", "b": "0.5, 1, 1.5"})
    assert steady.look(s, kn=_kn(s, GRID))["still"] == ["b"]
    s = _study({"a": "0:4:120", "b": "0.5, 1, 1.5"}, pct=10, tol={"b": {"mode": "abs", "value": 0.2}})
    assert steady.look(s, kn=_kn(s, GRID))["change"] == {"a": 10.0, "b": 0.2}


def test_nothing_goes_past_the_range_or_a_condition():
    s = _study({"a": "0:4:96", "b": "0:0.5:2"})
    s.search.constraints = ["b <= 1"]
    got = steady.look(s, kn=_kn(s, [r for r in GRID if r["b"] <= 1]))
    assert all(x["a"] <= 96 and x["b"] <= 1 for x in got["sets"]) and got["sets"]


def _answered(s, rows):
    got = steady.look(s, kn=_kn(s, rows))
    S.add_round(s, S.Round(round=1, extra={"strategy": "steady", "steady": steady.record(got, ["a", "b"])}))
    every = _run([*rows, *got["sets"]])
    s2 = S.from_dict(S.Study, {**S.to_dict(s), "history": []})
    s2.history = s.history
    frames = {"T1": every}
    rk = C.rank(S.from_dict(S.Study, {**S.to_dict(s), "history": []}), frames, detail=True)
    return steady.answer(s2, rk), next_sets.known_of(S.from_dict(S.Study, {**S.to_dict(s), "history": []}), ["a", "b"], frames)


def test_the_answer_names_what_breaks_first_and_a_combination_that_bears_it():
    s = _study({"a": "0:4:120", "b": "0:0.5:2"})
    a, kn = _answered(s, GRID)
    # y = a / 10 + 4 |b - 1| < 10: a may grow by 4 of its 5
    assert not a["steady"] and a["of"] == 8 and 0 < a["holds"] < 8
    first = a["breaks"][0]
    assert first["column"] == "a" and first["limit"] == "y < 10" and first["by"] == pytest.approx(4.0) and first["at"] == pytest.approx(100.0)
    assert "a +4 (4.2 %) breaks y < 10" in " ".join(steady.lines(a))
    other = steady.instead(s, kn)
    assert other is not None and other["values"]["a"] < 96 and other["score"] > 4 and other["chance"] >= steady.SURE


def test_a_steady_best_says_so():
    s = _study({"a": "0:4:60", "b": "0:0.5:2"})
    a, _ = _answered(s, [r for r in GRID if r["a"] <= 60])
    assert a["steady"] and a["breaks"] == [] and a["holds"] == a["of"]


def test_nothing_that_meets_the_limits_nothing_to_check():
    s = _study({"a": "0:4:120", "b": "0:0.5:2"})
    assert steady.look(s, kn=_kn(s, [{"a": 120.0, "b": 1.5}]))["error"] == "no_best"


# ------------------------------------------------------------------ the round before *converged*

def _points(*best, check=()):
    return [{"round": i + 1, "values": {"a": b}, "best": b, "runs": 1, "goal": "g", **({"check": True} if i in check else {})} for i, b in enumerate(best)]


def test_converged_is_not_said_while_a_better_one_is_expected(monkeypatch):
    from svcore import loop, steer
    s = _study({"a": "0:4:120", "b": "0:0.5:2"})
    monkeypatch.setattr(next_sets, "rank", lambda st, fr=None, **k: C.rank(st, {"T1": _run(GRID)}, **k))
    pts = _points(5, 4, 4, 4)
    monkeypatch.setattr(steer.Steer, "promise", lambda self: 0.1)
    assert loop.check_due(s, pts)
    assert not loop.check_due(s, _points(5, *[4] * 8, check=range(3, 8)))                       # five such rounds, and no more
    monkeypatch.setattr(steer.Steer, "promise", lambda self: 0.0)
    assert not loop.check_due(s, pts)                                                            # nothing better is expected: it ends at once
    monkeypatch.setattr(steer.Steer, "promise", lambda self: 0.1)
    for stop in ({"check": False}, {"converge_pct": 1, "converge_rounds": 2}):                   # not wanted; said himself what is little
        s.next.extra["stop"] = stop
        assert not loop.check_due(s, pts)


def test_what_was_checked_is_said_while_the_best_stands():
    from svcore import loop
    s = _study({"a": "0:4:120", "b": "0:0.5:2"})
    for k in range(1, 6):
        S.add_round(s, S.Round(round=k, proposals=[S.Proposal(run_id=f"{k}{i}", table="T1", values={"a": float(k), "b": float(i)}) for i in range(3)]))
    assert loop.checked(s, _points(5, 4, 4, 4, 4, check=(3, 4))) == {"rounds": [4, 5], "sets": 6, "runs": 6}
    assert loop.checked(s, _points(5, 4, 4, 4, 3, check=(3, 4))) is None                         # the check found a better one
