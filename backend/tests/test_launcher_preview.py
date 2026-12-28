"""SM-E1 - E3 (owner, 2026-12-22): a program that must start in its own folder, the results folder made before the
runs, and the full command of a few real runs shown before anything is sent."""
import json
import os
import sys

import pytest
from study_clock import no_waiting  # noqa: F401
from fastapi.testclient import TestClient

from app.main import app
from svcore import launcher as L
from svcore import loop
from svcore import study as studies

client = TestClient(app)

# reads a file beside itself by a relative name, as an exe in its bin folder does; never makes its output folder
PROG = """import sys
a = sys.argv[1:]
gain = float(open("config.txt").read())
n = int(a[a.index("-perdata") + 1]); kv = a[a.index("-perdata") + 2:]
assert len(kv) == 2 * n
v = dict(zip(kv[::2], map(float, kv[1::2])))
with open(a[a.index("-o") + 1] + "/statistics_%s.csv" % a[a.index("-per") + 1], "w") as f:
    f.write("azimuth,distance,wind,miss_m\\n%r,%r,%r,%r\\n" % (v["azimuth"], v["distance"], v["wind"], gain * v["azimuth"]))
"""
PAIRS = ["-o", "{{results_dir}}", "-per", "{{run_index}}", "-perdata", "{{param_count}}", "{{param_pairs}}"]


def _study(tmp, submit, **launcher):
    d = {"version": 1, "name": "prev", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"],
                                                   "roles": {"wind": "scenario", "miss_m": "output"},
                                                   "objective": {"expr": "miss_m", "sense": "min"}}],
         "shared": [{"name": "azimuth"}, {"name": "distance"}],
         "search": {"params": {"azimuth": {"text": "10, 30"}, "distance": {"text": "1000, 1500.5"}}},
         "start": {"grid": 2, "scenarios": {"T1": {"wind": [0, 5]}}, "pick": {"how": "all"}},
         "launcher": {"submit": submit, "submit_mode": "run", "local_workers": 2,
                      "results": {"dir": "{{study_dir}}/new/deep/out", "pattern": "statistics_*.csv"}, **launcher}}
    p = tmp / "p.svstudy.json"
    p.write_text(json.dumps(d))
    return str(p)


def _bin(tmp):
    b = tmp / "my app" / "bin"
    b.mkdir(parents=True)
    (b / "prog.py").write_text(PROG)
    (b / "config.txt").write_text("2")
    return str(b / "prog.py")


def test_a_program_starts_in_its_own_folder_and_finds_the_results_folder(tmp_path):
    prog = _bin(tmp_path)
    s = studies.load(_study(tmp_path, [sys.executable, prog, *PAIRS], workdir={"in_program": True}))
    loop.start_round(s)
    out = L.submit(s, wait=True)
    assert out["cwd"] == os.path.dirname(prog).replace(os.sep, "/")
    assert out["results_dir"].endswith("new/deep/out")
    assert L.status(studies.load(s.path))["counts"]["done"] == 8


def test_without_it_the_runs_start_in_the_rounds_folder_as_before(tmp_path):
    s = studies.load(_study(tmp_path, [sys.executable, _bin(tmp_path), *PAIRS]))
    loop.start_round(s)
    assert L.submit(s, wait=True)["cwd"] == "next/round_1"
    assert L.status(studies.load(s.path))["counts"]["done"] == 0          # config.txt is not there: the reason for the option


def test_the_programs_folder_needs_a_full_path_that_exists(tmp_path):
    s = studies.load(_study(tmp_path, ["bin/Program.exe", *PAIRS], workdir={"in_program": True}))
    loop.start_round(s)
    with pytest.raises(L.LauncherError, match="Say in which folder the program is"):
        L.submit(s, wait=True)
    assert all(p.state == "pending" for p in s.history[0].proposals)


def test_a_results_folder_that_cannot_be_made_is_said_before_the_runs(tmp_path):
    (tmp_path / "new").write_text("a file, not a folder")
    s = studies.load(_study(tmp_path, [sys.executable, _bin(tmp_path), *PAIRS]))
    loop.start_round(s)
    with pytest.raises(L.LauncherError, match="cannot be made"):
        L.submit(s, wait=True)


def test_the_preview_is_what_submit_runs_and_writes_nothing(tmp_path):
    path = _study(tmp_path, [sys.executable, _bin(tmp_path), *PAIRS])
    before = open(path).read()
    r = client.post("/api/sweeps/launcher/commands", json={"study": json.loads(before), "study_path": path})
    assert r.status_code == 200, r.text
    d = r.json()
    assert len(d["runs"]) == 3 and d["problems"] == [] and d["unsent"] == []
    assert d["runs"][0]["command"][-8:] == ["-perdata", "3", "azimuth", "10", "distance", "1000", "wind", "0"]
    assert open(path).read() == before and not (tmp_path / "next").exists() and not (tmp_path / "new").exists()
    s = studies.load(path)
    loop.start_round(s)
    assert L.submit(s, dry_run=True)["command"] == d["runs"][0]["command"]
    assert loop.command_preview(s)["runs"][0]["command"] == d["runs"][0]["command"]        # a round there: its own runs


def test_the_preview_says_what_is_not_sent_and_a_program_that_is_not_there(tmp_path):
    gone = os.path.join(str(tmp_path), "bin", "Program.exe")
    d = loop.command_preview(studies.load(_study(tmp_path, [gone, "-o", "{{results_dir}}", "-az", "{{azimuth}}"])))
    assert d["unsent"] == ["distance", "wind"] and gone in d["problems"][0]


def test_monte_carlos_seed_is_sent_by_its_placeholder(tmp_path):
    path = _study(tmp_path, [sys.executable, _bin(tmp_path), "-seed", "{{seed}}", *PAIRS])
    d = json.loads(open(path).read())
    d["monte_carlo"] = {"count": 2, "mode": "per_run"}
    open(path, "w").write(json.dumps(d))
    out = loop.command_preview(studies.load(path))
    assert out["unsent"] == [] and out["runs"][0]["command"][3] == "1" and "seed" not in out["runs"][0]["command"]
    d["launcher"]["submit"] = [sys.executable, "x.py", *PAIRS]
    open(path, "w").write(json.dumps(d))
    assert loop.command_preview(studies.load(path))["unsent"] == ["seed"]


def test_a_study_with_a_parameters_file_shows_its_path_and_no_command_is_said(tmp_path):
    path = _study(tmp_path, [sys.executable, "sim.py", "{{params_file}}"],
                  params_template='{"a": {{azimuth}}, "d": {{distance}}}')
    d = loop.command_preview(studies.load(path))
    assert d["runs"][0]["command"][-1].endswith(".json") and d["unsent"] == ["wind"]
    r = client.post("/api/sweeps/launcher/commands", json={"study_path": _study(tmp_path, [])})
    assert r.status_code == 200 and r.json()["runs"] == []                # SM-E19: no command yet - the folders all the same
    assert r.json()["folders"]["results_dir"] == os.path.join(str(tmp_path), "new", "deep", "out")


def test_the_folders_of_a_round_are_resolved_before_anything_runs(tmp_path):
    """SM-E19: the study's folder, the program's, where a run starts, where round k writes (full, and as the command
    gets it) and what emptying would delete - read only."""
    b = os.path.dirname(_bin(tmp_path))
    path = _study(tmp_path, ["Program.exe", *PAIRS], workdir={"folder": b},
                  results={"dir": "{{program_dir}}/stat/round_{{round}}", "pattern": "stat_*.csv", "relative": True, "clean": "ask"})
    f = client.post("/api/sweeps/launcher/commands", json={"study_path": path, "round": 3}).json()["folders"]
    assert f["round"] == 3 and f["saved"] and f["study_dir"] == str(tmp_path) and f["program_dir"] == b and f["start"] == b
    assert f["results_dir"] == os.path.join(b, "stat", "round_3") and f["results_arg"] == os.path.join("stat", "round_3")
    assert f["pattern"] == "stat_*.csv" and f["error"] == "" and f["clean"] == {"files": 0, "allowed": True, "reason": ""}
    assert not os.path.exists(os.path.join(b, "stat"))                    # nothing was made
    L.mark_folders(studies.load(path))                                    # E1: this study's folder (else its files are left to their owner)
    os.makedirs(f["results_dir"])
    for n in ("stat_1.csv", "stat_2.csv", "other.txt"):
        open(os.path.join(f["results_dir"], n), "w").close()
    c = L.folders_of(studies.load(path), 3)["clean"]
    assert c == {"files": 2, "allowed": True, "reason": ""}             # only the pattern's files are counted
    d = json.loads(open(path).read())
    d["launcher"]["workdir"], d["launcher"]["submit"] = {}, []           # the program folder taken away: said, not raised
    f = client.post("/api/sweeps/launcher/commands", json={"study": d, "study_path": path}).json()["folders"]
    assert "Program folder" in f["error"] and f["results_dir"] == ""
    d["launcher"]["results"] = {"glob": "results/{{table}}/{{run_id}}*"}  # an older study: the glob's folder, nothing to empty
    f = client.post("/api/sweeps/launcher/commands", json={"study": d}).json()["folders"]
    assert f["clean"] is None and not f["saved"] and f["results_dir"].endswith(os.path.join("results", "T1"))


def test_each_placeholder_is_shown_with_its_value(tmp_path):
    run = loop.command_preview(studies.load(_study(tmp_path, [sys.executable, _bin(tmp_path), *PAIRS])))["runs"][0]
    used = {x["name"]: x["value"] for x in run["parts"] if x["used"]}
    assert list(used) == ["results_dir", "run_index", "param_count", "param_pairs"]
    assert (used["run_index"], used["param_count"], used["param_pairs"]) == ("1", "3", "azimuth 10 distance 1000 wind 0")
    more = {x["name"]: x for x in run["parts"] if not x["used"]}
    assert more["azimuth"]["column"] and more["azimuth"]["value"] == "10"


def test_one_run_is_tried_apart_from_the_study(tmp_path):
    path = _study(tmp_path, [sys.executable, _bin(tmp_path), *PAIRS], workdir={"in_program": True})
    before = open(path).read()
    ids = [x["run_id"] for x in loop.command_preview(studies.load(path))["runs"]]
    r = client.post("/api/sweeps/launcher/try", json={"study_path": path, "run_id": ids[-1]})
    assert r.status_code == 200, r.text
    d = r.json()
    assert (d["exit_code"], d["matched"], d["rows"], d["missing_outputs"]) == (0, 1, 1, [])
    assert "miss_m" in d["columns"] and d["files"] == ["results/statistics_8.csv"]
    assert open(path).read() == before and sorted(os.listdir(tmp_path / "next")) == ["try.json", "try_run"] and not (tmp_path / "new").exists()


def test_a_tried_run_that_fails_says_what_the_program_printed(tmp_path):
    path = _study(tmp_path, [sys.executable, _bin(tmp_path), *PAIRS])              # started in the round's folder: no config.txt
    d = loop.try_run(studies.load(path))
    assert d["exit_code"] == 1 and "config.txt" in d["output"] and d["matched"] == 0


def test_a_tried_run_whose_results_lack_the_output_says_the_columns(tmp_path):
    path = _study(tmp_path, [sys.executable, _bin(tmp_path), *PAIRS], workdir={"in_program": True})
    d = json.loads(open(path).read())
    d["tables"][0]["roles"] = {"wind": "scenario", "range_err": "output"}
    open(path, "w").write(json.dumps(d))
    out = loop.try_run(studies.load(path))
    assert out["missing_outputs"] == ["range_err"] and "miss_m" in out["columns"]


def test_an_unsaved_study_and_a_farm_are_not_tried(tmp_path):
    path = _study(tmp_path, [sys.executable, _bin(tmp_path), *PAIRS], local_workers=None, submit_returns="queued")
    with pytest.raises(L.LauncherError, match="farm"):
        loop.try_run(studies.load(path))
    assert client.post("/api/sweeps/launcher/try", json={"study": json.loads(open(path).read())}).status_code == 400


def test_each_round_has_its_own_results_folder_made_by_the_app(tmp_path):      # its runs' files and round_<k>_runs.json
    s = studies.load(_study(tmp_path, [sys.executable, _bin(tmp_path), *PAIRS], workdir={"in_program": True},
                            results={"dir": "stat/round_{{round}}", "pattern": "statistics_*.csv"}))
    loop.start_round(s)
    L.submit(s, wait=True)
    assert len(os.listdir(tmp_path / "stat" / "round_1")) == 9
    loop.round_from_sets(s, 2, ["azimuth", "distance"], [[30.0, 1000.0]], "near", {})
    L.submit(s, wait=True)
    assert len(os.listdir(tmp_path / "stat" / "round_2")) == 3
    assert len(os.listdir(tmp_path / "stat" / "round_1")) == 9
