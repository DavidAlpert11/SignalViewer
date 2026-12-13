"""SX8: the guided examples of Run from the app (svcore/study_cases.py, `study example`, /api/examples/sweep-case) -
each case runs to its own stop with its defaults; `study loop` stops by the study's own stop condition; *my
optimizer* with no command runs the example optimizer with the app's own Python."""
import json
import os
import re

import pytest

from signalviewer.study import main as study_cli
from svcore import loop, study_cases
from svcore import study as studies

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "examples", "run_envelope")


def test_the_frontend_lists_the_same_cases():
    with open(os.path.join(ROOT, "frontend", "src", "sweeps", "cases.ts"), encoding="utf-8") as f:
        ids = re.findall(r'\{ id: "(\w+)", group:', f.read())
    assert ids == study_cases.names()


@pytest.mark.parametrize("case", study_cases.names())
def test_a_case_runs_to_its_stop_from_the_command_line(tmp_path, case, capsys):
    out = tmp_path / case
    assert study_cli(["example", case, "--out", str(out), "--json"]) == 0
    r = json.loads(capsys.readouterr().out)
    assert os.path.isfile(r["path"]) and os.path.isfile(os.path.join(out, "pid_run.py"))
    s = studies.load(r["path"])
    assert s.launcher.submit[0] == "{{study_cli}}"                  # the app's own Python, never the user's
    assert study_cli(["loop", r["path"], "--local", "--max-rounds", "1"]) == 0     # round 1 (the app's Send round 1)
    assert study_cli(["loop", r["path"], "--local"]) == 0             # then until the study's stop (2 more rounds)
    assert "Stopped: the rounds the study allows were run." in capsys.readouterr().out
    pts = loop.points(studies.load(r["path"]))
    assert [p["round"] for p in pts] == [1, 2, 3]
    assert pts[-1]["best"] is not None                                # a set that holds
    # written again: round 1 again (the folder emptied)
    assert study_cli(["example", case, "--out", str(out)]) == 0
    assert not studies.load(r["path"]).history and not os.path.isdir(os.path.join(out, "next"))


def test_example_lists_and_refuses():
    assert study_cli(["example"]) == 0
    assert study_cli(["example", "nope", "--out", "x"]) != 0


def test_my_optimizer_without_a_command_runs_the_example_one(tmp_path):
    out = tmp_path / "opt"
    r = study_cases.make("one_at_a_time", SRC, str(out))
    assert study_cli(["loop", r["path"], "--local", "--max-rounds", "1"]) == 0
    s = studies.load(r["path"])
    s.next.extra["strategy"] = "external"
    s.next.extra.pop("external", None)
    studies.save(s)
    p = loop.propose(studies.load(r["path"]))
    assert p["runs"] > 0
    # the app's old default (a `python` of the machine's, in the round's folder) means the same
    s = studies.load(r["path"])
    s.next.extra["external"] = {"command": ["python", "my_optimizer.py", "{{state}}", "{{out}}"]}
    studies.save(s)
    assert loop.propose(studies.load(r["path"]))["runs"] > 0
    assert study_cases.default_optimizer(str(out))[2] == os.path.abspath(os.path.join(out, "my_optimizer.py"))
    assert study_cases.default_optimizer(str(tmp_path))[2].endswith(os.path.join("run_envelope", "my_optimizer.py"))


def test_the_app_writes_a_case_fresh(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.routes import fs
    monkeypatch.setattr(fs.prefs, "APP_DIR", str(tmp_path / "home"))
    c = TestClient(app)
    r = c.post("/api/examples/sweep-case/parallel")
    assert r.status_code == 200, r.text
    d = r.json()
    assert os.path.join("examples_work", "cases", "parallel") in d["path"] and "def simulate" in d["source"]
    assert studies.load(d["path"]).launcher.local_workers == 4
    assert c.post("/api/examples/sweep-case/nope").status_code == 404
