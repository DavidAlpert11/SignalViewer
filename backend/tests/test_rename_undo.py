"""A column renamed in the middle of a study, a round run, and the rename undone (a second signer, 2026-12-25): the round's rows were under the
name of that day, so half the study lost its input - best 9.6 where the truth is 5.6, "4 of 8" for 8 of 16, and no warning."""
import json

import pandas as pd
import pytest
from test_results_kept import _study

from svcore import launcher as L
from svcore import loop, sweeps_common
from svcore import study as S


def _rename(path, was, now, own="a"):
    """As Columns writes it (setup.ts renameColumn, a study that has runs): the study's name; the files and the command keep theirs."""
    d = json.loads(open(path).read())
    d["shared"] = [{**p, "name": now if p["name"] == was else p["name"]} for p in d["shared"]]
    d["search"]["params"] = {now if k == was else k: v for k, v in d["search"]["params"].items()}
    t = d["tables"][0]
    t.pop("rename", None)
    if now != own:
        t["rename"] = {own: now}
    open(path, "w").write(json.dumps(d))


def _truth(path, name):
    s = S.load(path)
    t = pd.read_csv(L.whole_table(s, "T1"))
    assert name in t.columns and t[name].notna().all() and len(t) == 3 * len(s.history), t
    assert not {"a", "load", "payload"} - {name} & set(t.columns), list(t.columns)
    assert (t["y"] == t[name] * 2).all()                                                    # each result at its own input
    r = sweeps_common.rank(s)
    assert {tuple(x["values"]) for x in r["rows"]} == {(name,)} and r["counts"]["values"] == t[name].nunique(), r["counts"]
    assert r["rows"][0]["values"][name] == t[name].min() and r["rows"][0]["score"] == t["y"].min()
    assert all(set(p.values) <= {name, "a"} for h in s.history for p in h.proposals)
    return t


@pytest.mark.parametrize("kept", [True, False])
def test_a_rename_and_its_undo_reach_every_round(tmp_path, kept):
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "mended").write_text("")
    loop.run_round(S.load(path))
    _truth(path, "a")
    _rename(path, "a", "payload")
    _truth(path, "payload")                                                                 # at once, before another round
    loop.run_round(S.load(path))
    _truth(path, "payload")
    if not kept:                                                                            # a round sent before its names were kept with it
        d = json.loads(open(path).read())
        for r in d["history"]:
            r.pop("names", None)
        open(path, "w").write(json.dumps(d))
    _rename(path, "payload", "a")                                                           # Undo
    _truth(path, "a")
    loop.run_round(S.load(path))
    t = _truth(path, "a")
    assert t["a"].nunique() == 9                                                            # nothing was run twice for the study had "forgotten" it
    _rename(path, "a", "load")                                                              # another name again
    _truth(path, "load")
