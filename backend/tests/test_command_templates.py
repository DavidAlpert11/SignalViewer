"""SM-E19 (owner, 2026-12-22): a command of Run settings kept as a template of the user's own ("My commands") - a subset
of the study's launcher block; whatever is posted, it never keeps whether the results folder is emptied."""
import json
import os

import pytest
from fastapi.testclient import TestClient

LAUNCHER = {
    "submit": ["Program.exe", "-o", "{{results_dir}}", "-per", "{{run_index}}", "-perdata", "{{param_count}}", "{{param_pairs}}"],
    "submit_mode": "run", "by_number": {"flag": "-sweep"}, "pairs_exclude": ["seed"], "local_workers": 7,
    "workdir": {"folder": "C:/Tools/bin", "keep": True},
    "results": {"dir": "{{program_dir}}/stat/round_{{round}}", "pattern": "stat_*.csv", "relative": True, "clean": "always", "match_tol": 0.1},
    "sources": {"distance": "../model/config.xml"}, "commands": {"pc": ["x"]}, "on_fail": {"retries": 3},
    "status": {"run_timeout_s": 60}, "params_template": "{}",
}


@pytest.fixture
def c(tmp_path, monkeypatch):
    from app import prefs
    from app.main import app
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    return TestClient(app)


def _save(c, name, launcher):
    return c.post("/api/sweeps/commands/save", json={"name": name, "text": json.dumps({"version": 1, "launcher": launcher})})


def test_saved_listed_loaded_deleted(c, tmp_path):
    assert c.get("/api/sweeps/commands/templates").json()["templates"] == []
    r = _save(c, "My program", LAUNCHER)
    assert r.status_code == 200, r.text
    d = r.json()
    assert [x["name"] for x in d["templates"]] == ["My program"] and os.path.dirname(d["path"]) == d["folder"]
    assert d["folder"] == str(tmp_path / "home" / "command_templates")
    kept = c.post("/api/sweeps/commands/load", json={"name": "My program"}).json()["launcher"]
    assert kept == d["templates"][0]["launcher"] == json.load(open(d["path"], encoding="utf-8"))["launcher"]
    assert kept == {"submit": LAUNCHER["submit"], "submit_mode": "run", "by_number": {"flag": "-sweep"}, "pairs_exclude": ["seed"],
                    "workdir": {"folder": "C:/Tools/bin"},
                    "results": {"dir": "{{program_dir}}/stat/round_{{round}}", "pattern": "stat_*.csv", "relative": True}}
    assert c.post("/api/sweeps/commands/delete", json={"name": "My program"}).json()["templates"] == []
    assert c.post("/api/sweeps/commands/delete", json={"name": "My program"}).status_code == 400


def test_emptying_full_paths_and_this_pcs_settings_are_never_kept(c):
    """Taking a saved command must never switch deleting on, nor carry a folder of another PC's results."""
    for d in ("C:\\\\Tools\\\\bin\\\\stat", "/abs/stat/round_{{round}}", "\\\\\\\\server\\\\share"):
        kept = _save(c, "x", {**LAUNCHER, "results": {"dir": d, "pattern": "*.csv", "clean": "always"}}).json()["templates"][0]["launcher"]
        assert kept["results"] == {"pattern": "*.csv"}
    assert not {"clean", "local_workers", "sources", "commands", "on_fail", "status", "params_template"} & (set(kept) | set(kept["results"]))
    wrapper = _save(c, "w", {"submit": ["python", "wrap.py", "--list", "{{params_files}}"], "submit_mode": "round", "run_as": "wrapper",
                              "results": {"glob": "results/*"}}).json()
    assert next(x for x in wrapper["templates"] if x["name"] == "w")["launcher"] == {
        "submit": ["python", "wrap.py", "--list", "{{params_files}}"], "submit_mode": "round", "run_as": "wrapper"}


def test_a_bad_name_or_nothing_to_save_is_refused(c, tmp_path):
    for name in ("", "..", "a/b", "a\\\\b", "x" * 101, "c:d"):
        assert _save(c, name, LAUNCHER).status_code == 400, name
    assert _save(c, "empty", {"submit": []}).status_code == 400
    assert c.post("/api/sweeps/commands/save", json={"name": "bad", "text": "not json"}).status_code == 400
    assert c.post("/api/sweeps/commands/load", json={"name": "none"}).status_code == 400
    assert not (tmp_path / "home" / "command_templates").exists() or os.listdir(tmp_path / "home" / "command_templates") == []
    (tmp_path / "home" / "command_templates").mkdir(parents=True, exist_ok=True)       # a stray file is not listed
    (tmp_path / "home" / "command_templates" / "stray.json").write_text("[1, 2")
    assert c.get("/api/sweeps/commands/templates").json()["templates"] == []


def test_the_columns_templates_still_work(c):
    """The shared name check (one helper for both kinds of template)."""
    assert c.post("/api/sweeps/columns/save", json={"name": "a/b", "text": "name\\n"}).status_code == 400
    r = c.post("/api/sweeps/columns/save", json={"name": "Drone", "text": "name,role\\n"}).json()
    assert [x["name"] for x in r["templates"]] == ["Drone"] and r["path"].endswith("Drone.csv")
