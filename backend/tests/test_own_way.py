"""The owner's own way of working (rule T; a third signer, 2026-12-25: "my way of working failed at the set-up"): tests/own_way.py."""
import json
import os
import subprocess

import pandas as pd
import pytest
from study_clock import no_waiting  # noqa: F401
from fastapi.testclient import TestClient
from own_way import results, study

from app.main import app
from svcore import launcher as L
from svcore import loop, recorded, sweeps_common, whole
from svcore import study as S

web = TestClient(app)


def _table(path):
    return pd.read_csv(L.whole_table(S.load(path), "T1"))


def test_run_again_with_a_recording_leaves_the_result_of_before(tmp_path):
    """L2: the program calls the result by its inputs, so the run sent again wrote over the first one's file - unasked, with no copy -, and the recording's
    own result was "–"."""
    path = study(tmp_path)
    loop.run_round(S.load(path))
    had, rows = results(tmp_path), _table(path)
    assert len(had) == 6 and (rows.state == "done").all()
    runs = recorded.plan(S.load(path), sets=[{"gain": 2}, {"gain": 3}], scenarios="all")
    got = recorded.run(S.load(path), runs)
    assert len(got) == 4 and all(x["state"] == "done" and x["files"] for x in got), got
    now = results(tmp_path)
    assert not list(tmp_path.rglob("old_*"))                                                      # (the copies made meanwhile are gone: nothing was lost)
    assert {k: v for k, v in now.items() if not k.endswith("_rec.csv")} == had                    # each file of before, byte for byte, in its place
    for x in got:                                                                                 # ... and each run's own result beside its recording
        assert x["result"] == {"miss": x["before"]["miss"]} and x["same_as_before"] is True, x
        mine = [f for f in os.listdir(os.path.join(tmp_path, x["folder"])) if f.startswith("G") and not f.endswith("_rec.csv")]
        assert mine == ["G%g_C%g_M10.csv" % (x["values"]["gain"], x["scenario"]["cross"])], mine
        assert len(x["files"]) == 1 and x["files"][0]["path"].endswith("_rec.csv")
    web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": 1})
    assert _table(path).equals(rows)                                                              # read again: the study's result is still the first one's


def test_a_round_of_the_same_combination_leaves_the_file_of_before(tmp_path):
    """The same, of a round: gain 2 again in round 2 has the file name it had in round 1."""
    path = study(tmp_path, clean="never")
    loop.run_round(S.load(path))
    had = set(results(tmp_path).values())
    loop.run_round(S.load(path), manual={"sets": [{"gain": 2}]})
    everywhere = {f.read_bytes() for f in tmp_path.rglob("G*.csv")}
    assert had <= everywhere and len(everywhere) == 8, sorted(str(f.relative_to(tmp_path)) for f in tmp_path.rglob("G*.csv"))
    for k in (1, 2):
        web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": k})
    t = _table(path)
    assert t.groupby("round").size().to_dict() == {1: 6, 2: 2} and (t.state == "done").all()
    # (two results of one moment have one time on Windows: its clock moves in steps - but none of round 1 is as new as one of round 2)
    assert t[t["round"] == 1].written_at.max() < t[t["round"] == 2].written_at.min()


def test_an_earlier_round_read_again_takes_no_row_of_a_later_one(tmp_path):
    """17: *Empty it* in one folder for every round, then *Read the results now* on round 1: round 2's files came in as rows of no run - 47 against 44."""
    path = study(tmp_path, clean="always")
    loop.run_round(S.load(path))
    loop.run_round(S.load(path), manual={"sets": [{"gain": 4}, {"gain": 5}]})
    rows = _table(path)
    r = web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": 1}).json()
    assert (r["back"], r["unmatched"], r["kept"]["n"]) == (6, 0, 6), r
    assert _table(path).equals(rows) and len(rows) == 10


def _dir(path, d):
    raw = json.loads(open(path).read())
    raw["launcher"]["results"]["dir"] = d
    with open(path, "w") as f:
        json.dump(raw, f)


def test_the_folder_typed_is_the_folder_read(tmp_path):
    """4: `{{study_dir}}/out/glider_a` was typed and `…/glider_a/glider` read: a try's own output counted as files nobody marked, and the app's parameters
    template - which this command does not send - as the program being told where to write."""
    path = study(tmp_path, params_template='{"gain": {{gain}}, "out": "{{results_dir}}"}')
    tried = loop.try_run(S.load(path))
    assert tried["exit_code"] == 0 and tried["matched"] == 1 and tried["rows"] == 1 and "miss" in tried["columns"], tried
    assert not [f for f in tried["files"] if f.startswith("params")], tried["files"]                   # 14: the app's own file is not one it wrote
    loop.run_round(S.load(path))
    s = S.load(path)
    assert L.read_dir(s, "T1", 1) == str(tmp_path / "out" / "glider_a")
    t = _table(path)
    assert len(t) == 6 and (t.state == "done").all()


def test_a_try_leaves_the_results_of_the_rounds(tmp_path):
    path = study(tmp_path)
    loop.run_round(S.load(path))
    had = results(tmp_path)
    r = S.load(path).history[0]
    tried = loop.try_run(S.load(path), run_id=r.proposals[0].run_id, view="sent")
    assert tried["matched"] == 1 and results(tmp_path) == had and not list(tmp_path.rglob("old_*"))


def test_where_the_program_wrote_is_found_and_read(tmp_path):
    """"36 of 36 failed: wrote no result file", with 36 good files on the disk: it says where it looked and where they are, and reads them there."""
    path = study(tmp_path, folder="{{study_dir}}/stat/{{study}}/round_{{round}}")
    tried = loop.try_run(S.load(path))
    assert tried["matched"] == 0 and tried["elsewhere"]["dir"] == "{{study_dir}}/out/glider_a" and tried["elsewhere"]["n"] == 1, tried
    with pytest.raises(L.LauncherError):
        loop.run_round(S.load(path))
    f = whole.failures(S.load(path))
    assert f["n"] == 6 and f["elsewhere"]["dir"] == "{{study_dir}}/out/glider_a" and f["elsewhere"]["n"] == 6 and f["looked"].endswith("round_1"), f
    _dir(path, f["elsewhere"]["dir"])                                                               # *Read them there*
    r = web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": 1}).json()
    assert r["back"] == 6 and whole.failures(S.load(path)) is None
    t = _table(path)
    assert len(t) == 6 and (t.state == "done").all()


def test_no_file_anywhere_says_where_it_looked(tmp_path):
    path = study(tmp_path, folder="{{study_dir}}/stat/x")
    (tmp_path / "bin" / "glider.py").write_text("print('done')\n")
    with pytest.raises(L.LauncherError):
        loop.run_round(S.load(path))
    f = whole.failures(S.load(path))
    assert f["n"] == 6 and f["elsewhere"] is None and f["looked"].replace(os.sep, "/") == "stat/x", f


def test_a_count_typed_as_a_number_follows_the_recording(tmp_path):
    """8: `glider.py 3 {{param_pairs}}`: with `record 1` added the 3 stayed, the program read three pairs, nothing was recorded - and "1 recording" was said."""
    path = study(tmp_path, count="3")
    loop.run_round(S.load(path))
    got = recorded.run(S.load(path), recorded.plan(S.load(path), sets=[{"gain": 2}], scenarios="all"))
    assert len(got) == 2 and all(x["files"] for x in got), got


def test_the_count_before_the_pairs_is_read_as_a_count():
    from svcore import command_reader as cr
    r = cr.read("python glider.py 3 gain 1 cross 0 ../model/config.xml:mass 10")
    assert r["command"] == ["python", "glider.py", "{{param_count}}", "{{param_pairs}}"] and [c["name"] for c in r["columns"]] == ["gain", "cross", "mass"]
    assert not [u for u in r["unsure"] if u["code"] == "positional"]
    r = cr.read("python glider.py 7 gain 1 cross 0")                                  # not their number: it says something else
    assert r["command"][2] == "7"


def test_a_number_in_a_name_is_not_another_rounds_run(tmp_path):
    """The walk: `G7_C4_M10.csv` of a later round, read with round 1 whose run 4 is another combination: "it came back with gain = 7, and was sent 2"."""
    path = study(tmp_path, clean="always", values="1, 2, 3, 7", pick={"how": "first", "n": 3})
    raw = json.loads(open(path).read())
    raw["start"]["scenarios"]["T1"] = {"cross": [0], "mass": [3, 4]}
    with open(path, "w") as f:
        json.dump(raw, f)
    loop.run_round(S.load(path))
    loop.write_next(S.load(path))
    s = S.load(path)
    r = L.written(s)
    import subprocess
    (tmp_path / "aside").mkdir()
    for f in (tmp_path / "out" / "glider_a").glob("G*"):                                      # (*Empty it*)
        f.rename(tmp_path / "aside" / f.name)
    for x in L.commands_of(s, r, r.proposals)["runs"]:                                       # his own launcher runs round 2, in the same folder
        subprocess.run(x["command"], cwd=x["cwd"], check=True, stdout=subprocess.DEVNULL)
    st = L.status(S.load(path), 1, collect=False, save=False)
    assert st["counts"]["done"] == 6 and (st["report"]["match"]["far"], st["report"]["unmatched"]) == (0, 0), st["report"]


def test_keep_them_moves_nothing(tmp_path):
    """"Empty before round 2?" - Keep them: every file of round 1 is where it was; Empty it: moved aside, whole."""
    path = study(tmp_path, values="1, 2, 3, 4, 5, 6", pick={"how": "first", "n": 2})
    loop.run_round(S.load(path))
    had = results(tmp_path)
    loop.run_round(S.load(path), clean=False)
    now = results(tmp_path)
    assert {k: now.get(k) for k in had} == had and len(now) == len(had) + 4               # (a file a new run might write over is copied too: a copy, never a move)
    loop.run_round(S.load(path), clean=True)
    assert len(results(tmp_path)) == 4 and set(now.values()) <= {f.read_bytes() for f in tmp_path.rglob("G*.csv")}


def test_a_written_round_does_not_take_the_result_of_a_sent_one(tmp_path):
    """The walk: round 2 was only written; the same combination, ticked and run as round 3, was counted in both."""
    path = study(tmp_path, values="1, 2, 3, 4", pick={"how": "first", "n": 1}, clean="never")
    loop.run_round(S.load(path))
    loop.write_next(S.load(path))                                                            # gains 2 and 3
    loop.run_round(S.load(path), manual={"sets": [{"gain": 2}]}, clean=False)
    web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": 2})
    s = S.load(path)
    assert [p.state for p in s.history[1].proposals] == ["pending"] * 4 and L.written_now(s)["there"] == 0


def test_the_rest_of_a_written_round_did_not_fail_to_come_back(tmp_path):
    """The walk: he ran some of a written round himself; the others, which nobody sent, were "did not come back"."""
    path = study(tmp_path, values="1, 2, 3, 4", pick={"how": "first", "n": 2}, clean="never")
    loop.write_next(S.load(path))
    s = S.load(path)
    r = L.written(s)
    for x in L.commands_of(s, r, r.proposals[:2])["runs"]:
        subprocess.run(x["command"], cwd=x["cwd"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    web.post("/api/sweeps/launcher/merge", json={"study_path": path, "round": 1})
    got = sweeps_common.computed_on(sweeps_common.load_tables(S.load(path)))
    assert (got["computed_on"]["sent"], got["computed_on"]["back"]) == (2, 2) and "runs_missing" not in {w["code"] for w in got["warnings"]}


SAME_NAME = """
import os, sys
a = sys.argv[1:]
out = a[a.index("-o") + 1]
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, "results.csv"), "w") as h:
    h.write("miss\\n%s\\n" % a[-1])
"""


def test_every_run_wrote_the_same_file(tmp_path):
    """A program that always writes `results.csv`: *Try one* passes, and the round ended with "no result file" and not a word that the runs wrote over
    each other. It is said, with the command that gives each run a folder - and with it the runs come back."""
    path = study(tmp_path, folder="{{study_dir}}/out/round_{{round}}")
    (tmp_path / "bin" / "same.py").write_text(SAME_NAME)
    raw = json.loads(open(path).read())
    raw["launcher"]["submit"] = [raw["launcher"]["submit"][0], "same.py", "-o", "{{results_dir}}", "{{param_pairs}}"]
    with open(path, "w") as f:
        json.dump(raw, f)
    tried = loop.try_run(S.load(path))
    assert tried["matched"] == 1 and tried["one_name"] == {"file": "results.csv", "fix": [{"at": 3, "arg": "{{results_dir}}/run_{{run_index}}"}]}
    with pytest.raises(L.LauncherError):
        loop.run_round(S.load(path))
    assert loop.progress(S.load(path))["looking"] is None                                            # (known at once: not a minute of "still looking")
    f = whole.failures(S.load(path))
    assert f["one_file"] == {"file": "results.csv", "own_folder": False, "fix": [{"at": 3, "arg": "{{results_dir}}/run_{{run_index}}"}]}, f
    raw = json.loads(open(path).read())
    raw["launcher"]["submit"][3] = f["one_file"]["fix"][0]["arg"]
    with open(path, "w") as h:
        json.dump(raw, h)
    assert whole.failures(S.load(path))["one_file"] == {"file": "results.csv", "own_folder": True, "fix": None}
    L.rerun_failed(S.load(path), 1, wait=True)
    L.status(S.load(path), 1)                                                                       # (as the page looks: its table is written)
    t = _table(path)
    assert len(t) == 6 and (t.state == "done").all() and whole.failures(S.load(path)) is None


def test_one_file_with_the_runs_number_is_not_the_same_file(tmp_path):
    path = study(tmp_path, folder="{{study_dir}}/out/round_{{round}}")
    (tmp_path / "bin" / "one.py").write_text("import os, sys\nif sys.argv[2] == '1':\n    open(os.path.join(sys.argv[1], 'r_1.csv'), 'w').write('nothing')\n")
    raw = json.loads(open(path).read())
    raw["launcher"]["submit"] = [raw["launcher"]["submit"][0], "one.py", "{{results_dir}}", "{{run_index}}", "{{param_pairs}}"]
    with open(path, "w") as f:
        json.dump(raw, f)
    with pytest.raises(L.LauncherError):
        loop.run_round(S.load(path))
    assert whole.failures(S.load(path))["one_file"] is None
