"""SWP-4: what a run becomes is shown before the values are typed, by the same code that makes a run's line; an example
that is put in a field is the one shown, written with its {{...}}."""
import json

from fastapi.testclient import TestClient

from app.main import app
from svcore import field_help, loop
from svcore import study as studies
from svcore import study_edit as se
from svcore.launch import sample

client = TestClient(app, base_url="http://127.0.0.1")
WRITTEN = "-o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}"


def _study(folder, values=""):
    d = se.add_column(se.new_study("s"), "kp", "param", values)
    d["launcher"] = {"submit": ["prog.py", *WRITTEN.split()], "local_workers": 2, "results": {"dir": "stat/round_{{round}}"},
                     "workdir": {"folder": str(folder)}}
    return d


def test_a_column_with_no_value_takes_ten_and_no_column_the_sample_names(tmp_path):
    d, sampled, none = sample.filled(_study(tmp_path))
    assert sampled == [{"name": "kp", "value": "10"}] and not none and se.columns(d)[0]["text"] == "10"
    d, sampled, none = sample.filled(se.new_study("s"))
    assert none and [x["name"] for x in sampled] == ["azimuth", "wind"]
    typed = _study(tmp_path, "1, 2")
    assert sample.filled(typed) == (typed, [], False)


def test_the_route_answers_a_line_for_a_study_without_values(tmp_path):
    r = client.post("/api/sweeps/launcher/commands", json={"study": _study(tmp_path), "fill": True, "place": str(tmp_path / "s.svstudy.json")}).json()
    assert r["sampled"] == [{"name": "kp", "value": "10"}] and r["runs"][0]["command_text"].endswith("-per 1 -perdata 1 kp 10")
    assert not (tmp_path / "stat").exists() and not (tmp_path / "next").exists()                     # nothing was written
    r = client.post("/api/sweeps/launcher/commands", json={"study": _study(tmp_path), "fill": True}).json()      # no place known
    assert "…" in r["runs"][0]["command_text"]


def test_an_example_put_in_is_the_one_shown_and_becomes_is_the_preview_s_line(tmp_path):
    path = str(tmp_path / "s.svstudy.json")
    d = _study(tmp_path, "1, 2")
    for f in field_help.FIELDS:
        h = field_help.help_for(d, f, "kp", path)
        if h["put"] is not None and "{{" in str(h["put"]):
            assert h["example"] == h["put"], f
            assert h["becomes"] and "{{" not in h["becomes"], f
    command = field_help.help_for(d, "command", "", path)["becomes"]
    put = {**d, "launcher": {**d["launcher"], "submit": field_help.help_for(d, "command", "", path)["put"].split()}}
    assert command == loop.command_preview(studies.loads(json.dumps(put), path), 1)["runs"][0]["command_text"]



def test_columns_are_saved_alone_and_added_where_missing(tmp_path):
    from svcore import setup_file
    mine = se.add_column(se.new_study("mine"), "kp", "param", "1, 2")
    theirs = se.add_column(se.new_study("theirs"), "kp", "param", "5")
    theirs = se.add_column(theirs, "wind", "hold", "0, 5")
    theirs = se.add_column(theirs, "miss", "output")
    theirs = se.set_goal(theirs, [{"column": "miss", "direction": "min", "weight": 1}])
    theirs["tables"][0]["constraints"] = ["miss <= 30"]
    theirs["launcher"] = {"submit": ["x.exe"]}
    r = client.post("/api/sweeps/setups/save", json={"path": str(tmp_path / "cols"), "study": theirs, "parts": ["columns", "goal"]}).json()
    saved = setup_file.load(r["path"])
    assert saved["has"] == ["columns", "goal"] and not saved["study"].get("launcher", {}).get("submit")
    out = client.post("/api/sweeps/setup/take", json={"study": mine, "path": r["path"], "parts": ["columns", "goal"], "missing": True}).json()["study"]
    cols = {c["name"]: c for c in se.columns(out)}
    assert list(cols) == ["kp", "wind", "miss"] and cols["kp"]["text"] == "1, 2" and cols["wind"]["text"] == "0, 5" and cols["wind"]["role"] == "hold"
    assert out["tables"][0]["constraints"] == ["miss <= 30"] and se.goal_terms(out)[0]["column"] == "miss"
