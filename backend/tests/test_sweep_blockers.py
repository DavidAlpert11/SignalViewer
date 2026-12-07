"""R48-A3: the Goal step's help on the whole table - each limit's blocking (how many sets hold were it the only one
dropped, the value at which the first of them holds) and each column's distribution (every run / every set)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore import sweep  # noqa: E402

ROLES = {"sc": "hold", "p": "param", "k": "param", "err": "output", "energy": "output"}


def _grid() -> pd.DataFrame:
    rng = np.random.default_rng(3)
    rows = []
    for p in (1.0, 2.0, 3.0, 4.0):
        for k in (0.1, 0.2, 0.3):
            for sc in ("a", "b", "c"):
                rows.append({"sc": sc, "p": p, "k": k, "err": 10 - 2 * p + rng.random(), "energy": 5 * p + 10 * k + rng.random()})
    return pd.DataFrame(rows)


def _brute(df, conds):
    """Per set: holds every condition in every scenario (the definition, row by row)."""
    out = {}
    for key, g in df.groupby(["p", "k"]):
        out[key] = [bool(((g[c["column"]] <= c["value"]) if c["op"] == "<=" else (g[c["column"]] >= c["value"])).all()) for c in conds]
    return out


def test_blockers_count_and_first_value_match_the_definition():
    df = _grid()
    conds = [{"column": "err", "op": "<=", "value": 3.5, "mode": "all"},       # needs a large p
             {"column": "energy", "op": "<=", "value": 12.0, "mode": "all"}]   # needs a small p: none holds both
    q = {"roles": ROLES, "conditions": conds}
    a = sweep.answer(sweep.prepare(df, q), q)
    assert a["counts"]["holding"] == 0
    per = _brute(df, conds)
    for i, c in enumerate(a["conditions"]):
        others = [k for k, oks in per.items() if all(ok for j, ok in enumerate(oks) if j != i)]
        assert c["dropHolds"] == len(others)
        # the first value at which one of them holds: the smallest of their largest runs ("at most")
        worst = [df[(df.p == k[0]) & (df.k == k[1])][conds[i]["column"]].max() for k in others]
        assert np.isclose(c["firstAt"], min(worst))
        # moved there, that limit lets exactly the first set through (and the others still hold)
        moved = [dict(x) for x in conds]
        moved[i]["value"] = c["firstAt"]
        assert sweep.answer(sweep.prepare(df, {**q, "conditions": moved}), {**q, "conditions": moved})["counts"]["holding"] >= 1


def test_blockers_at_least_and_one_of_and_or():
    df = _grid()
    conds = [{"column": "err", "op": ">=", "value": 9.0, "mode": "all"},        # needs p = 1 (err ~ 8..9)
             {"column": "k", "op": ">=", "value": 0.3, "mode": "all"}]
    q = {"roles": ROLES, "conditions": conds}
    a = sweep.answer(sweep.prepare(df, q), q)
    c0 = a["conditions"][0]
    # without the err limit: every set with k = 0.3 (4 of them); the first holds at the largest of their smallest runs
    assert c0["dropHolds"] == 4
    best = max(df[(df.p == p) & (df.k == 0.3)].err.min() for p in (1.0, 2.0, 3.0, 4.0))
    assert np.isclose(c0["firstAt"], best)
    # "any one of" the conditions: no blocking to tell
    qo = {**q, "combine": "or"}
    assert "dropHolds" not in sweep.answer(sweep.prepare(df, qo), qo)["conditions"][0]
    # a parameter among values: how many hold without it, no value to move to
    qi = {"roles": ROLES, "conditions": [{"column": "p", "in": [9]}, conds[1]]}
    ci = sweep.answer(sweep.prepare(df, qi), qi)["conditions"][0]
    assert ci["dropHolds"] == 4 and ci["firstAt"] is None


def test_distributions_on_every_run_and_every_set():
    from fastapi.testclient import TestClient
    from app.main import app
    df = _grid()
    df.loc[5, "err"] = 1e6                                      # one extreme run: it is counted, in the last bin
    c = TestClient(app)
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "grid.csv")
        df.to_csv(path, index=False)
        r = c.post("/api/sweep/open", json={"path": path}).json()
        e = c.post("/api/sweep/evaluate", json={"id": r["id"], "question": {"roles": ROLES}}).json()
    dist = e["dist"]
    assert dist["err"]["of"] == "runs" and sum(dist["err"]["counts"]) == len(df) == dist["err"]["n"]
    assert dist["err"]["hi"] == 1e6 and dist["err"]["counts"][-1] == 1
    assert dist["p"]["of"] == "sets" and sum(dist["p"]["counts"]) == 12 and dist["p"]["lo"] == 1.0 and dist["p"]["hi"] == 4.0
    assert "sc" not in dist
