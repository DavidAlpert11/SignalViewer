"""EV7: examples/run_envelope - the PID stand-in for the user's exe (statistics_<n>.csv), the wrapper way
(sweep_wrapper.py --envelope, --sim pid_run.py in its process), a merge program, the two optimizers - run from the app
round after round; and study templates (File ▾ Save the study as a template, Run from the app ▸ From a template)."""
import csv
import filecmp
import json
import os
import shutil
import sys

import pytest
from study_clock import no_waiting  # noqa: F401
from fastapi.testclient import TestClient

from svcore import loop, run_pool, study_templates
from svcore import study as S
from svcore.launch import outside

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EX = os.path.join(ROOT, "examples", "run_envelope")
COLS = ["Kp", "Ki", "Kd", "wind", "overshoot", "settling_time", "motor_sat", "energy", "phase_margin", "run_id"]


def _copy(tmp):
    for f in os.listdir(EX):
        if f.endswith((".py", ".json")):
            shutil.copy(os.path.join(EX, f), tmp)
    return tmp


def _run(script, *args):
    return outside.run([sys.executable, os.path.join(EX, script), *map(str, args)], str(EX))


def test_pid_run_writes_a_statistics_file_of_the_owners_shape(tmp_path):
    p = tmp_path / "p.json"
    p.write_text(json.dumps({"run_id": "r7", "Kp": 1, "Ki": 1, "Kd": 10, "wind": 5, "out_dir": str(tmp_path / "res")}))
    assert _run("pid_run.py", p).returncode == 0 and _run("pid_run.py", p).returncode == 0
    files = sorted(os.listdir(tmp_path / "res"))
    assert files == ["statistics_1.csv", "statistics_2.csv"]                 # any name: the next free number
    rows = list(csv.DictReader(open(tmp_path / "res" / "statistics_1.csv")))
    assert list(rows[0]) == COLS and len(rows) == 1 and rows[0]["run_id"] == "r7"
    assert open(tmp_path / "res" / "statistics_1.csv").read() == open(tmp_path / "res" / "statistics_2.csv").read()   # deterministic
    assert float(rows[0]["overshoot"]) < 5 and float(rows[0]["phase_margin"]) > 45      # this set holds
    p.write_text(json.dumps({"run_id": "r8", "Kp": 2, "Ki": 5, "Kd": 1, "wind": 10, "out": str(tmp_path / "one.csv")}))
    assert _run("pid_run.py", p).returncode == 0
    row = next(csv.DictReader(open(tmp_path / "one.csv")))
    assert row["run_id"] == "r8" and float(row["overshoot"]) > 5                     # the exact file; this one fails


def test_merge_example(tmp_path):
    res = tmp_path / "res"
    res.mkdir()
    head = ",".join(COLS) + "\n"
    (res / "statistics_1.csv").write_text(head + "1,1,1,0,1,1,0,1,50,b\n")
    (res / "statistics_2.csv").write_text(head + "2,1,1,0,2,1,0,1,50,a\n" + "1,1,1,0,9,1,0,1,50,b\n")
    assert _run("merge_example.py", res, tmp_path / "m.csv").returncode == 0
    rows = list(csv.DictReader(open(tmp_path / "m.csv")))
    assert [r["run_id"] for r in rows] == ["a", "b"] and rows[1]["overshoot"] == "9"
    assert _run("merge_example.py", tmp_path / "none", tmp_path / "m2.csv").returncode == 1


def test_the_wrapper_is_the_demos_own_copy():
    assert filecmp.cmp(os.path.join(EX, "sweep_wrapper.py"), os.path.join(ROOT, "examples", "smart_sweep_demo", "sweep_wrapper.py"), shallow=False)


def test_the_envelope_counted():
    s = S.load(os.path.join(EX, "pid.svstudy.json"))
    c = run_pool.of_study(s).count()
    assert (c["sets"], c["runs"]) == (2 * 401 * 16, 2 * 401 * 16 * 3)


@pytest.mark.parametrize("name, how", [("pid.svstudy.json", "genetic"), ("pid_wrapper.svstudy.json", "external")])
def test_both_ways_run_round_after_round(tmp_path, name, how):
    path = os.path.join(_copy(tmp_path), name)
    for _ in range(2):
        out = loop.run_round(S.load(path), clean=True)
        assert out["code"] == 0 and out["status"]["report"]["back"] == out["runs"] == 60, out["status"]["report"]
    s = S.load(path)
    assert [r.extra.get("strategy") for r in s.history] == ["pool", how]
    r1 = os.path.join(s.folder, s.history[0].folder)
    if name == "pid.svstudy.json":                                 # an exe per run: statistics_<n>.csv, matched by run_id
        assert sorted(os.listdir(os.path.join(r1, "results")))[:3] == ["round_1_runs.json", "statistics_1.csv", "statistics_10.csv"]
    else:                                                          # the wrapper's one file is the round's table
        assert os.path.isfile(os.path.join(r1, "all_runs.csv"))
    p = loop.progress(S.load(path))
    assert len(p["points"]) == 2 and p["best"]["score"] is not None


def test_the_examples_fit_the_schema():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.load(open(os.path.join(ROOT, "docs", "dev", "study.schema.json"), encoding="utf-8"))
    for f in ("pid.svstudy.json", "pid_wrapper.svstudy.json"):
        jsonschema.validate(json.load(open(os.path.join(EX, f), encoding="utf-8")), schema)


def test_study_wrap_runs_a_script_whose_main_is_not_main_argv(tmp_path):
    """`study wrap` runs any Python script in the app's own process: main(argv) when it is that, else as __main__
    (my_optimizer.py's main(state, out))."""
    from signalviewer import study as cli
    state = {"study": "x", "round": 2, "want": 3, "names": ["a"], "params": [{"name": "a", "values": [1.0, 2.0, 3.0, 4.0]}],
             "runs": [{"values": {"a": 2.0}, "holds": True, "score": 1.0}], "goal": [], "tried": [[2.0]], "conditions": []}
    (tmp_path / "s.json").write_text(json.dumps(state))
    assert cli.main(["wrap", os.path.join(EX, "my_optimizer.py"), str(tmp_path / "s.json"), str(tmp_path / "o.csv")]) == 0
    assert (tmp_path / "o.csv").read_text().splitlines()[0] == "a"


# ------------------------------------------------------------------ study templates

def _client(monkeypatch, tmp_path):
    from app import prefs
    from app.main import app
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    return TestClient(app)


def test_a_study_saved_as_a_template_and_started_again(tmp_path):
    (tmp_path / "a").mkdir()
    path = os.path.join(_copy(tmp_path / "a"), "pid.svstudy.json")
    loop.run_round(S.load(path), clean=True)
    d = S.to_dict(S.load(path))
    assert d["history"]
    t = study_templates.save(str(tmp_path / "tpl"), "My PID", d, os.path.dirname(path))
    saved = json.load(open(t))
    assert "history" not in saved and saved["template"]["name"] == "My PID"
    assert set(saved["template"]["files"]) == {"pid_run.py"}                       # what it runs from its own folder
    assert [e["name"] for e in study_templates.listing(str(tmp_path / "tpl"), [os.path.join(EX, "pid.svstudy.json")])] == \
        ["PID in wind: an exe per run", "My PID"]
    st = study_templates.start(t)
    assert "history" not in st["study"] and "template" not in st["study"] and st["study"]["next"]["strategy"] == "genetic"
    new = tmp_path / "b"
    new.mkdir()
    (new / "pid_run.py").write_text("# mine")
    assert study_templates.write_companions(t, str(new)) == []                      # never over a file already there
    os.remove(new / "pid_run.py")
    assert study_templates.write_companions(t, str(new)) == [str(new / "pid_run.py")]
    with pytest.raises(study_templates.TemplateError, match="cannot be a template's name"):
        study_templates.save(str(tmp_path / "tpl"), "a/b", d)


def test_the_study_template_routes(monkeypatch, tmp_path):
    c = _client(monkeypatch, tmp_path)
    r = c.get("/api/sweeps/study/templates").json()
    assert [x["kind"] for x in r["templates"]] == ["example", "example"]
    ex = r["templates"][0]["path"]
    st = c.post("/api/sweeps/study/templates/start", json={"path": ex}).json()
    assert st["files"] == ["pid_run.py"] and "history" not in st["study"]
    target = tmp_path / "work" / "mine.svstudy.json"
    target.parent.mkdir()
    out = c.post("/api/sweeps/study/save", json={"path": str(target), "study": st["study"], "template": ex}).json()
    assert out["written"] == [str(tmp_path / "work" / "pid_run.py")] and os.path.isfile(target)
    saved = c.post("/api/sweeps/study/templates/save", json={"name": "Mine", "study": st["study"], "study_path": str(target)}).json()
    assert [x["name"] for x in saved["templates"] if x["kind"] == "mine"] == ["Mine"]
    assert c.post("/api/sweeps/study/templates/delete", json={"path": ex}).status_code == 400   # an example's is not yours
    left = c.post("/api/sweeps/study/templates/delete", json={"path": saved["path"]}).json()
    assert [x["kind"] for x in left["templates"]] == ["example", "example"]


def test_the_example_opens_from_a_copy_of_its_own(monkeypatch, tmp_path):
    """It writes its rounds beside its study: Help ▸ Examples opens a copy in ~/.signalviewer/examples_work (the
    installed folder may not be writable; from source it is the repository's); a copy already there is kept."""
    c = _client(monkeypatch, tmp_path)
    r = c.post("/api/examples/runEnvelope/prepare").json()
    work = os.path.join(str(tmp_path / "home"), "examples_work", "run_envelope")
    assert r["open"] == "study" and r["paths"][-1] == os.path.join(work, "pid.svstudy.json")
    assert sorted(os.listdir(work)) == ["controller_run.py", "merge_example.py", "my_optimizer.py", "optuna_optimizer.py", "pid.svstudy.json",
                                        "pid_run.py", "pid_wrapper.svstudy.json", "sweep_wrapper.py"]
    with open(r["paths"][-1], "a") as f:
        f.write(" ")
    c.post("/api/examples/runEnvelope/prepare")
    assert open(r["paths"][-1]).read().endswith(" ")                              # kept, not copied over
