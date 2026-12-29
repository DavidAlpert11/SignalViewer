"""SAVE-1: nothing lost and nothing carried along in silence - a template, Save as, relative paths, a missing file, a
typed mistake."""
import json
import os

from svcore import setup_file, study_templates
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
