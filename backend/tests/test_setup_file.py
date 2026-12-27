"""SF-2: the one set-up - what each part holds, what is never taken, what was saved before still opens."""
import json
import os

import pytest

from svcore import setup_file as sf
from svcore import study as studies
from svcore import study_edit as se

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_envelope")
BIN = os.path.join(EX, "bin_xml.svstudy.json")


def _mine():
    d = se.new_study("mine")
    d = se.add_column(d, "azimuth", "param", "1, 2")
    d = se.add_column(d, "mass", "param", "5")
    d["history"] = [{"round": 1, "proposals": []}]
    d["launcher"]["results"]["clean"] = "never"
    return d


def test_parts_say_what_comes_and_goes():
    s = sf.load(BIN)
    p = sf.parts(s["study"], _mine(), s["has"])
    assert (p["has"], p["go"], p["come"], p["rounds"]) == (["columns", "goal", "run"], ["mass"], ["distance", "wind", "miss_m", "flight_s"], 1)
    assert p["change"] == [{"name": "azimuth", "from": "1, 2", "to": "0:10:180", "role_from": "param", "role_to": "param"}]
    assert p["not_taken"] == ["clean"] and p["goal"]["limits"] == ["miss_m <= 30"]


def test_each_part_alone():
    s, mine = sf.load(BIN)["study"], _mine()
    c = sf.take(mine, s, ["columns"])["study"]
    assert [x["name"] for x in se.columns(c)] == [x["name"] for x in se.columns(s)]
    assert c["launcher"]["sources"] == {"distance": "../model/config.xml"} and c["launcher"]["submit"] == [] and c["history"] == mine["history"]
    assert c["tables"][0]["constraints"] == [] and "pick" not in c["start"]
    g = sf.take(mine, s, ["goal"])["study"]
    assert g["tables"][0]["constraints"] == ["miss_m <= 30"] and [x["name"] for x in se.columns(g)] == ["azimuth", "mass"]
    r = sf.take(mine, s, ["run"], home=os.path.abspath(EX))
    assert r["not_taken"] == ["clean"] and r["study"]["launcher"]["results"]["clean"] == "never"          # deleting is never switched on
    assert r["study"]["launcher"]["workdir"]["folder"] == os.path.abspath(EX).replace("\\", "/") + "/bin" and r["study"]["launcher"]["submit"][0]
    assert r["study"]["launcher"]["results"]["dir"] == "stat/round_{{round}}" and "sources" not in r["study"]["launcher"]
    assert mine == _mine()
    studies.loads(json.dumps(sf.take(mine, s, sf.PARTS)["study"]))


def test_never_taken():
    s = sf.load(BIN)["study"]
    s["history"] = [{"round": 7, "proposals": []}]
    s["launcher"]["results"]["dir"] = "C:/other/stat"
    s["next"].update(manual={"envelope": {"azimuth": "1"}}, branches={"a": {"stopped": True}}, edited_runs={"round": 2})
    t = sf.take(_mine(), s, sf.PARTS)
    assert t["not_taken"] == ["rounds", "clean", "results_folder", "round_by_hand", "branches", "edited_runs"]
    assert [r["round"] for r in t["study"]["history"]] == [1] and t["study"]["launcher"]["results"]["dir"] == "{{round_dir}}/results"
    assert not {"manual", "branches", "edited_runs"} & set(t["study"]["next"])


def test_what_was_saved_before_opens(tmp_path):
    s = sf.load(os.path.join(EX, "columns.csv"))
    assert (s["kind"], s["has"]) == ("columns", ["columns", "goal"])
    ref = sf.load(BIN)["study"]
    assert [(c["name"], c["role"], c["text"], c["file"], c["at_most"], c["weight"]) for c in se.columns(s["study"])] == \
        [(c["name"], c["role"], c["text"], c["file"], c["at_most"], c["weight"]) for c in se.columns(ref)]
    (tmp_path / "command_templates").mkdir()
    (tmp_path / "command_templates" / "My program.json").write_text(json.dumps({"version": 1, "launcher": {"submit": ["P.exe", "{{azimuth}}"], "submit_mode": "run"}}))
    c = sf.load(str(tmp_path / "command_templates" / "My program.json"))
    assert c["has"] == ["run"] and sf.take(_mine(), c["study"], c["has"])["study"]["launcher"]["submit"] == ["P.exe", "{{azimuth}}"]
    path = sf.save(str(tmp_path / "study_templates"), "only the goal", ref, ["goal"])
    assert sf.load(path)["has"] == ["goal"]
    assert [(x["name"], x["kind"], x["whose"]) for x in sf.listing(str(tmp_path), [BIN])] == [
        ("only the goal", "setup", "mine"), ("My program", "command", "mine"), (ref["name"], "study", "example")]
    with pytest.raises(sf.SetupError) as e:
        sf.read_columns("name,role\nx,nonsense\n")
    assert (e.value.code, e.value.args_["line"], e.value.args_["word"]) == ("bad_role", 2, "nonsense")
    with pytest.raises(sf.SetupError) as e:
        sf.read_columns("name,role,values\nx,output,\n,choices,{oops\n")
    assert (e.value.code, e.value.args_["line"], e.value.args_["word"]) == ("extra", 3, "choices")
    (tmp_path / "column_templates").mkdir()
    (tmp_path / "column_templates" / "Bad.csv").write_text("name,role\nx,speed\n")                  # listed, to be told what is wrong in it
    assert [x["has"] for x in sf.listing(str(tmp_path)) if x["name"] == "Bad"] == [[]]
