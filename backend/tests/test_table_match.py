"""Rule N: a table from outside against a study with rounds - columns matched, what must be asked asked, what both ran
compared, then taken in as join or compare; the file itself is only read."""
import json
import os

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from signalviewer.cli import main
from svcore import loop, study_check, study_edit
from svcore import study as S
from svcore import table_match as M
from test_returned_rows import _study


@pytest.fixture
def s(tmp_path):
    s = _study(tmp_path)                                      # azimuth 0, 40, 60, 90 at distance 1800: miss = |azimuth - 60|
    loop.run_round(s)
    return s


def _d(s):
    return json.load(open(s.path))


def _file(tmp_path, name="old_runs.csv", **cols):
    base = {"azimuth": [40, 60, 70, 80], "distance": [1800] * 4, "miss": [20.0, 0.0, 10.0, 20.0]}
    df = pd.DataFrame({k: v for k, v in {**base, **cols}.items() if v is not None})
    df.to_csv(tmp_path / name, index=False)
    return str(tmp_path / name)


def _check(s, f, **answers):
    return M.check(_d(s), s.path, f, answers)


def _codes(c):
    return [(q["code"], q["args"]["column"]) for q in c["questions"]]


def test_the_line_and_what_both_ran(s, tmp_path):
    c = _check(s, _file(tmp_path))
    assert c["ask"] and c["join"] == {"allowed": True, "why": []} and c["marked"] is None and not c["questions"]
    assert c["line"]["args"] == {"rows": 4, "new": 2, "common": 2} and c["compare"]["said"]["code"] == "same"
    c = _check(s, _file(tmp_path, miss=[22.0, 0.0, 10.0, 20.0]))
    assert c["marked"] == "compare" and c["join"]["allowed"]
    assert c["compare"]["said"]["args"] == {"column": "miss", "of": 2, "count": 1, "pct": "9.1"}
    c = _check(s, _file(tmp_path, azimuth=[41, 61, 71, 81]))
    assert c["compare"]["said"]["code"] == "cannot_check" and c["marked"] is None and c["line"]["args"]["new"] == 4


def test_names_case_and_units(s, tmp_path):
    f = _file(tmp_path, azimuth=None, distance=None, Azimuth=[40, 60, 70, 80], distance_km=[1.8] * 4)
    c = _check(s, f)
    assert _codes(c) == [("unit", "distance")] and c["line"] is None and not c["join"]["allowed"]
    assert [x["code"] for x in c["questions"][0]["choices"]] == ["convert", "same", "other"] and c["questions"][0]["choices"][0]["args"]["scale"] == 1000
    c = _check(s, f, unit={"distance": "convert"})
    assert c["compare"]["common"] == 2 and c["entry"]["rename"] == {"Azimuth": "azimuth", "distance_km": "distance", "miss": "miss"}
    # the same name, values a thousand times apart: asked all the same; said to be the same: not asked again
    f = _file(tmp_path, distance=[1.8] * 4)
    assert _codes(_check(s, f)) == [("range", "distance")] and not _check(s, f, unit={"distance": "same"})["questions"]
    # not the same column: then the file has no distance
    assert _codes(_check(s, f, unit={"distance": "other"})) == [("missing_input", "distance")]


def test_different_endings_ask_even_when_the_ranges_fit():
    q = M._unit_question("distance_m", "distance_km", pd.Series([1500, 1800]), [1500, 1800], None)
    assert q["code"] == "unit" and q["choices"][0]["args"] == {"scale": 1000, "offset": 0}
    assert M._unit_question("t_K", "t_C", pd.Series([20.0]), [293.0], "convert") == {"scale": 1.0, "offset": 273.15}
    assert M._unit_question("gain_a", "gain_a", pd.Series([1, 2]), [1, 3], None) is None


def test_what_the_file_lacks(s, tmp_path):
    f = _file(tmp_path, distance=None)
    q = _check(s, f)["questions"][0]
    assert q["code"] == "missing_input" and [x["code"] for x in q["choices"]] == ["value", "not_known"]
    c = _check(s, f, values={"distance": "1800"})
    assert c["join"]["allowed"] and c["compare"]["common"] == 2
    c = _check(s, f, values={"distance": None})
    assert not c["join"]["allowed"] and c["join"]["why"][0]["code"] == "unknown_input" and c["marked"] == "compare"
    d = _d(s)
    d["tables"][0]["constraints"] = ["overshoot <= 5"]
    c = M.check(d, s.path, _file(tmp_path, miss=None))
    assert {(x["code"], x["args"]["column"]) for x in c["join"]["why"]} == {("missing_result", "miss"), ("missing_result", "overshoot")}
    assert [x["code"] for x in c["notes"]] == ["no_goal", "limit_not_checked"]


def test_the_answers_given_can_be_looked_at_again(s, tmp_path):
    """People test O3, O5: *Change* shows each question with the answer it got; what is not known is the reason, not the files."""
    f = _file(tmp_path, distance=None, D=[1800] * 4)
    c = _check(s, f)
    assert c["answered"] == [] and _codes(c) == [("missing_input", "distance")]
    for v in (1800, None):
        c = _check(s, f, values={"distance": v})
        assert not c["questions"] and [(q["code"], q["args"]["column"], q["given"]) for q in c["answered"]] == [("missing_input", "distance", {"values": {"distance": v}})]
    assert c["compare"]["said"]["code"] == "unplaced" and "distance is not known" in c["compare"]["said"]["text"] and c["marked"] == "compare"
    c = _check(s, f, match={"D": "distance"})
    assert [q["given"] for q in c["answered"]] == [{"match": {"D": "distance"}}] and "D" in c["answered"][0]["args"]["file_columns"]
    f = _file(tmp_path, distance=None, distance_km=[1.8] * 4)
    q = _check(s, f, unit={"distance": "convert"})["answered"][0]
    assert (q["code"], q["given"]) == ("unit", {"unit": {"distance": "convert"}}) and [x["code"] for x in q["choices"]] == ["convert", "same", "other"]


def test_taken_in_changed_and_out(s, tmp_path):
    f = _file(tmp_path, azimuth=None, Az=[40, 60, 70, 80], distance=[1.8] * 4)
    before, d = open(f).read(), _d(s)
    with pytest.raises(M.MatchError) as e:
        M.apply(d, s.path, f, None, "join")
    assert e.value.code == "questions" and e.value.checked["questions"]
    ans = {"match": {"Az": "azimuth"}, "unit": {"distance": 1000}}
    new, _said = M.apply(d, s.path, f, ans, "join")
    x = new["ready_tables"][0]
    assert "ready_tables" not in d and x["id"] == "old_runs" and x["path"] == "old_runs.csv" and x["as"] == "join" and x["table"] == "T1"
    assert not study_check.problems_of_change(d, new)
    r = M.rows(x, str(tmp_path))
    assert list(r["azimuth"]) == [40, 60, 70, 80] and set(r["distance"]) == {1800} and open(f).read() == before
    # the other way, with its own answers; a column renamed in the study is followed
    ren = study_edit.apply(new, [{"do": "rename", "name": "azimuth", "to": "heading"}, {"do": "rename", "name": "distance", "to": "range_m"}])
    again, _said = M.apply(ren, s.path, id="old_runs", as_="compare")
    y = again["ready_tables"][0]
    assert len(again["ready_tables"]) == 1 and y["as"] == "compare" and y["rename"] == {"Az": "heading", "distance": "range_m", "miss": "miss"} and list(M.rows(y, str(tmp_path))["heading"]) == [40, 60, 70, 80]
    assert M.changed(x, str(tmp_path)) is None
    os.utime(f, (1e9, 1e9))
    assert M.changed(x, str(tmp_path)) is None                # touched, the same bytes
    _file(tmp_path, azimuth=[1, 2, 3, 4])
    assert M.changed(x, str(tmp_path))["code"] == "file_changed"
    os.remove(f)
    assert M.changed(x, str(tmp_path))["code"] == "file_gone"
    assert "ready_tables" not in M.remove(new, "old_runs")


def test_the_studys_own_table_is_refused(s):
    with pytest.raises(M.MatchError, match="own files"):
        _check(s, os.path.join(s.folder, "next", "collected_T1.csv"))


def test_the_command(s, tmp_path, capsys):
    f = _file(tmp_path, distance=None, distance_km=[1.8] * 4)
    before = open(s.path).read()
    assert main(["study-add-table", s.path, f, "--as", "join", "--json"]) == 2
    d = json.loads(capsys.readouterr().out)
    assert d["added"] is False and "--unit distance=same" in d["questions"][0]["flags"] and open(s.path).read() == before
    go = ["study-add-table", s.path, f, "--as", "join", "--unit", "distance=convert"]
    assert main([*go, "--dry-run"]) == 0 and "2 new combinations" in capsys.readouterr().out and open(s.path).read() == before
    assert main(go) == 0 and S.load(s.path).extra["ready_tables"][0]["convert"] == {"distance": {"scale": 1000.0, "offset": 0.0}}


def test_the_routes(s, tmp_path):
    from app.main import app
    c = TestClient(app)
    f = _file(tmp_path)
    q = {"study": _d(s), "study_path": s.path, "file": f}
    assert c.post("/api/sweeps/table/check", json=q).json()["line"]["code"] == "rows_join"
    r = c.post("/api/sweeps/table/apply", json={**q, "as_": "compare"}).json()
    assert r["study"]["ready_tables"][0]["as"] == "compare"
    assert c.post("/api/sweeps/table/changed", json={"study": r["study"], "study_path": s.path}).json() == {"changed": []}
    assert c.post("/api/sweeps/table/apply", json={**q, "as_": ""}).json()["refused"]["code"] == "bad_as"


@pytest.mark.parametrize("answers, said", [({"match": {"nope": "azimuth"}}, "the file has no column nope"), ({"match": {"miss": "nope"}}, "the study has no column nope"),
                                           ({"unit": {"distance": "maybe"}}, "same, convert, other"), ({"values": {"nope": 1}}, "the study has no column nope"),
                                           ({"unit": {"distance": 0}}, "a number to multiply by")])
def test_an_answer_that_fits_nothing_is_said(s, tmp_path, answers, said):
    with pytest.raises(M.MatchError, match=said) as e:
        _check(s, _file(tmp_path), **answers)
    assert e.value.as_dict()["code"] == "bad_answer"
