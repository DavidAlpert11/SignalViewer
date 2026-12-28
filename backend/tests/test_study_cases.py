"""SX8: the guided examples of Run from the app (svcore/study_cases.py, `study example`, /api/examples/sweep-case) -
each case runs to its own stop with its defaults; `study loop` stops by the study's own stop condition; *my
optimizer* with no command runs the example optimizer with the app's own Python."""
import json
import os
import re

import pytest
from study_clock import no_waiting  # noqa: F401
from study_recorder import differ, read, run_case

from signalviewer.study import main as study_cli
from svcore import loop, study_cases
from svcore import study as studies

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "examples", "run_envelope")
WAS = read(os.path.join(os.path.dirname(__file__), "data", "studies_1_64.json.gz"))


def test_the_frontend_lists_the_same_cases():
    with open(os.path.join(ROOT, "frontend", "src", "sweeps", "cases.ts"), encoding="utf-8") as f:
        ids = re.findall(r'\{ id: "(\w+)", group:', f.read())
    assert ids == study_cases.names()


@pytest.mark.parametrize("case", [c for c in study_cases.names() if study_cases.CASES[c].get("kind", "study") == "study"])
def test_a_case_runs_to_its_stop_from_the_command_line(tmp_path, case, capsys):
    out = tmp_path / case
    assert study_cli(["example", case, "--out", str(out), "--json"]) == 0
    r = json.loads(capsys.readouterr().out)
    assert os.path.isfile(r["path"]) and os.path.isfile(os.path.join(out, "pid_run.py"))
    s = studies.load(r["path"])
    assert s.launcher.submit[0] == "{{study_cli}}"                  # the app's own Python, never the user's
    ok = 4 if case == "failing" else 0                                # failed runs said by the exit code; the loop goes on
    clean = ["--clean"] if case == "clean_ask" else []               # the question answered "empty it", as in the app
    assert study_cli(["loop", r["path"], "--yes", "--local", "--max-rounds", "1", *clean]) in (0, ok)     # round 1 (Send round 1)
    assert study_cli(["loop", r["path"], "--yes", "--local", *clean]) in (0, ok)                          # then until the study's stop
    assert "Stopped: " in capsys.readouterr().out
    pts = loop.points(studies.load(r["path"]))
    assert len(pts) >= 2 and [p["round"] for p in pts] == list(range(1, len(pts) + 1))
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
    assert study_cli(["loop", r["path"], "--yes", "--local", "--max-rounds", "1"]) == 0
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


ENGINES = ["pool", "near", "genetic", "external", "manual"]
MODES = ["one_at_a_time", "parallel", "wrapper", "envelope_json"]


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("engine", ENGINES)
def test_every_engine_with_every_run_mode(tmp_path, engine, mode):
    """SX8's matrix: a case of each run mode, its next round chosen by each engine (with its defaults), two rounds."""
    left = run_case(f"{engine} x {mode}", str(tmp_path))
    assert left["exit"] == 0
    s = studies.load(str(tmp_path / "c" / f"{mode}.svstudy.json"))
    assert [h.round for h in s.history] == [1, 2]
    assert s.history[1].extra.get("strategy") == engine or s.history[1].reason in ("refine", engine)
    assert all(p.state == "done" for h in s.history for p in h.proposals)
    was = WAS[f"{engine} x {mode}"]
    if engine in ("near", "genetic", "external"):                   # (SWP-1: other combinations are chosen since 1.65, so round 2's names and numbers are others)
        assert len(was["tree"]) == len(left["tree"])
        assert [k for k in was["files"] if "round_1" in k] == [k for k in left["files"] if "round_1" in k]
        was, left = ({"said": x["said"], "files": {k: v for k, v in x["files"].items() if "round_1/" in k or "round 1:" in k}} for x in (was, left))
    d = differ(was, left)                                            # ... and what it leaves is what it left in 1.64
    assert not d, "\n".join(map(str, d[:12]))


def test_the_table_case_is_a_table_with_empty_cells(tmp_path):
    r = study_cases.make("options_table", SRC, str(tmp_path / "t"))
    assert r["kind"] == "table" and r["path"].endswith("controllers.svsweep")
    import csv
    with open(os.path.join(tmp_path, "t", "controllers.csv"), newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 99
    assert all(x["kp"] == "" and x["filter_type"] == "" for x in rows if x["controller"] == "LQR")
    assert all(x["q"] == "" for x in rows if x["controller"] == "PID")


def test_a_text_parameter_with_empty_cells_is_a_level_of_its_own():
    """SX8: the design choices run from the app - filter_type empty on the LQR runs - crashed the sets' grid."""
    import numpy as np
    import pandas as pd
    from svcore.sweep.grid import Grid
    g = Grid(None, values=pd.DataFrame({"c": ["A", None, "B", np.nan], "k": [1.0, 2.0, np.nan, 1.0]}))
    assert list(g.levels[0]) == ["", "A", "B"] and [r[0] for r in g.idx.tolist()] == [1, 0, 2, 0]


def test_a_pasted_header_with_no_scenario_takes_the_first_columns_as_inputs():
    """The student's review: `k,c,overshoot,settling_time,run_id` guessed every column an output."""
    from svcore.sweep.columns import guess_from_names
    assert guess_from_names(["k", "c", "overshoot", "settling_time", "run_id"]) == {
        "k": "param", "c": "param", "overshoot": "output", "settling_time": "output", "run_id": "ignore"}


def test_a_round_that_brought_nothing_back_is_sent_again(tmp_path):
    """The student's review: every run of round 1 failed (the program fixed since) - the next press sends round 1
    again, it does not choose round 2 from nothing; the results' folder exists before the program runs."""
    r = study_cases.make("one_at_a_time", SRC, str(tmp_path / "c"))
    s = studies.load(r["path"])
    good = list(s.launcher.submit)
    (tmp_path / "c" / "nope.py").write_text("import sys; sys.exit(1)")
    s.launcher.submit = ["{{study_cli}}", "wrap", "{{study_dir}}/nope.py", "{{params_file}}"]
    studies.save(s)
    with pytest.raises(Exception):
        loop.run_round(studies.load(r["path"]))
    s = studies.load(r["path"])
    assert loop.nothing_back(s) and loop.progress(s)["again"]
    s.launcher.submit = good
    studies.save(s)
    out = loop.run_round(studies.load(r["path"]))
    s = studies.load(r["path"])
    assert out.get("again") and [h.round for h in s.history] == [1] and not loop.nothing_back(s)
    assert all(p.state == "done" for p in s.history[0].proposals)


def test_an_example_never_replaces_work(tmp_path, monkeypatch):
    """L2: the example opened again erased the three rounds run in it."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.routes import fs
    monkeypatch.setattr(fs.prefs, "APP_DIR", str(tmp_path / "home"))
    c = TestClient(app)

    def ask():
        return c.post("/api/examples/sweep-case/next_near").json()
    first = ask()
    assert ask()["path"] == first["path"] and "kept" not in ask()                      # nothing done in it: the same one, fresh
    s = studies.load(first["path"])
    loop.run_round(s)
    files = {os.path.join(d, f): open(os.path.join(d, f), "rb").read() for d, _s, fs_ in os.walk(os.path.dirname(first["path"])) for f in fs_ if "__pycache__" not in d}
    second = ask()
    assert second["path"] != first["path"] and not studies.load(second["path"]).history
    assert second["kept"] == {"path": first["path"], "rounds": 1}
    assert all(open(f, "rb").read() == b for f, b in files.items())
    # an edit saved in it is work too; an example with work in both copies opens a third
    s = studies.load(second["path"])
    s.name = "mine"
    studies.save(s)
    third = ask()
    assert third["path"] not in (first["path"], second["path"]) and studies.load(second["path"]).name == "mine"
    assert third["kept"] == {"path": first["path"], "rounds": 1}
    # from the command line, into the same folder: what was there is moved aside whole
    out = tmp_path / "mine"
    out.mkdir()
    (out / "thesis.csv").write_text("a,y\n1,2\n")
    assert study_cli(["example", "parallel", "--out", str(out)]) == 0
    kept = [os.path.join(d, f) for d, _s, fs_ in os.walk(tmp_path) for f in fs_ if f == "thesis.csv"]
    assert len(kept) == 1 and open(kept[0]).read() == "a,y\n1,2\n"


def test_a_design_choice_study_goes_on_around_its_best_and_opens_with_a_nan_in_it(tmp_path):
    """B4: *Look closer around ★* wrote NaN for the inputs the other choice has: "nan cannot be written in JSON", and the study was dead."""
    from svcore import around
    r = study_cases.make("options", SRC, str(tmp_path / "o"))
    loop.run_round(studies.load(r["path"]))
    s = studies.load(r["path"])
    s.next.extra.update(strategy="near", around={"of": "best"})
    studies.save(s)
    assert around.look(studies.load(r["path"]))["runs"] > 0
    out = loop.run_round(studies.load(r["path"]))
    assert out["round"] == 2 and out["status"]["counts"]["done"] == out["runs"]
    text = open(r["path"], encoding="utf-8").read()
    assert "NaN" not in text and any(v is None for p in studies.load(r["path"]).history[1].proposals for v in p.values.values())
    # a file written before: it holds the NaN, its round was never started - it opens, and goes on
    d = json.loads(text)
    d["history"].append({**d["history"][1], "round": 3, "folder": "next/round_3", "sent": True, "proposals": [
        {**p, "run_id": f"n{i}", "state": "pending", "values": {k: float("nan") if v is None else v for k, v in p["values"].items()}} for i, p in enumerate(d["history"][1]["proposals"])]})
    with open(r["path"], "w", encoding="utf-8") as f:
        json.dump(d, f)
    s = studies.load(r["path"])
    assert loop.progress(s)["interrupted"]["left"] == len(s.history[2].proposals)
    out = loop.run_round(s)
    assert out["round"] == 3 and out["status"]["counts"]["done"] == len(s.history[2].proposals)
    assert "NaN" not in open(r["path"], encoding="utf-8").read()


def test_a_round_that_could_not_be_started_says_so(tmp_path, monkeypatch):
    """B4: it said "The app was closed in round 2"."""
    from svcore import launcher as L
    r = study_cases.make("next_pool", SRC, str(tmp_path / "p"))
    loop.run_round(studies.load(r["path"]))
    params = L.write_params
    monkeypatch.setattr(L, "write_params", lambda *a, **k: (_ for _ in ()).throw(L.LauncherError("no such drive")))
    with pytest.raises(L.LauncherError):
        loop.run_round(studies.load(r["path"]))
    now = loop.progress(studies.load(r["path"]))["interrupted"]
    assert now["why"] == "not_started" and now["said"] == "no such drive"
    monkeypatch.setattr(L, "write_params", params)
    out = loop.run_round(studies.load(r["path"]))
    assert out["round"] == 2 and loop.progress(studies.load(r["path"]))["interrupted"] is None
    assert "not_started" not in studies.load(r["path"]).history[1].extra
