"""W5 (people test, round 2, row 1: payload's file was dropped when its kind changed, and the program was sent `payload 80`):
what a column carries - its values as typed, file, link, limits, the value assumed or preferred - survives every change of
its kind (svcore/study_edit.set_role; the page's own is setup.ts setPlanRole)."""
import copy

import pytest

from svcore import study_edit as se

FILE = "../model/config.xml"
INPUTS = ("param", "option", "hold", "assume")


def _made(role, values):
    d = se.apply(se.new_study("s"), [{"do": "add", "name": "other", "role": "param", "values": "1, 2, 3, 4"}, {"do": "add", "name": "c", "role": role, "values": values},
                                     {"do": "file", "name": "c", "file": FILE}, {"do": "limits", "name": "c", "at_most": 9}])
    if role in ("param", "option"):
        d = se.set_link(d, ["c", "other"], "A")
        d["prefer"] = {"c": 2}
    if role == "assume":
        d["assumed"] = {"c": 3}
    return d


def _face(d):
    return {"row": se.column(d, "c"), "prefer": d.get("prefer"), "assumed": d.get("assumed"), "tree": d.get("options"), "aside": d.get("set_aside"), "order": d["column_order"]}


@pytest.mark.parametrize("by", [None, "output", "hold"])
@pytest.mark.parametrize("to", se.ROLES)
@pytest.mark.parametrize("role", INPUTS)
def test_every_kind_to_every_kind_and_back(role, to, by):
    d = _made(role, "1:1:4" if role == "param" else "1, 2, 3, 4")
    was = copy.deepcopy(d)
    x = se.set_role(d, "c", to)
    assert d == was                                                 # the study given is not touched
    row = se.column(x, "c")
    if to in INPUTS:
        assert row["file"] == FILE and row["count"] == 4
    else:
        assert "c" not in ((x.get("launcher") or {}).get("sources") or {})
    assert row["at_most"] == 9
    if by:
        x = se.set_role(x, "c", by)
    assert _face(se.set_role(x, "c", role)) == _face(was)


def test_the_set_aside_goes_with_the_column_and_its_name():
    d = se.set_role(_made("param", "1:1:4"), "c", "output")
    d = se.apply(d, [{"do": "rename", "name": "c", "to": "e"}])
    assert list(d["set_aside"]) == ["e"] and se.column(se.set_role(d, "e", "param"), "e")["text"] == "1:1:4"
    assert "set_aside" not in se.apply(d, [{"do": "remove", "name": "e"}])
