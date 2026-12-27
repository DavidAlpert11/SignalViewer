"""Rule K: the final table follows the columns - its columns are those of now, in the user's order, whatever was added,
removed, renamed or moved between the rounds; a renamed input still reaches the program by the name it knows."""
import json

import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401

from svcore import launcher as L
from svcore import loop
from svcore import study as S
from svcore import study_edit
from svcore import sweeps_common as C
from svcore.sweep import describe
from svcore.sweep import evaluate as E
from svcore.sweep.from_study import roles_from_study
from test_returned_rows import PROGRAM, _again, _study, _table


def _edit(s, *edits):
    d = study_edit.apply(json.load(open(s.path)), list(edits))
    json.dump(d, open(s.path, "w"))


def _run(s, *sets):
    return loop.run_round(_again(s), manual={"sets": list(sets)})["status"]


def _codes(s):
    return [(x["code"], x["args"]["column"]) for x in loop.table_changes(_again(s))]


def _best(s):
    """The best set of the loop, and of Results over the final table: the same."""
    ok = [r for r in C.rank(_again(s))["rows"] if r["feasible"]][0]["values"]
    path = L.whole_table(_again(s), "T1")
    df = pd.read_csv(path)
    from svcore import counted
    roles = roles_from_study(path, df, describe(df))["roles"]
    q = {"roles": roles, "goal": {"column": "miss", "direction": "min"}, "conditions": [], "counting": counted.of_table(path)}
    a = E.answer(E.prepare(df, q), q)["data"]
    i = min((i for i in range(len(a["#rank"])) if a["#rank"][i] == a["#rank"][i]), key=lambda i: a["#rank"][i])
    assert {k: float(a[k][i]) for k in ok} == {k: float(v) for k, v in ok.items()}
    return ok


def test_add_remove_rename_reorder_between_rounds(tmp_path):
    s = _study(tmp_path)
    (tmp_path / "program.py").write_text(PROGRAM.replace('pairs["azimuth"], pairs["distance"]', 'pairs["azimuth"], pairs.get("distance", 5)'))
    _run(s, {"azimuth": 40, "distance": 1800}, {"azimuth": 58, "distance": 1800})
    first = open(tmp_path / "next" / "round_1" / "collected_T1.csv").read()
    assert _best(s) == {"azimuth": 58, "distance": 1800}
    assert loop.table_changes(_again(s)) == []

    _edit(s, {"do": "rename", "name": "azimuth", "to": "heading"})
    assert _codes(s) == [("table_renamed", "heading")]
    st = _run(s, {"heading": 59, "distance": 1800})
    assert st["counts"]["done"] == 1                 # (the program reads pairs["azimuth"]: it got the name it knows)
    assert _best(s) == {"heading": 59, "distance": 1800} and "azimuth" not in _table(s).columns
    assert loop.table_changes(_again(s)) == []       # said until the round is sent, not for ever

    _edit(s, {"do": "add", "name": "gain", "role": "param", "values": "1, 2"}, {"do": "remove", "name": "distance"})
    assert _codes(s) == [("table_added_empty", "gain"), ("table_removed", "distance")]
    d = json.load(open(s.path))
    d["tables"][0]["fill"] = {"gain": 0.8}
    json.dump(d, open(s.path, "w"))
    said = [x["text"] for x in loop.table_changes(_again(s))]
    assert said[0] == "The table gets a column gain; rounds 1-2 have 0.8."
    _run(s, {"heading": 60, "gain": 1})
    assert _best(s) == {"heading": 60, "gain": 1}

    _edit(s, {"do": "order", "names": ["gain", "heading"]})
    _run(s, {"heading": 70, "gain": 2})
    df = _table(s)
    assert list(df.columns)[:7] == ["round", "run_index", "state", "gain", "heading", "miss", "distance"]
    assert list(df["round"]) == [1, 1, 2, 3, 4] and list(df["run_index"]) == [1, 2, 3, 4, 5]
    assert list(df["gain"]) == [0.8, 0.8, 0.8, 1, 2] and list(df["heading"]) == [40, 58, 59, 60, 70]
    assert not df.columns.duplicated().any() and "azimuth" not in df.columns and df["run_id"].is_unique
    assert _best(s) == {"heading": 60, "gain": 1}
    assert open(tmp_path / "next" / "round_1" / "collected_T1.csv").read() == first       # a round's own file: as written


def test_a_round_appended_has_the_same_columns(tmp_path):
    s = _study(tmp_path)
    _run(s, {"azimuth": 40, "distance": 1800})
    was = list(_table(s).columns)
    _run(s, {"azimuth": 50, "distance": 1800})
    assert list(_table(s).columns) == was and len(_table(s)) == 2


def test_a_final_table_of_before_is_still_read(tmp_path):
    """Written by an older version: the program's name of a renamed input, another order, no run numbers."""
    s = _study(tmp_path)
    _run(s, {"azimuth": 40, "distance": 1800}, {"azimuth": 58, "distance": 1800})
    _edit(s, {"do": "rename", "name": "azimuth", "to": "heading"})
    path = L.whole_path(_again(s), "T1")
    old = pd.DataFrame({"miss": [20.0, 2.0], "azimuth": [40.0, 58.0], "distance": [1800.0, 1800.0],
                        "run_id": [p.run_id for p in _again(s).history[0].proposals], "round": [1, 1]})
    from svcore import counted
    c = counted.of_table(path)
    q = {"counting": c}
    assert "azimuth" in counted.of_question(old, q).sent
    assert "heading" in counted.of_question(old.rename(columns={"azimuth": "heading"}), q).sent
    assert _best(s) == {"heading": 58, "distance": 1800}


def test_the_parameters_file_says_the_programs_name():
    d = study_edit.apply(study_edit.new_study("x"), [{"do": "add", "name": "azimuth", "role": "param", "values": "1, 2"}])
    d["history"] = [{"round": 1, "date": "", "proposals": []}]
    d = study_edit.apply(d, [{"do": "rename", "name": "azimuth", "to": "heading"}])
    assert '"azimuth": {{azimuth}}' in d["launcher"]["params_template"] and "heading" not in d["launcher"]["params_template"]


def test_an_error_refuses_the_round_on_the_server(tmp_path):
    s = _study(tmp_path)
    s.launcher.submit = [*s.launcher.submit, "{{nothing}}"]
    S.save(s)
    with pytest.raises(L.LauncherError, match="nothing") as e:
        loop.run_round(_again(s))
    assert e.value.code == "not_ready" and e.value.info["checks"][0]["code"] == "unknown_names"
    assert not _again(s).history
