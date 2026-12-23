"""Rule O: rows that are in two tables - the same results counted once whatever the source column says, other results as
chosen, a combination repeated inside one file never dropped; old recipes give what they gave."""
import json

import numpy as np
import pandas as pd
import pytest

from svcore import sweep
from svcore import table_match as M
from svcore.sweep.doubles import resolve

KEYS = ["Kp", "wind"]


def _t(rows, cols=("Kp", "wind", "miss")):
    return pd.DataFrame(rows, columns=list(cols))


A = _t([(1, 0, 5.0), (1, 5, 6.0), (2, 0, 7.0)])
B = _t([(1, 0, 5.0), (1, 5, 9.0), (3, 0, 8.0)])


def _c(parts, names=("A", "B"), keep="both", source="_source", **k):
    return sweep.combine(list(parts), list(names), "concat", source=source, doubles={"keys": KEYS, "keep": keep}, **k)


def _rows(df):
    return sorted(df[["Kp", "wind", "miss"]].itertuples(index=False, name=None))


def test_an_identical_row_with_the_source_column_on():
    assert len(sweep.combine([A, B], ["A", "B"], source="_source", dedupe=True)) == 5        # the checkbox, with the source on
    assert len(sweep.combine([A, B], ["A", "B"], source="_source")) == 6                     # a recipe of before
    d = _c([A, B])
    assert len(d) == 5 and list(d.columns) == ["Kp", "wind", "miss", "_source"]              # by itself, no choice needed


@pytest.mark.parametrize("keep, miss", [("both", [6.0, 9.0]), (["A"], [6.0]), (["B"], [9.0]), (["B", "A"], [9.0])])
def test_other_results_as_chosen(keep, miss):
    d = _c([A, B], keep=keep)
    at = d[(d["Kp"] == 1) & (d["wind"] == 5)]
    assert sorted(at["miss"]) == miss and len(d) == 3 + len(miss) + 0
    built = sweep.combine([A, B], ["A", "B"], doubles={"keys": KEYS, "keep": keep})           # without a source column too
    assert _rows(built) == _rows(d)


def test_what_is_said():
    p = sweep.combine_preview([A, B], ["A", "B"], source="_source", doubles={"keys": KEYS})
    d = p["doubles"]
    assert (d["both"], d["same"], d["other"]) == (2, 1, 1) and d["choices"] == ["A", "B"] and p["rows"] == 5
    assert d["said"][0]["text"] == "2 combinations are in both files: 1 with the same results, 1 with others."
    assert sweep.combine_preview([A, _t([(9, 9, 1.0)])], ["A", "B"], doubles={"keys": KEYS})["doubles"]["said"] == []
    apart = _c([A, B], keep="apart")
    assert len(apart) == 6
    with pytest.raises(sweep.SweepError, match="Keep which"):
        _c([A, B], keep=["C"])


def test_another_wind_is_never_double():
    d = _c([A, _t([(1, 7, 5.0), (2, 7, 7.0)])])
    assert len(d) == 5
    assert len(_c([A, _t([(1, 5.0)], ("Kp", "miss"))])) == 4                                  # a file that does not say its wind


def test_the_fuller_row_stays_and_nothing_only_one_has_is_lost():
    more = _t([(1, 0, 5.0, 3.0, "x"), (2, 0, 7.0, 4.0, None)], ("Kp", "wind", "miss", "time", "note")).assign(run_id=[70, 71])
    d = _c([A.assign(energy=[1.0, 2.0, 3.0], run_id=[1, 2, 3]), more]).set_index(["Kp", "wind"])
    assert len(d) == 3 and d.loc[(1, 0), "time"] == 3.0 and d.loc[(1, 0), "energy"] == 1.0 and d.loc[(2, 0), "time"] == 4.0
    assert np.isnan(d.loc[(1, 5), "time"])


def test_repeats_inside_one_file_are_samples():
    twice = _t([(1, 0, 5.0), (1, 0, 5.0), (2, 0, 7.0), (4, 0, 1.0), (4, 0, 1.0)])
    p = sweep.combine_preview([twice, B], ["A", "B"], doubles={"keys": KEYS})
    assert p["rows"] == 8 and p["doubles"]["inside"] == [{"name": "A", "rows": 2}] and p["doubles"]["repeats"] == 1
    assert len(_c([twice, B], keep=["B"])) == 8                                              # nothing of a repeated one is dropped
    assert len(_c([twice, B], dedupe=True)) == 5                                             # *Count equal rows once*


def test_three_tables_by_their_order():
    c = _t([(1, 5, 9.0), (2, 0, 1.0)])
    d = _c([A, B, c], ("A", "B", "C"), keep=["C", "A", "B"]).set_index(["Kp", "wind"])
    assert d.loc[(1, 5), "miss"] == 9.0 and d.loc[(2, 0), "miss"] == 1.0 and len(d) == 4      # B and C agree: C's word holds


def test_a_recipe_and_an_old_merge_open_again(tmp_path):
    for n, df in (("a.csv", A), ("b.csv", B)):
        df.to_csv(tmp_path / n, index=False)
    parts = [{"path": str(tmp_path / n)} for n in ("a.csv", "b.csv")]
    m = {"parts": parts, "names": ["a", "b"], "how": "concat", "source": "_source", "dedupe": False}
    assert len(sweep.build({"merge": m})) == 6 and len(sweep.build({"merge": {**m, "doubles": {"keys": KEYS, "keep": ["b"]}}})) == 4
    for prefer, n in (("new", 4), ("old", 4), ("both", 6)):
        assert len(sweep.build({**parts[0], "merged": [{**parts[1], "keys": KEYS, "prefer": prefer}]})) == n


def test_a_large_table_is_quick():
    rng = np.random.default_rng(1)
    big = pd.DataFrame({"Kp": np.arange(200_000) / 7, "wind": rng.integers(0, 5, 200_000), "miss": rng.random(200_000)})
    df = pd.concat([big.assign(s="A"), big.assign(s="B")], ignore_index=True)
    import time
    t0 = time.perf_counter()
    out, f = resolve(df, "s", KEYS)
    assert len(out) == 200_000 and f["same"] == 200_000 and time.perf_counter() - t0 < 20


def _joined_study(tmp_path):
    d = {"version": 1, "name": "x", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"miss": "output"}, "objective": {"expr": "miss", "sense": "min"}}],
         "shared": [{"name": "Kp"}], "search": {"params": {"Kp": {"text": "1, 2, 3"}}}, "start": {"grid": 3, "scenarios": {"T1": {"wind": [0, 5]}}}}
    p = str(tmp_path / "x.svstudy.json")
    for n, df in (("A.csv", A), ("B.csv", B)):
        df.to_csv(tmp_path / n, index=False)
    d, _said = M.apply(d, p, "A.csv", None, "join")
    said = M.check(d, p, "B.csv")["doubles"]
    assert (said["same"], said["other"]) == (1, 1) and said["choices"] == ["A", "new"]
    return M.apply(d, p, "B.csv", None, "join")[0], p


def test_the_joined_tables_of_a_study(tmp_path):
    d, p = _joined_study(tmp_path)
    df, said = M.joined(d, p)
    assert len(df) == 5 and said["other"] == 1
    d2 = M.keep(d, ["B"])
    assert d2["table_doubles"] == {"keep": ["B"]} and "table_doubles" not in d
    assert sorted(M.joined(d2, p)[0]["miss"]) == [5.0, 7.0, 8.0, 9.0]
    # B unticked: what the two shared is still there, A's
    assert _rows(M.joined(d2, p, without=["B"])[0]) == _rows(A)
    assert "table_doubles" not in M.keep(d2, "both") and "table_doubles" not in M.remove(d2, "B")
    with pytest.raises(M.MatchError, match="Keep which"):
        M.keep(d, ["C"])


def test_the_route(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app
    d, p = _joined_study(tmp_path)
    r = TestClient(app).post("/api/sweeps/table/doubles", json={"study": d, "study_path": p, "keep": ["A"]}).json()
    assert r["study"]["table_doubles"] == {"keep": ["A"]} and r["doubles"]["other"] == 1 and json.dumps(r)


def test_a_repeated_key_is_said_before_joining_side_by_side():
    from svcore.sweep.io import combine_preview
    a, b = pd.DataFrame({"k": [1, 1, 2], "x": [1.0, 2.0, 3.0]}), pd.DataFrame({"k": [1, 2], "y": [5.0, 6.0]})
    r = combine_preview([a, b], ["A", "B"], "join", ["k"])
    assert r["repeated"] == [{"name": "A", "rows": 1}] and r["rows"] == 2
    assert combine_preview([a, b], ["A", "B"])["repeated"] == []
