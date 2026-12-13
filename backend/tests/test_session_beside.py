"""B2 (lecturer's review): a session copied with its folder (a USB stick, another PC) finds its files beside it."""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)
STATE = {"ws": {"tabs": [], "activeTab": None}, "derived": [], "ui": {}}


def _save(folder, runs):
    return client.post("/api/session/save", json={"path": str(folder / "lab2.svsession"),
                                                  "state": {**STATE, "runs": runs}}).json()["path"]


def test_saved_session_moved_with_its_folder_finds_its_files(tmp_path):
    lab = tmp_path / "lab_handout"
    (lab / "data").mkdir(parents=True)
    (lab / "my_run.csv").write_bytes(b"t,x\n0,1\n1,2\n")
    (lab / "data" / "ref.csv").write_bytes(b"t,x\n0,1\n1,3\n")
    p = _save(lab, [{"id": "r0", "path": str(lab / "my_run.csv")}, {"id": "r1", "path": str(lab / "data" / "ref.csv")}])
    saved = json.load(open(p, encoding="utf-8"))
    assert [r["relPath"] for r in saved["runs"]] == ["my_run.csv", "data/ref.csv"]
    moved = tmp_path / "usb" / "lab2"
    shutil.move(str(lab), str(moved))
    runs = client.post("/api/session/load", json={"path": str(moved / "lab2.svsession")}).json()["state"]["runs"]
    assert [os.path.normcase(r["path"]) for r in runs] == [os.path.normcase(str(moved / "my_run.csv")),
                                                           os.path.normcase(str(moved / "data" / "ref.csv"))]


def test_old_session_without_relative_paths_finds_a_file_by_name_beside_it(tmp_path):
    (tmp_path / "s01.csv").write_bytes(b"t,x\n0,1\n1,2\n")
    doc = {"format": "signalviewer-session", "version": 3, **STATE,
           "runs": [{"id": "r0", "path": "C:\\Users\\lecturer\\lab\\s01.csv"}, {"id": "r1", "path": "/gone/other.csv"}]}
    (tmp_path / "old.svsession").write_text(json.dumps(doc), encoding="utf-8")
    runs = client.post("/api/session/load", json={"path": str(tmp_path / "old.svsession")}).json()["state"]["runs"]
    assert os.path.normcase(runs[0]["path"]) == os.path.normcase(str(tmp_path / "s01.csv"))
    assert runs[1]["path"] == "/gone/other.csv"            # not found: left as it was, for Locate…
