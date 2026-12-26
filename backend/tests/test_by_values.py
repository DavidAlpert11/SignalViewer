"""What a person picked is a combination, or a run, by its values - never its place: the exports, and a study's own edits of single runs."""
import pandas as pd
import pytest

from svcore import sweep
from svcore.sweep.by_values import placed, runs_at
from svcore.sweep.conclusion import conclusion
from svcore.sweep.evaluate import answer, prepare


def _df():
    return pd.DataFrame([(a, b, w, 10. * a + w + len(b)) for a in (.1, .2, .3) for b in ("x", "yy") for w in (0, 5)], columns=["a", "b", "wind", "y"])


ROLES = {"a": "param", "b": "param", "wind": "hold", "y": "output"}
Q = {"roles": ROLES, "goal": {"column": "y", "direction": "min"}, "conditions": []}


def test_an_export_finds_its_combinations_again():
    import numpy as np
    df = _df()
    p = prepare(df, Q)
    values = {"a": [float(np.float32(.3)), .1], "b": ["x", "yy"]}          # (the page has 32 bits of a number)
    at = placed(p, [4, 1], values)
    assert at == [4, 1]
    more = pd.concat([pd.DataFrame([(.05, "x", 0, 1.)], columns=df.columns), df], ignore_index=True)         # a row added on top: every number moved
    q = prepare(more, Q)
    at = placed(q, [4, 1], values)
    assert [(q.df["a"].iloc[q.first_row[i]], q.df["b"].iloc[q.first_row[i]]) for i in at] == [(.3, "x"), (.1, "yy")]
    with pytest.raises(sweep.QuestionError, match=r"1 of the 2 combinations are not in the table any more: a 0.3\S*, b x\. Nothing was written"):
        placed(prepare(df[df.a < .3], Q), [4, 1], values)


def _said(df, q):
    p = prepare(df, q)
    a = answer(p, q)
    return p, a, [x["text"] for x in conclusion(p, a, q)["noticed"]]


def test_a_fixed_value_and_a_run_left_out_follow_their_run():
    df = _df()
    run = runs_at(df, [3, 11, 99])
    assert set(run) == {"3", "11"}
    q = {**Q, "cells": [{"row": 3, "column": "y", "value": 77., "run": run["3"]}], "exclude": [11], "excludeRuns": {"11": run["11"]}}
    p, a, said = _said(df, q)
    assert p.df["y"].max() == 77 and len(p.df) == 11 and said == []
    moved = df.iloc[::-1].reset_index(drop=True)                          # the same runs, in another order
    p, a, said = _said(moved, q)
    hit = p.df[p.df.y == 77].iloc[0]
    assert (hit.a, hit.b, hit.wind) == (.1, "yy", 5) and not ((p.df.a == .3) & (p.df.b == "yy") & (p.df.wind == 5)).any() and said == []
    gone = df.drop(index=[3, 11]).reset_index(drop=True)                  # neither is there: nothing is guessed, and it is said
    p, a, said = _said(gone, q)
    assert len(p.df) == 10 and p.df["y"].max() < 77 and "fixed" not in (a.get("computed_on") or {})
    assert said == ["A value fixed by hand is not used: its run is not in the table any more (a 0.1, b yy, wind 5)",
                    "A run that was left out is not in the table any more (a 0.3, b yy, wind 5)"]


def test_a_study_of_before_opens_and_says_what_it_knows_by_its_row_only():
    df = _df()
    q = {**Q, "cells": [{"row": 3, "column": "y", "value": 77.}, {"row": 50, "column": "y", "value": 1.}], "exclude": [11, 60]}
    p, _, said = _said(df, q)
    assert len(p.df) == 11 and p.df["y"].max() == 77
    assert said == ["A value fixed by hand is not used: its run is not in the table any more (#50)",
                    "A value fixed by hand was kept by its row number only: if the table changed since, it may be of another run (it is now of a 0.1, b yy, wind 5). Check it in Table tools",
                    "A run that was left out is not in the table any more (#60)",
                    "A run is left out by its row number only: if the table changed since, it may be another run (it is now a 0.3, b yy, wind 5)"]


def test_the_routes(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app, base_url="http://127.0.0.1:8000")
    f = tmp_path / "t.csv"
    _df().to_csv(f, index=False)
    tid = c.post("/api/sweep/open", json={"path": str(f)}).json()["id"]
    assert c.post("/api/sweep/runs-at", json={"id": tid, "rows": [3]}).json()["runs"]["3"] == {"a": .1, "b": "yy", "wind": 5, "y": 8.0}
    at = {"id": tid, "question": Q, "sets": [0], "values": {"a": [.2], "b": ["yy"]}}         # (the number is another one's: the values win)
    out = tmp_path / "o.csv"
    for route, more in (("export", {}), ("export-rows", {}), ("export-sets", {"columns": ["a", "b", "#goal"]})):
        r = c.post(f"/api/sweep/{route}", json={**at, **more, "path": str(out)})
        assert r.status_code == 200, r.text
        got = pd.read_csv(out, comment="#")
        assert set(got["a"]) == {.2} and set(got["b"]) == {"yy"}, (route, got)
        out.unlink()
        r = c.post(f"/api/sweep/{route}", json={**at, **more, "values": {"a": [.9], "b": ["yy"]}, "path": str(out)})
        assert r.status_code == 400 and "not in the table any more" in r.text and not out.exists(), route
