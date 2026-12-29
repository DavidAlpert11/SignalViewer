"""SAVE-1 A3 / A4: *Save as* - the rounds taken along, left or started without; the progress points in the same folder."""
import json
import os
import shutil

import pytest
from fastapi.testclient import TestClient
from study_clock import no_waiting  # noqa: F401

from app import prefs
from app.main import app
from svcore import loop, study_move, study_save
from svcore import study as S

EX = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "run_envelope"))


@pytest.fixture(scope="module")
def ran(tmp_path_factory):
    """The PID example with two rounds run."""
    d = tmp_path_factory.mktemp("ran") / "old"
    d.mkdir()
    for f in os.listdir(EX):
        if f.endswith((".py", ".json")):
            shutil.copy(os.path.join(EX, f), d)
    path = str(d / "pid.svstudy.json")
    for _ in range(2):
        loop.run_round(S.load(path), clean=True)
    return d


@pytest.fixture
def old(ran, tmp_path):
    d = tmp_path / "old"
    shutil.copytree(ran, d)
    return str(d / "pid.svstudy.json")


def _files(folder):
    return {os.path.relpath(os.path.join(r, f), folder): os.path.getsize(os.path.join(r, f)) for r, _d, fs in os.walk(folder) for f in fs}


def _save_as(old, new, rounds):
    d = S.to_dict(S.load(old))
    return study_save.save_edits(new, d, None, was=old, rounds=rounds)


def test_take_the_rounds_along(old, tmp_path):
    before = loop.progress(S.load(old))
    had = _files(os.path.dirname(old))
    new = str(tmp_path / "new" / "pid.svstudy.json")
    _save_as(old, new, "take")
    assert _files(os.path.dirname(old)) == had                                # nothing changed in the old one
    shutil.rmtree(os.path.dirname(old))                                       # ... and nothing of it is needed
    s = S.load(new)
    after = loop.progress(s)
    assert after["best"] == before["best"] and len(after["points"]) == 2 and after["runs"] == before["runs"]
    assert s.tables[0].paths == ["next/round_*/collected_T1.csv"] and len(s.table_files(s.tables[0])) == 2
    assert os.path.isfile(str(tmp_path / "new" / "pid_run.py"))
    out = loop.run_round(S.load(new), clean=True)                             # and it goes on
    assert out["code"] == 0 and out["round"] == 3 and out["status"]["report"]["back"] == out["runs"]


def test_leave_the_rounds_where_they_are(old, tmp_path):
    before = loop.progress(S.load(old))
    had = _files(os.path.dirname(old))
    new = str(tmp_path / "new" / "pid.svstudy.json")
    _save_as(old, new, "leave")
    s = S.load(new)
    after = loop.progress(s)
    assert after["best"] == before["best"] and len(after["points"]) == 2
    assert not os.path.isdir(str(tmp_path / "new" / "next")) and len(s.table_files(s.tables[0])) == 2
    out = loop.run_round(S.load(new), clean=True)
    assert out["code"] == 0 and out["round"] == 3 and out["status"]["report"]["back"] == out["runs"]
    assert _files(os.path.dirname(old)) == had                                # the new round went beside the new study
    assert len(S.load(new).table_files(S.load(new).tables[0])) == 3


def test_start_without_rounds(old, tmp_path):
    new = str(tmp_path / "new" / "pid.svstudy.json")
    _save_as(old, new, "none")
    s = S.load(new)
    assert not s.history and s.table_files(s.tables[0]) == [] and os.path.isfile(str(tmp_path / "new" / "pid_run.py"))
    assert not os.path.isdir(str(tmp_path / "new" / "next")) and loop.points(s) == []
    out = loop.run_round(s, clean=True)
    assert out["code"] == 0 and out["round"] == 1


def test_save_as_in_the_same_folder_keeps_the_points_and_the_best(old):
    before = loop.progress(S.load(old))
    new = old.replace("pid.svstudy", "pid2.svstudy")
    _save_as(old, new, "")
    for p in (old, new):
        got = loop.progress(S.load(p))
        assert len(got["points"]) == 2 and got["best"] == before["best"], p


def test_the_question_says_what_would_be_copied(old, tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    c = TestClient(app, base_url="http://127.0.0.1")
    d = c.post("/api/sweeps/study/open", json={"study_path": old}).json()["study"]
    ask = c.post("/api/sweeps/study/save-as/preview", json={"was": old, "path": str(tmp_path / "new" / "p"), "study": d}).json()
    assert (ask["rounds"], ask["done"], ask["other_folder"]) == (2, 120, True) and ask["files"] > 4 and ask["bytes"] > 1000
    same = c.post("/api/sweeps/study/save-as/preview", json={"was": old, "path": os.path.join(os.path.dirname(old), "b"), "study": d}).json()
    assert not same["other_folder"] and not os.path.exists(str(tmp_path / "new"))           # asking writes nothing
    r = c.post("/api/sweeps/study/save", json={"path": str(tmp_path / "new" / "p"), "study": d, "was": old, "rounds": "take"})
    assert r.status_code == 200 and os.path.isdir(str(tmp_path / "new" / "next"))


def test_nothing_is_written_over_another_file(old, tmp_path):
    (tmp_path / "new").mkdir()
    (tmp_path / "new" / "pid_run.py").write_text("another\n")
    new = str(tmp_path / "new" / "pid.svstudy.json")
    with pytest.raises(ValueError, match="already has a different pid_run.py"):
        _save_as(old, new, "take")
    assert os.listdir(tmp_path / "new") == ["pid_run.py"]
    with pytest.raises(ValueError, match="rounds:"):
        study_move.plan(old, new, json.loads(open(old, encoding="utf-8").read()), "all")
