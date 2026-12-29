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


def test_the_kinds_of_a_columns_file_are_read_by_their_new_names_and_the_old():
    """SWP-1: the names the page says now are read too; the older words still are (a file written before opens as it did)."""
    text = ("name,role,values\n"
            "a,parameter to tune,\"soft, hard\"\nb,scenario (must hold in all),\"0, 5\"\nc,design option,\"A, B\"\n"
            "d,assumption,1\ne,result,\nf,not used,\ng,parameter,\"1, 2\"\nh,output,\n")
    d, _ = sf.read_columns(text)
    assert [(c["name"], c["role"]) for c in se.columns(d)] == [("a", "param"), ("b", "hold"), ("c", "option"), ("d", "assume"), ("e", "output"),
                                                                        ("f", "ignore"), ("g", "param"), ("h", "output")]


def test_a_template_is_saved_where_the_user_chose_and_a_folder_is_opened(tmp_path, monkeypatch):
    """SWP-1: the file's name is the template's; *Open* beside the results opens the folder, or the one it will be in."""
    from fastapi.testclient import TestClient

    from app import main
    from app.routes import sweeps_help
    opened = []
    monkeypatch.setattr(sweeps_help, "reveal_folder", opened.append)
    api = TestClient(main.app)
    study = se.add_column(se.new_study("s"), "Kp", "parameter", "1, 2")
    study["history"] = [{"round": 1, "proposals": []}]
    path = tmp_path / "mine" / "My PID.svstudy.json"
    r = api.post("/api/sweeps/setups/save", json={"path": str(path), "study": study})
    assert r.status_code == 200, r.text
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["template"]["name"] == "My PID" and "history" not in saved
    assert api.get("/api/sweeps/setups").json()["folder"].endswith("study_templates")
    assert api.post("/api/sweeps/open-folder", json={"path": str(tmp_path / "mine")}).status_code == 200
    assert api.post("/api/sweeps/open-folder", json={"path": str(tmp_path / "mine" / "round_1")}).status_code == 200
    assert opened == [str(tmp_path / "mine")] * 2
    assert api.post("/api/sweeps/open-folder", json={"path": str(tmp_path / "no" / "such")}).status_code == 400


def _between():
    """A set-up with what stands between columns: two that move together, a condition on the inputs, design choices."""
    s = se.add_column(se.new_study("theirs"), "ctrl", "parameter", "PID, LQR")
    for n, v in (("kp", "1, 2"), ("ki", "3, 4"), ("q", "1, 2")):
        s = se.add_column(s, n, "param", v)
    s = se.set_link(s, ["kp", "ki"])
    s = se.set_conditions(s, ["kp <= q"], on="inputs")
    s["options"] = {"column": "ctrl", "values": {"PID": {"params": ["kp", "ki"]}, "LQR": {"params": ["q"]}}}
    return s


def test_add_the_missing_ones_brings_links_conditions_and_design_choices():
    mine = se.add_column(se.new_study("mine"), "mass", "param", "5")
    got = sf.add_missing(mine, _between(), ["columns"])
    d = got["study"]
    assert got["added"] == ["ctrl", "kp", "ki", "q"] and got["not_come"] == []
    assert {c["name"]: (c["role"], c["link"]) for c in se.columns(d)} == {
        "mass": ("param", ""), "ctrl": ("option", ""), "kp": ("param", "kp+ki"), "ki": ("param", "kp+ki"), "q": ("param", "")}
    assert d["search"]["constraints"] == ["kp <= q"] and d["options"] == _between()["options"]
    studies.loads(json.dumps(d))
    assert sf.add_missing(d, _between(), ["columns"])["not_come"] == []                   # there already: nothing to say


def test_add_the_missing_ones_says_what_could_not_come():
    # ki is a scenario here, and there are design choices of this study's own
    mine = se.add_column(se.new_study("mine"), "ki", "scenario", "3")
    mine = se.add_column(mine, "mode", "option", "1, 2")
    got = sf.add_missing(mine, _between(), ["columns"])
    assert got["not_come"] == [{"kind": "link", "text": "kp + ki"}, {"kind": "choices", "text": "ctrl"}]
    assert got["study"]["options"] == mine["options"] and not [c for c in se.columns(got["study"]) if c["link"]]
    cond = _between()
    cond["search"]["constraints"] = ["kp <= gone"]
    assert sf.add_missing(se.new_study("m"), cond, ["columns"])["not_come"] == [{"kind": "condition", "text": "kp <= gone"}]
