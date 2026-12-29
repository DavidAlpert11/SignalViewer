"""SAVE-1: nothing lost and nothing carried along in silence - a template, Save as, relative paths, a missing file, a
typed mistake."""
import json
import os

import pytest

from svcore import setup_file, study_files, study_save, study_templates
from svcore import study as studies
from svcore import study_edit as se


def _write(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def _run_study(folder):
    """A study with a round: results from a file of its own, a command beside it, choices made about rounds."""
    base = str(folder).replace("\\", "/")
    _write(base + "/results_old.csv", "Kp,wind,miss\n1,0,3\n2,0,1\n1,5,4\n2,5,2\n")
    _write(base + "/bin/sim.py", "print(1)\n")
    _write(base + "/params.tpl", "kp={{Kp}}\n")
    return {"version": 1, "name": "Alpha",
            "tables": [{"id": "T1", "paths": [base + "/results_old.csv"], "roles": {"wind": "scenario", "miss": "output"},
                        "objective": {"expr": "miss", "sense": "min"}}],
            "shared": [{"name": "Kp"}], "search": {"params": {"Kp": {"text": "1,2,3"}}},
            "next": {"batch": 152, "run": "converge", "stop": {"max_rounds": 7}, "strategy": "manual", "strategy_before": "near",
                     "manual": {"envelope": {"Kp": "1,2"}}, "edited_runs": {"round": 2}, "not_typed": {"round": 3},
                     "around": {"of": "best"}, "branches": {"ctl=LQR": {"stopped": True}}, "folder": "rounds/r_{{round}}"},
            "launcher": {"submit": ["python", "{{study_dir}}/bin/sim.py", "-o", "{{results_dir}}"], "params_template_file": "params.tpl",
                         "results": {"dir": "{{study_dir}}/stat/Alpha-2/round_{{round}}", "clean": "always"}, "local_workers": 7},
            "history": [{"round": 1, "date": "d", "folder": "next/round_1", "proposals": [{"run_id": "r1", "table": "T1", "values": {"Kp": 1}, "state": "done"}]}]}


def _nothing_old(s):
    assert s["tables"][0]["paths"] == ["next/round_*/collected_T1.csv"] and not s.get("history")
    nx, res = s["next"], s["launcher"]["results"]
    assert not {"manual", "edited_runs", "not_typed", "around", "branches"} & set(nx)
    assert nx.get("folder", "next/round_{{round}}") == "next/round_{{round}}"
    # what the plan of rounds says is the template's
    assert (nx["batch"], nx["run"], nx["stop"], nx["strategy"]) == (152, "converge", {"max_rounds": 7}, "near")
    assert res["dir"] == "{{study_dir}}/stat/{{study}}/round_{{round}}" and res["clean"] == "ask"
    assert s["launcher"]["local_workers"] == 7


def test_a_template_and_a_study_from_it_hold_nothing_of_the_old_rounds(tmp_path):
    d = _run_study(tmp_path / "old")
    path = study_templates.save(str(tmp_path / "tpl"), "t", d, str(tmp_path / "old"))
    with open(path, encoding="utf-8") as f:
        saved = json.load(f)
    _nothing_old(saved)
    assert str(tmp_path / "old" / "results_old.csv").replace("\\", "/") not in json.dumps(saved)
    _nothing_old(study_templates.start(path)["study"])
    assert d["next"]["strategy"] == "manual" and d["history"]                      # the study given is not changed


def test_a_study_used_as_a_template_and_taken_from_one_follow_the_same_rule(tmp_path):
    d = _run_study(tmp_path / "old")
    old = tmp_path / "old" / "alpha.svstudy.json"
    _write(str(old), json.dumps(d))
    _nothing_old(study_templates.start(str(old))["study"])
    mine = se.add_column(se.new_study("mine"), "Kp", "param", "5")
    mine["next"]["folder"] = "mine/round_{{round}}"
    took = setup_file.take(mine, setup_file.load(str(old))["study"], ["columns", "goal", "run"], str(tmp_path / "old"))["study"]
    assert took["tables"][0]["paths"] == mine["tables"][0]["paths"] and took["next"]["folder"] == "mine/round_{{round}}"
    assert took["launcher"]["results"]["clean"] == "ask" and "branches" not in took["next"]
    assert took["launcher"]["results"]["dir"] == "{{study_dir}}/stat/{{study}}/round_{{round}}"


def test_the_parameters_file_travels_with_a_template(tmp_path):
    d = _run_study(tmp_path / "old")
    d["launcher"]["submit"] = ["python", "bin/sim.py"]                             # named from the study's folder
    d["tables"][0]["params_template_file"] = "templates/t1.tpl"
    _write(str(tmp_path / "old" / "templates" / "t1.tpl"), "x\n")
    path = study_templates.save(str(tmp_path / "tpl"), "t", d, str(tmp_path / "old"))
    new = tmp_path / "new"
    study_templates.write_companions(path, str(new))
    assert (new / "params.tpl").read_text() == "kp={{Kp}}\n" and (new / "templates" / "t1.tpl").is_file() and (new / "bin" / "sim.py").is_file()
    assert study_templates.start(path)["study"]["launcher"]["params_template_file"] == "params.tpl"


def test_an_absolute_results_folder_and_clean_ask(tmp_path):
    d = _run_study(tmp_path / "old")
    d["launcher"]["results"] = {"dir": "D:/results/Alpha/round_{{round}}", "clean": "ask"}
    s = study_templates.strip(d)
    assert s["launcher"]["results"] == {"dir": "{{study_dir}}/stat/{{study}}/round_{{round}}", "clean": "ask"}
    # ... and taking it leaves the study's own folder alone
    mine = se.add_column(se.new_study("mine"), "Kp", "param", "5")
    assert setup_file.take(mine, d, ["run"])["study"]["launcher"]["results"]["dir"] == mine["launcher"]["results"]["dir"]


def test_paths_inside_and_beside_the_folder_are_written_relative(tmp_path):
    home = str(tmp_path / "proj").replace("\\", "/")
    d = se.new_study("x")
    d["tables"][0]["paths"] = [home + "/data/r.csv", home + "/next/round_*/collected_T1.csv", str(tmp_path / "shared" / "s.csv").replace("\\", "/"), "/elsewhere/far/a.csv"]
    d["tables"][0]["params_template_file"] = home + "/p.tpl"
    d["ready_tables"] = [{"id": "u1", "path": home + "/seed.csv"}]
    d["launcher"].update(sim_exe=home + "/bin/sim.exe", results={"dir": home + "/out/results_{{round}}"})
    out = study_save.save_edits(home + "/x.svstudy.json", d, None)
    with open(home + "/x.svstudy.json", encoding="utf-8") as f:
        saved = json.load(f)
    assert saved["tables"][0]["paths"] == ["data/r.csv", "next/round_*/collected_T1.csv", "../shared/s.csv", "/elsewhere/far/a.csv"]
    assert saved["tables"][0]["params_template_file"] == "p.tpl" and saved["ready_tables"][0]["path"] == "seed.csv"
    assert saved["launcher"]["sim_exe"] == "bin/sim.exe" and saved["launcher"]["results"]["dir"] == "{{study_dir}}/out/results_{{round}}"
    assert out["saved"] and d["tables"][0]["paths"][0] == home + "/data/r.csv"
    # moved with its folder to another place, it is found
    _write(home + "/data/r.csv", "a\n1\n")
    os.rename(home, str(tmp_path / "moved"))
    s = studies.load(str(tmp_path / "moved" / "x.svstudy.json"))
    assert s.table_files(s.tables[0]) == [str(tmp_path / "moved" / "data" / "r.csv")]


def test_a_save_over_an_old_file_with_full_paths_is_no_conflict(tmp_path):
    p = str(tmp_path / "x.svstudy.json")
    d = se.new_study("x")
    d["tables"][0]["paths"] = [str(tmp_path / "r.csv")]
    _write(p, json.dumps(d))                                       # written by an older version: full paths
    out = study_save.save_edits(p, {**d, "name": "y"}, d)
    assert out["saved"] and out["study"]["tables"][0]["paths"] == ["r.csv"] and out["study"]["name"] == "y"


def test_a_saved_view_names_its_table_from_beside_itself(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app import prefs
    from app.main import app
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    table = str(tmp_path / "t.csv")
    doc = {"kind": "signalviewer-sweep", "version": 1, "path": table,
           "tables": [{"name": "t", "recipe": {"path": table, "merged": [{"path": "/far/away/u.csv"}]}}]}
    c = TestClient(app, base_url="http://127.0.0.1")
    r = c.post("/api/sweep/save-text", json={"path": str(tmp_path / "v.svsweep"), "text": json.dumps(doc)})
    assert r.status_code == 200
    saved = json.loads((tmp_path / "v.svsweep").read_text(encoding="utf-8"))
    assert saved["path"] == "t.csv" and saved["tables"][0]["recipe"]["path"] == "t.csv"
    assert saved["tables"][0]["recipe"]["merged"][0]["path"] == "/far/away/u.csv"


def test_a_missing_file_is_named_found_and_the_numbers_are_back(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app import prefs
    from app.main import app
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    home = tmp_path / "proj"
    d = _run_study(home)
    d.pop("history"), d.pop("next"), d.pop("launcher")
    d["tables"][0]["paths"] = ["data/results_old.csv", "extra.csv"]
    _write(str(home / "x.svstudy.json"), json.dumps(d))
    c = TestClient(app, base_url="http://127.0.0.1")
    path = str(home / "x.svstudy.json")
    r = c.post("/api/sweeps/study/open", json={"study_path": path}).json()
    full = str(home / "data" / "results_old.csv").replace("\\", "/")
    assert [(m["table"], m["name"]) for m in r["missing"]] == [("T1", "results_old.csv"), ("T1", "extra.csv")] and r["missing"][0]["full"] == full
    said = c.post("/api/sweeps/common", json={"study_path": path}).json()
    assert f"results_old.csv was not found at {full} (and 1 more)" in said["detail"] and "has no rows" not in said["detail"]
    # one folder chosen finds all of its files, by name; the rest stays said
    moved = tmp_path / "elsewhere"
    _write(str(moved / "results_old.csv"), "Kp,wind,miss\n1,0,3\n2,0,1\n")
    got = c.post("/api/sweeps/study/locate", json={"study_path": path, "study": r["study"], "folder": str(moved)}).json()
    assert got["found"] == 1 and [m["name"] for m in got["missing"]] == ["extra.csv"]
    assert got["study"]["tables"][0]["paths"] == ["../elsewhere/results_old.csv", "extra.csv"]
    got["study"]["tables"][0]["paths"].remove("extra.csv")                              # Leave it out
    assert c.post("/api/sweeps/common", json={"study_path": path, "study": got["study"]}).json()["rows"]


def test_the_rounds_files_of_a_moved_folder_are_found_by_their_pattern(tmp_path):
    from svcore import study_move
    d = _run_study(tmp_path / "proj")
    d["tables"][0]["paths"] = ["next/round_*/collected_T1.csv"]
    path = str(tmp_path / "proj" / "x.svstudy.json")
    s = studies.loads(json.dumps(d), path)
    assert [m["path"] for m in study_files.missing(s)] == ["next/round_*/collected_T1.csv"]        # runs came back, no file
    s.history = []
    assert study_files.missing(s) == []                                                             # ... none yet: nothing to miss
    _write(str(tmp_path / "moved" / "round_1" / "collected_T1.csv"), "a\n1\n")
    got, found = study_move.locate(d, path, str(tmp_path / "moved"))
    assert found == 1 and got["tables"][0]["paths"] == ["../moved/round_*/collected_T1.csv"]


def _plain_study():
    return {"version": 1, "tables": [{"id": "T1", "paths": ["r.csv"], "roles": {"Kp": "shared", "miss": "output"},
                                      "objective": {"expr": "miss", "sense": "min"}}], "shared": [{"name": "Kp"}]}


def test_a_typed_mistake_in_a_study_file_is_said(tmp_path, monkeypatch, capsys):
    from fastapi.testclient import TestClient

    from app import prefs
    from app.main import app
    from signalviewer import study as cli
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    c = TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False)
    path = str(tmp_path / "h.svstudy.json")
    _write(str(tmp_path / "r.csv"), "Kp,miss\n1,2\n")

    def opened(change):
        d = _plain_study()
        change(d)
        _write(path, json.dumps(d))
        return c.post("/api/sweeps/study/open", json={"study_path": path})

    r = opened(lambda d: d["tables"][0].update(constrains=["miss < 1"]))
    assert r.status_code == 200
    assert r.json()["typos"] == [{"at": "tables[0].constrains", "key": "constrains", "meant": "constraints"}]
    cli._load(path)
    assert "tables[0].constrains: not known - did you mean constraints?" in capsys.readouterr().err
    # answered ("keep it") and a key of a newer version: nothing is said, and both are kept
    r = opened(lambda d: (d["tables"][0].update(constrains=[], shiny_new_thing=1), d.update(keys_kept=["tables[0].constrains"])))
    assert r.json()["typos"] == [] and r.json()["study"]["tables"][0]["shiny_new_thing"] == 1
    # a wrong type refuses, saying the place and what to write - never an error of the server
    for change, said in [
            (lambda d: d["tables"][0].update(paths="r.csv"), 'tables[0].paths is "r.csv", must be a list'),
            (lambda d: d["tables"][0].update(roles=["Kp"]), 'tables[0].roles is ["Kp"], must be an object'),
            (lambda d: d.update(tables=d["tables"][0]), "tables is {"),
            (lambda d: d.update(shared=["Kp"]), 'shared[0] is "Kp", must be an object'),
            (lambda d: d.update(next={"batch": "ten"}), 'next.batch is "ten", must be a whole number'),
            (lambda d: d.update(version="1"), 'The study says "version": "1", in quotes: write "version": 1.')]:
        r = opened(change)
        assert r.status_code == 400 and said in r.json()["detail"], r.text
    assert opened(lambda d: d.update(version=2)).json()["detail"].endswith("Update Signal Viewer to open it.")


def test_the_studies_that_come_with_the_app_say_nothing(tmp_path):
    import glob

    from svcore import study_cases, study_check
    root = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
    files = glob.glob(os.path.join(root, "**", "*.svstudy.json"), recursive=True)
    src = os.path.join(root, "run_envelope")
    for case in study_cases.CASES:
        files.append(study_cases.make(case, src, str(tmp_path / case))["path"])
    for f in [f for f in files if str(f).endswith(".svstudy.json")]:
        studies.load(f)
        assert study_check.typo_notes(f) == [], f


def test_a_choice_that_is_read_safely_does_not_stop_a_file_from_opening(tmp_path):
    path = str(tmp_path / "s.svstudy.json")
    _write(path, json.dumps({**_plain_study(), "column_order": "wind", "not_counted": 3, "assumed": "x"}))
    assert studies.load(path).extra["column_order"] == "wind"


def test_a_new_study_saved_beside_one_with_rounds_counts_none_of_them(tmp_path):
    from svcore import sweeps_common
    old = _run_study(tmp_path)
    _write(str(tmp_path / "next" / "round_1" / "collected_T1.csv"), "Kp,wind,miss,run_id,round\n1,0,3,r1,1\n")
    _write(str(tmp_path / "alpha.svstudy.json"), json.dumps(old))
    path = study_templates.save(str(tmp_path / "tpl"), "t", old, str(tmp_path))
    new = study_templates.start(path)["study"]
    out = study_save.save_edits(str(tmp_path / "beta.svstudy.json"), new, None)
    s = studies.load(out["path"])
    assert s.table_files(s.tables[0]) == [] and s.tables[0].paths == ["next/Alpha/round_*/collected_T1.csv"]
    with pytest.raises(sweeps_common.StudyError, match="has no rows"):
        sweeps_common.rank(s)
    # alone in a folder it keeps the plain names
    alone = study_save.save_edits(str(tmp_path / "other" / "beta.svstudy.json"), new, None)
    assert alone["study"]["tables"][0]["paths"] == ["next/round_*/collected_T1.csv"]


def test_saving_a_template_says_what_is_not_in_it_and_what_only_this_computer_has(tmp_path):
    d = _run_study(tmp_path / "old")
    d["launcher"]["sim_exe"] = "C:/tools/sim.exe"
    d["launcher"]["submit"] = ["{{sim_exe}}"]
    home = str(tmp_path / "old")
    path = study_templates.save(str(tmp_path / "tpl"), "t", d, home)
    got = study_templates.left_out(d, path, home)
    assert got["results"] == ["results_old.csv"] and got["rounds"] == 1 and got["only_here"] == ["C:/tools/sim.exe"]


def test_results_written_as_a_name_opens_as_it_always_did(tmp_path):
    path = str(tmp_path / "s.svstudy.json")
    _write(path, json.dumps({**_plain_study(), "launcher": {"submit": ["sim"], "results": "res"}}))
    assert studies.load(path).launcher.results.extra == {}


def test_the_plan_of_rounds_next_run_next_rounds_and_next_batch_in_stays_in_a_template(tmp_path):
    d = _run_study(tmp_path / "old")
    d["next"].update(run="converge", rounds=4, batch_in="runs")
    path = study_templates.save(str(tmp_path / "tpl"), "t", d, str(tmp_path / "old"))
    for s in (study_templates.start(path)["study"], setup_file.take(se.new_study("m"), setup_file.load(path)["study"], ["run"])["study"]):
        assert (s["next"]["run"], s["next"]["rounds"], s["next"]["batch_in"], s["next"]["batch"]) == ("converge", 4, "runs", 152)


def test_a_results_folder_with_somebodys_files_is_still_said(tmp_path):
    """Saving a new study moved it to `stat/pid-2` in silence: Run had nothing left to say."""
    from svcore import launcher as L
    d = se.new_study("pid")
    d["launcher"] = {**(d.get("launcher") or {}), "submit": ["x.exe", "-o", "{{results_dir}}"], "submit_mode": "run", "local_workers": 1,
                     "results": {"dir": "{{study_dir}}/stat/{{study}}/round_{{round}}", "pattern": "*.csv"}}
    there = tmp_path / "stat" / "pid" / "round_1"
    there.mkdir(parents=True)
    (there / "old.csv").write_bytes(b"a\n1\n")
    p = str(tmp_path / "pid.svstudy.json")
    study_save.save_edits(p, d, None)
    s = studies.load(p)
    assert L.results_settings(s)["dir"] == "{{study_dir}}/stat/{{study}}/round_{{round}}"
    assert [m["what"] for m in L.folders_of(s, 1)["moved"]] == ["results"]


def test_full_paths_typed_in_the_command_become_relative_and_the_runs_still_start(tmp_path):
    """FIN-1 A6: the program and a file typed with full paths, inside the study's folder: saved from the folder, and a
    round runs - also after the folder was moved."""
    import sys

    from svcore import loop
    home = str(tmp_path / "proj").replace("\\", "/")
    _write(home + "/sim.py", "import json, sys\np = json.load(open(sys.argv[1]))\n"
                             "assert open(sys.argv[2].split('=', 1)[1]).read() == 'k'\n"
                             "open(p['out'], 'w').write('miss\\n%s\\n' % p['Kp'])\n")
    _write(home + "/cfg.txt", "k")
    d = se.add_column(se.add_column(se.new_study("x"), "Kp", "param", "1, 2"), "miss", "output")
    d = se.set_goal(d, [{"column": "miss", "direction": "min"}])
    far = "/elsewhere/far.txt"
    d["launcher"].update(submit=[sys.executable, home + "/sim.py", "{{params_file}}", "--cfg=" + home + "/cfg.txt", far, "note: " + home],
                         submit_mode="run", local_workers=2)
    out = study_save.save_edits(home + "/x.svstudy.json", d, None)["study"]["launcher"]["submit"]
    assert out == [sys.executable, "{{study_dir}}/sim.py", "{{params_file}}", "--cfg={{study_dir}}/cfg.txt", far, "note: " + home]
    os.rename(home, str(tmp_path / "moved"))
    s = studies.load(str(tmp_path / "moved" / "x.svstudy.json"))
    assert loop.run_round(s)["code"] == 0
    assert [p.state for p in studies.load(s.path).history[-1].proposals] == ["done", "done"]
