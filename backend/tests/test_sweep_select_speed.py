"""PERF-3: the brush's selection on the whole table - the sets marked instead of np.unique, the rows built only
when asked (the count does not need them). Same answers as the code before, on random tables and filters."""
import os
import sys
import time
from types import SimpleNamespace

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from svcore.sweep.select import run_mask, selection  # noqa: E402


def _old(p, filters, sets=None):
    m = run_mask(p, filters, sets)
    chosen = np.unique(p.set_id[m]) if m.any() else np.zeros(0, dtype=np.int64)
    return {"sets": [int(x) for x in chosen], "rows": [int(x) for x in p.row_id[m]], "runs": int(m.sum())}


def _table(n, n_sets, seed):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"a": rng.normal(size=n), "b": rng.integers(0, 5, n).astype(float),
                       "c": rng.choice(["x", "y", "z"], n)})
    rows = np.sort(rng.choice(n * 2, n, replace=False))           # kept rows: not 0..n-1
    df.index = rows
    return SimpleNamespace(df=df, set_id=rng.integers(0, n_sets, n), n_sets=n_sets, row_id=rows)


def test_same_answers_as_before():
    for seed in range(6):
        p = _table(20_000, 300, seed)
        for filters, sets in [({}, None), ({"a": {"kind": "ranges", "ranges": [[-0.5, 0.25], [1.0, 9.0]]}}, None),
                              ({"b": {"kind": "values", "values": [1, 3]}, "c": {"kind": "labels", "labels": ["y"]}}, [1, 5, 7, 299]),
                              ({"a": {"kind": "ranges", "ranges": [[50, 60]]}}, None),           # nothing selected
                              ({}, [])]:
            want = _old(p, filters, sets)
            got = selection(p, filters, sets)
            assert got["sets"] == want["sets"] and got["rows"] == want["rows"] and got["runs"] == want["runs"]
            assert all(type(x) is int for x in got["sets"] + got["rows"][:5])
            lean = selection(p, filters, sets, rows=False)
            assert "rows" not in lean and lean["sets"] == want["sets"] and lean["runs"] == want["runs"]


def test_a_two_million_run_count_is_quick():
    p = _table(2_000_000, 200_000, 1)
    f = {"a": {"kind": "ranges", "ranges": [[-1.0, 1.0]]}}
    selection(p, f, rows=False)
    t = time.perf_counter()
    selection(p, f, rows=False)
    assert time.perf_counter() - t < 0.25                       # ~0.45 s before (np.unique and the rows list)
