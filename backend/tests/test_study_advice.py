"""SF-2: a study's columns edited, its checks, a field's help, and the routes over them."""
import copy
import glob
import json
import os

import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from svcore import command_reader as cr
from svcore import field_help, study_advice
from svcore import study_edit as se
from svcore.study_advice import check, ready

client = TestClient(app)
EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_envelope")
LINE = "Program.exe -o stat/round_1 -per 7 -perdata 3 azimuth 40 ../model/config.xml:distance 1500 wind 0"


def _codes(d, level=None):
    return [(x["code"], x["where"].get("column") or x["where"].get("field")) for x in check(d) if level in (None, x["level"])]


def _study():
    d = cr.to_study(cr.read(LINE, corrections=[{"program_folder": "C:/sim/bin"}]))
    return se.apply(d, [{"do": "add", "name": "miss", "role": "output"}])


def test_a_new_study_says_what_it_needs():
    assert _codes(se.new_study(), "error") == [("no_inputs", "columns"), ("no_command", "command")]


def test_the_examples_are_ready():
    for f in glob.glob(os.path.join(EX, "*.svstudy.json")):
        with open(f, encoding="utf-8") as fh:
            assert ready(check(json.load(fh), f)), f


def test_a_kind_is_asked_only_when_there_are_two_values():
    """D5: kept at one value it is not asked; with a second it is, and no round goes until it is answered."""
    d = _study()
    assert _codes(d, "error") == []
    d = se.set_values(d, "wind", "0, 5")
    assert _codes(d, "error") == [("kind", "wind")]
    assert _codes(se.set_role(d, "wind", "scenario"), "error") == [] == _codes(se.set_role(d, "wind", "param"), "error")
    e = se.set_role(d, "wind", "scenario")
    assert e["start"]["scenarios"]["T1"] == {"wind": [0, 5]} and "wind" not in e["search"]["params"] and se.unanswered(e) == ["azimuth", "distance"]
    assert [c["name"] for c in se.columns(e)] == ["azimuth", "distance", "wind", "miss"]                 # its place stays


def test_a_fixed_number_or_folder_stops_the_round():
    d = se.set_values(_study(), "azimuth", "20,40")
    d = se.set_role(d, "azimuth", "param")
    d["launcher"]["submit"][4] = "7"
    x = next(x for x in check(d) if x["code"] == "one_file")
    assert x["level"] == "error" and x["args"]["words"] == "-per 7" and x["fix"]["args"]["fixes"][0]["put"] == "-per {{run_index}}"
    d["launcher"]["submit"][4], d["launcher"]["submit"][2] = "{{run_index}}", "stat/round_1"
    assert ("fixed_folder", "command") in _codes(d, "error")


def test_a_program_that_is_not_there_is_asked_for(tmp_path):
    d, p = cr.to_study(cr.read(LINE)), str(tmp_path / "mine.svstudy.json")
    assert [(x["code"], x["fix"]["code"]) for x in check(d, p) if x["level"] == "error"] == [("program_not_found", "choose_folder")]
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "Program.exe").write_text("x")
    assert ready(check(cr.to_study(cr.read(LINE, folder=str(tmp_path))), p))


def test_values_names_links_and_conditions():
    d = _study()
    d["search"]["params"]["azimuth"] = {"text": "50:70"}
    d["search"]["params"]["distance"] = {"text": "10 m"}
    d["search"]["constraints"] = ["azimuth * nope < 3", "azimuth <"]
    d["launcher"]["submit"] = ["P.exe", "-per", "{{run_index}}", "{{gone}}", "{{azimuth}}"]
    got = _codes(d, "error")
    assert {("which_step", "azimuth"), ("values", "distance"), ("condition_names", "conditions"), ("condition", "conditions"), ("unknown_names", "command"),
            ("unsent", "command")} <= set(got)
    fix = next(x for x in check(d) if x["code"] == "which_step")["fix"]
    assert fix["code"] == "choose_values" and fix["args"]["choices"][0]["text"] == "50:5:70"
    d = se.apply(_study(), [{"do": "values", "name": "azimuth", "values": "1,2,3"}, {"do": "values", "name": "distance", "values": "1,2"},
                            {"do": "link", "names": ["azimuth", "distance"]}])
    assert ("links", "distance") in _codes(d, "error")


def test_edits():
    d = se.apply(se.new_study(), [
        {"do": "add", "name": "Kp", "role": "parameter", "values": "1 to 3 step 1"}, {"do": "add", "name": "wind", "role": "scenario", "values": "calm, gusts"},
        {"do": "add", "name": "miss", "role": "output"}, {"do": "add", "name": "fuel", "role": "output"},
        {"do": "limits", "name": "miss", "at_most": 30}, {"do": "goal", "terms": [{"column": "miss", "direction": "min", "weight": 3}, {"column": "fuel"}]},
        {"do": "conditions", "lines": ["miss + fuel < 90"]}])
    assert d["search"]["params"]["Kp"] == {"text": "1:1:3", "min": 1, "max": 3, "step": 1}
    assert d["tables"][0]["constraints"] == ["miss <= 30", "miss + fuel < 90"] and d["tables"][0]["objective"]["expr"] == "0.75 * (miss) + 0.25 * (fuel)"
    assert '"wind": {{wind}}' in d["launcher"]["params_template"]
    r = se.rename_column(d, "miss", "miss_m")
    assert r["tables"][0]["constraints"] == ["miss_m <= 30", "miss_m + fuel < 90"] and se.goal_terms(r)[0]["column"] == "miss_m"
    r = se.remove_column(d, "miss")
    assert r["tables"][0]["constraints"] == ["miss + fuel < 90"] and r["tables"][0]["objective"] == {"expr": "fuel", "sense": "min"}
    ran = {**copy.deepcopy(d), "history": [{"round": 1, "proposals": []}]}
    assert se.rename_column(ran, "Kp", "gain")["tables"][0]["rename"] == {"Kp": "gain"}                  # the files keep their name
    for bad, code in (([{"do": "values", "name": "Kp", "values": "20-80"}], "values"), ([{"do": "role", "name": "x", "role": "param"}], "no_column"),
                      ([{"do": "nope"}], "bad_edit"), ([{"do": "limits", "name": "miss", "at_mots": 3}], "bad_args"), ([{"do": "add", "name": "Kp"}], "column_exists")):
        with pytest.raises(se.EditError) as e:
            se.apply(d, bad)
        assert e.value.code == code


def test_a_study_from_a_table():
    df = pd.DataFrame([{"Kp": kp, "wind": w, "overshoot": kp * 1.7 + w * 0.31} for kp in (1, 2, 3) for w in (0, 5)])
    d, why = se.from_table(df, "a.csv", "a")
    assert [(c["name"], c["role"]) for c in se.columns(d)] == [("Kp", "param"), ("wind", "hold"), ("overshoot", "output")]
    assert all(w["why"]["code"] for w in why)


def test_every_field_has_help_of_the_studys_own():
    d = _study()
    for f in field_help.FIELDS:
        h = field_help.help_for(d, f, "azimuth")
        assert h["what"] and h["example"] and h["mistake"] and "{column}" not in h["what"]
    h = field_help.help_for(d, "values", "azimuth")
    assert h["put"] == "20:10:60" and se.set_values(d, "azimuth", h["put"]) and "azimuth" in h["what"]
    h = field_help.help_for(d, "command")                       # written as one writes it; what it becomes is apart
    assert h["example"] == h["put"] and h["example"].endswith("-o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}")


def test_the_routes():
    post = lambda u, **k: client.post("/api/sweeps/" + u, json=k)                     # noqa: E731
    assert post("read-values", text="20-80").json()["ask"]["code"] == "which_step"
    r = post("read-command", text=LINE, answers={"wind": {"role": "hold", "values": "0, 5"}}, name="mine").json()
    assert r["study"]["start"]["scenarios"]["T1"]["wind"] == [0, 5]
    assert post("read-command", text=LINE, answers={"wind": {"role": "hold", "values": "0-5"}}).json()["refused"]["code"] == "values"
    assert post("read-command", program="P.exe", names=["a"]).json()["command_text"].startswith("P.exe -o")
    study = r["study"]
    c = post("check", study=study).json()
    assert c["counts"] == {"sets": 1, "runs": 2, "left": 1} and c["ready"] and [x["code"] for x in c["checks"]] == ["no_outputs"]
    assert post("field-help", study=study, field="values", column="azimuth").json()["put"]
    path = os.path.join(EX, "bin_xml.svstudy.json")
    p = post("setup/parts", study=study, path=path).json()
    assert p["has"] == ["columns", "goal", "run"] and p["go"] == []
    t = post("setup/take", study=study, path=path, parts=["goal"]).json()
    assert t["taken"] == ["goal"] and t["study"]["tables"][0]["constraints"] == ["miss_m <= 30"]
    assert post("setup/take", study=study, path=path, parts=["x"]).json()["error"]["code"] == "bad_part"
    assert post("setup/parts", path="/nope.csv").json()["error"]["code"] == "unreadable"
    e = post("edit", study=study, edits=[{"do": "values", "name": "azimuth", "values": "1,2"}]).json()
    assert e["refused"] is None and e["columns"][0]["text"] == "1,2"
    assert post("edit", study=study, edits=[{"do": "remove", "name": "zz"}]).json()["refused"] == {
        "code": "no_column", "args": {"name": "zz", "known": "azimuth, distance, wind", "index": 0}, "text": "There is no column 'zz' (there are: azimuth, distance, wind)."}
    assert post("check").status_code == 400 and client.get("/api/sweeps/setups").json()["setups"]
    assert study_advice.LEVELS[0] == "error"
