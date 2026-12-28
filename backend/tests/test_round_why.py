"""SWP-1: the table of the runs says of each combination why it was chosen (`why` in loop.round_table, from the round's record)."""
import math

import pandas as pd

from svcore import loop, round_edit
from svcore import study as S


def _study(tmp_path, limits):
    pd.DataFrame([{"a": a, "b": b, "y": math.hypot(a - 8, b - 2) * 10, "cost": a + b} for a in (0.0, 3.0, 6.0) for b in (4.0, 7.0, 10.0)]).to_csv(
        tmp_path / "first.csv", index=False)
    s = S.from_dict(S.Study, {
        "version": 1, "name": "why", "shared": [{"name": "a"}, {"name": "b"}],
        "tables": [{"id": "T1", "paths": ["first.csv"], "roles": {"y": "output", "cost": "output"}, "constraints": limits,
                    "objective": {"expr": "cost", "sense": "min"}}],
        "search": {"params": {n: {"text": "0:0.5:10"} for n in "ab"}}, "next": {"batch": 6}})
    S.save(s, str(tmp_path / "why.svstudy.json"))
    return S.load(str(tmp_path / "why.svstudy.json"))


def test_each_row_of_the_next_round_says_why(tmp_path):
    s = _study(tmp_path, ["y < 5"])
    t = loop.round_table(s)
    assert t["kind"] == "new" and t["rows"] and all(r["why"]["kind"] in ("limits", "best", "edge", "explore") for r in t["rows"])
    towards = next(r["why"] for r in t["rows"] if r["why"]["kind"] == "limits")
    assert towards["limit"] == "y < 5" and towards["now"] > 0 and "values" not in towards
    # a value changed by hand is another combination: no reason for it; the others keep theirs
    s.next.extra[round_edit.KEY] = {"round": t["round"], "proposal": t["proposal"], "set": {"1": {"a": 9.5}}}
    rows = loop.round_table(s)["rows"]
    assert "why" not in rows[0] and rows[0]["changed"] == ["a"] and all("why" in r for r in rows[1:])


def test_a_run_added_by_hand_has_no_reason_and_an_old_record_no_column(tmp_path):
    r = S.Round(round=1, folder="", extra={"why": [{"values": {"a": 1}, "kind": "explore"}]}, proposals=[])
    s = _study(tmp_path, ["y < 5"])
    rows = [{"values": {"a": 1, "b": 2}}, {"values": {"a": 1, "b": 2}, "added": True}]
    s.shared = [S.from_dict(type(s.shared[0]), {"name": "a"})]
    assert [("why" in d) for d in loop._with_why(s, r, rows)] == [True, False]
    assert loop._with_why(s, S.Round(round=1, folder="", extra={}, proposals=[]), rows) == rows
