"""SAVE-1 B3: a study packed to one zip opens wherever it is unpacked; what could not go in is listed."""
import json
import os
import shutil
import zipfile

from fastapi.testclient import TestClient
from study_clock import no_waiting  # noqa: F401
from test_study_save_as import old, ran  # noqa: F401

from app import prefs
from app.main import app
from signalviewer import study as cli
from svcore import loop, study_pack
from svcore import study as S


def _unpack(z, to):
    with zipfile.ZipFile(z) as f:
        names = f.namelist()
        assert all(not n.startswith("/") and "\\" not in n and ".." not in n.split("/") for n in names), names
        f.extractall(to)
    return names


def test_a_packed_study_opens_elsewhere_with_its_results(old, tmp_path):  # noqa: F811
    before = loop.progress(S.load(old))
    z = str(tmp_path / "send.zip")
    got = study_pack.pack(old, S.to_dict(S.load(old)), z)
    assert got["not_in"] == [] and got["only_here"] == [] and got["files"] > 5
    shutil.rmtree(os.path.dirname(old))
    names = _unpack(z, str(tmp_path / "there"))
    assert "pid.svstudy.json" in names and "pid_run.py" in names
    s = S.load(str(tmp_path / "there" / "pid.svstudy.json"))
    after = loop.progress(s)
    assert after["best"] == before["best"] and len(after["points"]) == 2
    out = loop.run_round(S.load(s.path), clean=True)
    assert out["code"] == 0 and out["round"] == 3


def test_without_results_it_is_the_study_before_its_first_round(old, tmp_path):  # noqa: F811
    z = str(tmp_path / "send.zip")
    both = study_pack.preview(old, S.to_dict(S.load(old)))
    assert both["without"]["bytes"] < both["with"]["bytes"]
    study_pack.pack(old, S.to_dict(S.load(old)), z, results=False)
    names = _unpack(z, str(tmp_path / "there"))
    assert not any(n.startswith(("next/", "stat/")) or n.startswith("loop_progress") for n in names), names
    assert not S.load(str(tmp_path / "there" / "pid.svstudy.json")).history


def test_what_cannot_go_in_is_listed(old, tmp_path, capsys, monkeypatch):  # noqa: F811
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    home = os.path.dirname(old)
    shutil.move(os.path.join(home, "next", "round_2"), str(tmp_path / "moved_round_2"))              # moved away
    (tmp_path / "far.csv").write_text("Kp,miss\n1,2\n")
    d = S.to_dict(S.load(old))
    d["tables"][0]["paths"] += [str(tmp_path / "far.csv"), "gone.csv"]
    d["launcher"]["sim_exe"] = "/opt/tools/sim.exe"
    d["launcher"]["results"]["dir"] = str(tmp_path / "out")
    z = str(tmp_path / "s.zip")
    c = TestClient(app, base_url="http://127.0.0.1")
    r = c.post("/api/sweeps/study/pack", json={"study_path": old, "study": d, "target": z}).json()
    codes = {x["code"] for x in r["not_in"]}
    assert {"missing", "round_folder_gone", "file_outside", "results_folder"} <= codes, r["not_in"]
    names = _unpack(z, str(tmp_path / "there"))
    assert "outside/1_far.csv" in names                                                             # a table's own file goes in
    with open(tmp_path / "there" / "pid.svstudy.json", encoding="utf-8") as f:
        back = json.load(f)
    assert "outside/1_far.csv" in back["tables"][0]["paths"] and back["launcher"]["results"]["dir"].startswith("{{study_dir}}")
    # the command line says the same
    assert cli.main(["pack", old, str(tmp_path / "c.zip"), "--no-results"]) == 0
    assert "c.zip" in capsys.readouterr().out
