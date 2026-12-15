"""SK: what does not depend on the goal or its limits is worked out once per prepared table (owner, 2026-12-15: on
2 million runs every new limit aggregated every output again). The same numbers as the code before - the aggregates
per set, the stability per set - and a new limit, or another view asking the same question, does not redo them."""
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import sweep  # noqa: E402
from svcore.sweep import evaluate as ev  # noqa: E402
from svcore.sweep.derived import set_aggregate  # noqa: E402
import svcore.sweep.grid as grid_mod  # noqa: E402
from svcore.sweep.grid import Grid, stability  # noqa: E402


def _table(n=6000, seed=0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"a": rng.integers(0, 6, n), "b": rng.choice([0.5, 1.0, 2.0, 4.0], n), "c": rng.choice(["x", "y"], n),
                       "wind": rng.integers(0, 3, n), "err": rng.normal(size=n), "lvl": rng.integers(-5, 5, n),
                       "gap": rng.normal(size=n)})
    df.loc[rng.choice(n, n // 10, replace=False), "gap"] = np.nan     # empty results are left out, as pandas does
    df.loc[3, "err"] = np.inf
    df = df[~((df.a == 5) & (df.b == 4.0))]                           # a hole in the grid
    return df.reset_index(drop=True)


ROLES = {"a": "param", "b": "param", "c": "param", "wind": "hold", "err": "output", "lvl": "output", "gap": "output"}


def test_set_values_as_set_aggregate():
    df = _table()
    p = sweep.prepare(df, {"roles": ROLES})
    for col in ("err", "lvl", "gap"):
        for op in ev._FAST_OPS:
            want = set_aggregate(df[col], p.set_id, p.n_sets, op)
            np.testing.assert_allclose(ev._set_values(p, col, op), want, rtol=1e-9, atol=1e-12, equal_nan=True)
    df2 = df.copy()
    df2.loc[df2.a == 0, "gap"] = np.nan                               # sets with no result at all: NaN, count 0
    p2 = sweep.prepare(df2, {"roles": ROLES})
    for op in ev._FAST_OPS:
        np.testing.assert_allclose(ev._set_values(p2, "gap", op), set_aggregate(df2["gap"], p2.set_id, p2.n_sets, op),
                                   rtol=1e-9, equal_nan=True)


def _stability_before(g, holds):
    """stability() as it was (a loop over the sets): the reference."""
    n = len(g.values)
    share, tol = np.full(n, np.nan), np.full(n, np.nan)
    for s in range(n):
        nb = g.neighbours(s)
        if nb:
            share[s] = float(np.mean([holds[t] for t, _, _ in nb]))
        if not holds[s]:
            continue
        steps = []
        for j, num in enumerate(g.numeric):
            if not num or len(g.levels[j]) < 2:
                continue
            for d in (-1, 1):
                if not 0 <= g.idx[s][j] + d < len(g.levels[j]):
                    continue
                k, cur = 0, list(g.idx[s])
                while True:
                    cur[j] += d
                    t = g.at.get(tuple(cur))
                    if t is None or not holds[t]:
                        break
                    k += 1
                steps.append(k)
        if steps:
            tol[s] = float(min(steps))
    return share, tol


@pytest.mark.parametrize("seed", range(5))
def test_stability_as_before(seed, monkeypatch):
    rng = np.random.default_rng(seed)
    pts = pd.DataFrame({"x": rng.integers(0, 7, 400).astype(float), "y": rng.choice([1.0, 2.0, 5.0], 400),
                        "t": rng.choice(["A", "B"], 400), "one": np.full(400, 3.0)}).drop_duplicates()
    pts = pts.sample(frac=0.8, random_state=seed)                     # holes: neighbours that were not run
    g = Grid(None, pts)
    holds = (rng.random(len(pts)) < 0.6).astype(float)
    got, want = stability(g, holds), _stability_before(g, holds)
    np.testing.assert_allclose(got[0], want[0], equal_nan=True)
    np.testing.assert_array_equal(got[1], want[1])
    # a grid too big to number its places: the same answers by the slower lookup
    monkeypatch.setattr(grid_mod.math, "prod", lambda dims: 2 ** 63)
    np.testing.assert_array_equal(stability(Grid(None, pts), holds)[1], want[1])


def test_a_new_limit_does_not_aggregate_again(monkeypatch):
    df = _table()
    q = {"roles": ROLES, "goal": {"column": "err", "direction": "min"}, "conditions": [{"column": "lvl", "op": "<=", "value": 3}]}
    p = sweep.prepare(df, q)
    first = sweep.answer(p, q)
    calls = []
    real = ev.set_aggregate
    monkeypatch.setattr(ev, "set_aggregate", lambda *a, **k: calls.append(a[3]) or real(*a, **k))
    q2 = {**q, "conditions": [{"column": "lvl", "op": "<=", "value": 1}, {"column": "gap", "op": ">=", "value": -1}]}
    again = sweep.answer(p, q2)
    assert calls == []
    fresh = sweep.answer(sweep.prepare(df, q2), q2)                   # the same numbers as from a new table
    for name, v in fresh["data"].items():
        if name == "c":                                               # the text parameter
            assert list(again["data"][name]) == list(v)
            continue
        np.testing.assert_allclose(np.asarray(again["data"][name], float), np.asarray(v, float), equal_nan=True, err_msg=name)
    assert again["counts"] == fresh["counts"] and again["conditions"] != first["conditions"]


def test_views_share_the_answer(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.routes import sweep as routes
    df = _table(2000)
    df.loc[3, "err"] = 0.0                                            # JSON has no inf
    c = TestClient(app)
    tid = c.post("/api/sweep/open-rows", json={"name": "t", "columns": list(df.columns),
                                                 "rows": df.astype(object).where(df.notna(), None).values.tolist()}).json()["id"]
    q = {"roles": ROLES, "goal": {"column": "err", "direction": "min"}, "conditions": [{"column": "lvl", "op": "<=", "value": 3}],
         "combine": "and", "objectives": []}                          # as the page sends it (wireQuestion)
    n = []
    real = routes.sweep.answer
    monkeypatch.setattr(routes.sweep, "answer", lambda p, qq: n.append(1) or real(p, qq))
    e = c.post("/api/sweep/evaluate", json={"id": tid, "question": q}).json()
    m = c.post("/api/sweep/map", json={"id": tid, "question": q, "x": "a", "y": "b"})
    v = c.post("/api/sweep/variants", json={"id": tid, "question": q, "variants": [
        {"goal": q["goal"], "conditions": q["conditions"], "combine": "and", "objectives": []},
        {"goal": q["goal"], "conditions": [], "combine": "and", "objectives": []}]}).json()
    assert m.status_code == 200 and len(n) == 2                       # the second goal only
    assert v["variants"][0]["holding"] == e["counts"]["holding"]
    bad = c.post("/api/sweep/variants", json={"id": tid, "question": q, "variants": [
        {"goal": None, "conditions": [{"column": "nope", "op": "<=", "value": 1}], "combine": "and", "objectives": []}]}).json()
    assert "nope" in bad["variants"][0]["error"]


def test_a_stopped_job_stops_between_the_parts():
    """A newer limit stops the answer to the one before (owner, 2026-12-15): the answer checks between its parts."""
    from svcore.load_common import LoadCancelled, set_progress_context
    df = _table()
    q = {"roles": ROLES, "goal": {"column": "err", "direction": "min"}, "conditions": [{"column": "lvl", "op": "<=", "value": 3}]}
    p = sweep.prepare(df, q)
    asked = []
    set_progress_context(None, lambda: asked.append(1) or len(asked) > 2)   # stopped at the third check: after the outputs
    try:
        with pytest.raises(LoadCancelled):
            sweep.answer(p, q)
        with pytest.raises(LoadCancelled):
            sweep.prepare(df, q)
    finally:
        set_progress_context(None, None)
    assert set(p.aggs) == {("err", "mean"), ("lvl", "mean"), ("gap", "mean")}   # what was done stays kept
    np.testing.assert_allclose(sweep.answer(p, q)["data"]["#rank"], sweep.answer(sweep.prepare(df, q), q)["data"]["#rank"],
                               equal_nan=True)


def test_an_evaluate_job_is_stopped():
    import time
    from fastapi.testclient import TestClient
    from app.main import app
    rng = np.random.default_rng(1)
    n = 400_000
    df = pd.DataFrame({"a": rng.integers(0, 40, n), "b": rng.integers(0, 40, n), "w": rng.integers(0, 4, n)})
    for j in range(25):
        df[f"o{j}"] = rng.normal(size=n)
    roles = {"a": "param", "b": "param", "w": "hold", **{f"o{j}": "output" for j in range(25)}}
    c = TestClient(app, base_url="http://127.0.0.1")
    from app.routes import sweep as routes
    tid = routes._register(df, "", "big", time.perf_counter())["id"]
    q = {"roles": roles, "conditions": [{"column": "o1", "op": "<=", "value": 1}]}
    jid = c.post("/api/jobs", json={"kind": "sweepCall", "body": {"call": "evaluate", "body": {"id": tid, "question": q}}}).json()["id"]
    assert c.post(f"/api/jobs/{jid}/cancel").json()["cancelled"] is True
    for _ in range(500):
        j = c.get(f"/api/jobs/{jid}").json()
        if j["state"] != "running":
            break
        time.sleep(0.01)
    assert j["state"] == "cancelled" and j["result"] is None
    q2 = {**q, "conditions": [{"column": "o1", "op": "<=", "value": 0.5}]}           # the newer question answers
    e = c.post("/api/sweep/evaluate", json={"id": tid, "question": q2}).json()
    assert e["counts"]["sets"] == 1600
