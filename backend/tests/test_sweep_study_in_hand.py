"""A study with rounds as it is in hand, not as its file was last saved: a round stopped, a value taken off, a limit changed. What Results says of
the next round is what Run sends; a run that did not come back is unknown everywhere, never one that fails."""
import json
import random

import numpy as np
import pytest
from fastapi.testclient import TestClient
from test_counted import study
from test_report_sweep_part import _expand

from app.main import app
from svcore import study as S
from svcore import typed_left
from svcore.sweep.analysis import map_for
from svcore.sweep.evaluate import answer, prepare
from svcore.sweep.from_study import conclusion_of_study, question_of_table
from svcore.sweep.transfer import transfer_spec

web = TestClient(app, base_url="http://127.0.0.1:8000")


def made(tmp, g):
    """Two rounds over two inputs; the second stopped: its last runs are in the table with no result."""
    rows, azs, cut = [], g.sample(range(0, 101, 10), 6), g.randint(2, 7)
    kinds = {a: g.choice((1, 2)) for a in azs}
    for r, some in ((1, azs[:3]), (2, azs[3:])):
        rows += [(r, a, w, g.randint(20, 60), "done") for a in some for w in (0, 5, 10)]
    rows = [(r, a, w, None, "not_run") if k >= len(rows) - cut else (r, a, w, m, s) for k, (r, a, w, m, s) in enumerate(rows)]
    s = study(tmp, rows, text="0:10:100", limits=("miss < 45",), columns={"kind": [kinds[a] for _, a, *_ in rows], "over": [None if m is None else m % 7 for *_, m, _ in rows]})
    d = json.loads((tmp / "t.svstudy.json").read_text())
    d["shared"].append({"name": "kind"})
    d["search"]["params"]["kind"] = {"text": "1, 2"}
    d["launcher"] = {"submit": ["prog", "{{params_file}}"]}
    d["next"]["strategy"] = "left"
    for h in d["history"]:
        for p in h["proposals"]:
            p["values"]["kind"] = kinds[p["values"]["az"]]
            p["state"] = "done" if p["state"] == "done" else "failed"
    (tmp / "t.svstudy.json").write_text(json.dumps(d))
    return S.load(str(tmp / "t.svstudy.json")), rows


@pytest.mark.parametrize("seed", range(8))
def test_what_is_said_is_of_the_study_in_hand(tmp_path, seed):
    from svcore import launcher
    g = random.Random(seed)
    s, rows = made(tmp_path, g)
    limit = g.choice((35, 45, 55))
    by = {}
    for _, a, _w, m, st in rows:
        by.setdefault(a, []).append(m if st == "done" else None)
    fails = {a for a, v in by.items() if any(m is not None and m >= limit for m in v)}
    holds = {a for a, v in by.items() if a not in fails and None not in v}
    open_ = set(by) - fails - holds
    # changed since it was saved: a limit, and values taken off
    hand = json.loads((tmp_path / "t.svstudy.json").read_text())
    hand["tables"][0]["constraints"] = [f"miss < {limit}"]
    hand["search"]["params"]["az"]["text"] = "0:20:100"
    now = S.loads(json.dumps(hand), s.path)
    table, q = question_of_table(now)
    q = {k: v for k, v in q.items() if k != "counting"}
    tid = web.post("/api/sweep/open", json={"path": launcher.whole_path(s, "T1")}).json()["id"]
    block = {"path": s.path, "table": "T1", "not_counted": [], "left_out": [], "gone_on_without": [2]}
    c = web.post("/api/sweep/conclusion", json={"id": tid, "question": {**q, "study": block}, "study": hand}).json()
    left = typed_left.left(now)
    assert left["sets"] != typed_left.left(s)["sets"]
    told = next((x for x in c["next"] if x["how"] == "left"), None)
    assert told is None or (told["sets"], told["runs"]) == (left["sets"], left["runs"]), (seed, told, left)
    assert told is not None or c["state"] == "missing", (seed, c["state"])
    # a run that did not come back: neither in nor out
    table, q = question_of_table(now)
    p = prepare(table, q)
    a = answer(p, q)
    d, az = a["data"], a["data"]["az"]
    said = {v for v, u in zip(az, d.get("#unknown", np.zeros(len(az)))) if u == 1}
    assert (said, {v for v, h in zip(az, d["#holds"]) if h == 1}) == (open_, holds), seed
    m = map_for(p, a, q, "az", "kind")
    for i, x in enumerate(m["xs"]):
        got = {r[i] for r in m["share"]} - {None}
        assert (got == set()) == (x in open_) and got <= ({1.0} if x in holds else {0.0}), (seed, x, got)
    r = transfer_spec(table, q, {"columns": ["kind"]})
    for o in r["options"]:
        mine = {x for x in by if table[table.az == x]["kind"].iloc[0] == o["value"]}
        assert (o["sets"], o["holding"], o["open"]) == (len(mine), len(mine & holds), len(mine & open_)), (seed, o["value"])
    # the report: each limit with every combination that breaks it, of those with every run back
    whole = {x: v for x, v in by.items() if None not in v}
    n = sum(any(y >= limit for y in v) for v in whole.values())
    assert conclusion_of_study(now)["breaking"] == {"n": n, "limits": [[f"miss < {limit}", n]] if n else []}, seed


def test_the_report_names_nothing_by_its_code(tmp_path):
    s, _ = made(tmp_path, random.Random(3))
    for lang in ("en", "he"):
        out = _expand({"study": {"study_path": s.path, "labels": {}}}, [], lang)[0]
        assert not any(x in out for x in ("{{", "min miss", "· left", "| worst |")), out


def test_no_word_of_likelihood_nobody_said(tmp_path):
    from app import sweep_decision
    s, _ = made(tmp_path, random.Random(5))
    table, q = question_of_table(s)
    for spec, order in (({"columns": ["wind"]}, False), ({"columns": ["wind"], "order": {"wind": [5, 0, 10]}}, True)):
        W = sweep_decision.said_in(transfer_spec(table, q, spec), "en")
        assert ("likely" in W["mostLikely"] + W["planLikely"] + W["question"] + W["tradeHint"]) == order


def test_design_choices_are_counted_branch_by_branch(tmp_path):
    from svcore import branches
    from svcore.sweep.conclude import space_of
    s, _ = made(tmp_path, random.Random(1))
    d = json.loads((tmp_path / "t.svstudy.json").read_text())
    d["shared"] = [{"name": n} for n in ("kind", "az", "el")]
    d["search"]["params"] = {"kind": {"text": "1, 2"}, "az": {"text": "0:10:50"}, "el": {"text": "1, 2, 3"}}
    d["options"] = {"column": "kind", "values": {"1": {"params": ["az"]}, "2": {"params": ["el"]}}}
    now = S.loads(json.dumps(d), s.path)
    assert branches.tree(now)
    import pandas as pd
    got = space_of(now, pd.DataFrame({"kind": [1.0, 1.0, 2.0], "az": [0.0, 10.0, np.nan], "el": [np.nan, np.nan, 3.0]}))
    assert (got.sets, got.inside) == (6 + 3, 3)                                                   # never 2 x 6 x 3
