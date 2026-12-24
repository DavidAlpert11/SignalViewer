"""An input that a design choice has not (kp of a PID is empty for an LQR) is a value like any other: such a combination is found again - it
could not be chosen (HTTP 400 "No combination ... was run"), and *What if* the wind is another said that none of them had a result there."""
import numpy as np
import pandas as pd
import pytest

from svcore.sweep.conclusion import conclusion, decide, find_set, what_if
from svcore.sweep.evaluate import answer, prepare


def rows():
    out = []
    for wind in (0, 5, 10):
        out += [["PID", kp, np.nan, "none", wind, 3 + kp / 10 + wind / 10] for kp in (1.0, 2.0, 3.0)]
        out += [["LQR", np.nan, r, None, wind, 2 + r + wind / 10] for r in (0.1, 0.2, 0.4)]
    return pd.DataFrame(out, columns=["controller", "kp", "r", "filter", "wind", "energy"])


Q = {"roles": {"controller": "param", "kp": "param", "r": "param", "filter": "param", "wind": "hold", "energy": "output"}, "goal": {"column": "energy", "direction": "min"},
     "conditions": [{"column": "energy", "op": "<=", "value": 9}]}


TREE = {"column": "controller", "values": {"PID": {"params": ["kp", "filter"]}, "LQR": {"params": ["r"]}}}


@pytest.mark.parametrize("strict", [False, True])
@pytest.mark.parametrize("assume", [{}, {"wind": 5}])
def test_every_combination_can_be_chosen_and_asked_about(assume, strict):
    q = {**Q, "assume": assume, **({"strict": True, "options": TREE} if strict else {})}
    p = prepare(rows(), q)
    a = answer(p, q)
    c = conclusion(p, a, q)
    assert c["best"]["values"]["controller"] == "LQR"
    for i in range(p.n_sets):
        values = {k: None if v is None or v != v else v for k, v in ((k, a["data"][k][i]) for k in p.params)}      # as the page sends it: null
        assert find_set(p, a, values) == i
        assert decide(p, a, q, values)["goal"] == pytest.approx(a["data"]["#goal"][i])
    if assume:
        for wind in (0, 10):
            w = what_if(p, a, q, "wind", wind)
            assert w["said"]["code"] != "assume_unrun" and all(x["run"] and x["holds"] for x in w["values"][0]["places"]), w


def test_in_a_study_with_rounds(tmp_path):
    """The same of a study that ran: asked about at another wind, the best is judged by its own limits - not failed for the input it has not."""
    import json

    from svcore import launcher
    from svcore import study as S
    from svcore.sweep.from_study import question_of_table
    d = rows()
    d["run_id"], d["round"], d["state"] = [f"r{i}" for i in range(len(d))], 1, "done"
    (tmp_path / "next" / "round_1").mkdir(parents=True)
    d.to_csv(tmp_path / "next" / "collected_T1.csv", index=False)
    (tmp_path / "next" / "round_1" / "submit.json").write_text(json.dumps({"ended": {"reason": "finished"}}))
    names = ["controller", "kp", "filter", "r"]
    props = [{"run_id": x.run_id, "table": "T1", "values": {c: None if pd.isna(x[c]) else x[c] for c in [*names, "wind"]}, "reason": "start", "state": "done"} for _, x in d.iterrows()]
    (tmp_path / "t.svstudy.json").write_text(json.dumps({"version": 1, "name": "t", "tables": [{"id": "T1", "paths": ["next/collected_T1.csv"], "constraints": ["energy <= 9"],
        "roles": {"wind": "scenario", "energy": "output"}, "objective": {"expr": "energy", "sense": "min"}}], "shared": [{"name": n} for n in names],
        "options": TREE, "start": {"scenarios": {"T1": {"wind": [0, 5, 10]}}}, "history": [{"round": 1, "folder": "next/round_1", "proposals": props}]}))
    s = S.load(str(tmp_path / "t.svstudy.json"))
    q = question_of_table(s)[1]
    p = prepare(pd.read_csv(launcher.whole_path(s, "T1")), q)
    a = answer(p, q)
    c = conclusion(p, a, q, s, s.tables[0])
    assert c["best"]["values"]["controller"] == "LQR" and q["options"]
    for wind in (0, 10):
        w = what_if(p, a, q, "wind", wind, s, s.tables[0])
        assert all(x["run"] and x["holds"] for x in w["values"][0]["places"]), (wind, w["said"])
