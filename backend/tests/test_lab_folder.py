"""RL-I (lecturer M3): a lab folder read before ~/.signalviewer - templates and default settings for every user of a
machine, read-only; the user's own on top; no lab folder, nothing changes."""
import json
import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, ".."))
from fastapi.testclient import TestClient  # noqa: E402

import app.prefs as prefs  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)
TAB = {"name": "T", "rows": 1, "cols": 1, "plots": [{"title": "P", "signals": [{"name": "Speed", "slot": "main"}]}]}


def tpl(name, **kw):
    return {"version": 2, "name": name, "slots": [{"id": "main", "name": "File"}], "tabs": [TAB], **kw}


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    monkeypatch.setattr(prefs, "TEMPLATE_DIR", str(tmp_path / "home" / "templates"))
    monkeypatch.delenv(prefs.LAB_ENV, raising=False)
    monkeypatch.setattr(prefs, "_RUN_DIR", str(tmp_path / "nowhere"))       # a lab/ in the checkout is not read
    os.makedirs(tmp_path / "home")
    return tmp_path / "home"


@pytest.fixture
def lab(tmp_path, monkeypatch, home):
    d = tmp_path / "lab"
    (d / "templates").mkdir(parents=True)
    (d / "templates" / "Servo-lab.json").write_text(json.dumps(tpl("Servo lab")), encoding="utf-8")
    (d / "templates" / "broken.json").write_text("{not json", encoding="utf-8")
    (d / "settings.json").write_text(json.dumps({"lang": "he", "uiScale": 1.25, "presenter": True}), encoding="utf-8")
    monkeypatch.setenv(prefs.LAB_ENV, str(d))
    return d


def test_no_lab_folder_changes_nothing(home):
    prefs.update_ui_settings({"lang": "en"})
    assert prefs.lab_dir() is None and prefs.lab_templates() == []
    assert prefs.ui_settings() == {"lang": "en"}
    r = client.get("/api/lab").json()
    assert r["folder"] is None and r["exists"] is False and r["templates"] == 0


def test_lab_templates_are_offered_read_only_with_the_built_in_ones(lab, home):
    r = client.get("/api/templates").json()
    labs = [t for t in r["builtin"] if t.get("lab")]
    assert [t["id"] for t in labs] == ["Servo-lab"]          # the broken file is left out, not an error
    assert labs[0]["builtin"] is True and labs[0]["group"] == "Lab"
    assert r["templates"] == []
    # deleting it from the app does not touch the lab's folder
    client.delete("/api/templates/Servo-lab")
    assert (lab / "templates" / "Servo-lab.json").is_file()
    # the command line sees it too (prefs.list_templates)
    assert [t["id"] for t in prefs.list_templates()] == ["Servo-lab"]


def test_a_users_own_template_of_the_same_id_wins(lab, home):
    client.post("/api/templates", json={"template": {**tpl("Servo lab"), "description": "mine"}})
    r = client.get("/api/templates").json()
    assert not [t for t in r["builtin"] if t.get("lab")]
    assert [t["description"] for t in r["templates"]] == ["mine"]
    assert [t.get("lab") for t in prefs.list_templates()] == [None]
    assert not (lab / "templates" / "Servo-lab-2.json").exists()


def test_lab_settings_are_defaults_and_the_users_win(lab, home):
    assert prefs.ui_settings()["lang"] == "he"
    out = client.put("/api/settings", json={"changes": {"lang": "en"}}).json()
    s = out.get("settings", out)
    assert s["lang"] == "en" and s["uiScale"] == 1.25
    # only the user's change is written to the user's file; the lab's file is never written
    assert json.loads((home / "ui_settings.json").read_text(encoding="utf-8")) == {"lang": "en"}
    assert json.loads((lab / "settings.json").read_text(encoding="utf-8"))["lang"] == "he"
    # removing the user's own value falls back to the lab's
    prefs.update_ui_settings({"lang": None})
    assert prefs.ui_settings()["lang"] == "he"
    info = client.get("/api/lab").json()
    assert info["exists"] and info["fromEnv"] and info["templates"] == 1 and info["settings"] == ["lang", "presenter", "uiScale"]


def test_a_damaged_lab_settings_file_gives_no_defaults(lab, home):
    (lab / "settings.json").write_text("[1, 2]", encoding="utf-8")
    assert prefs.ui_settings() == {}


def test_a_lab_folder_beside_the_packaged_app(tmp_path, monkeypatch, home):
    exe_dir = tmp_path / "SignalViewer"
    (exe_dir / "lab").mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe_dir / "SignalViewer.exe"))
    assert prefs.lab_dir() == str(exe_dir / "lab")
    (exe_dir / "lab").rmdir()
    assert prefs.lab_dir() is None


def test_a_lab_folder_beside_signal_viewer_bat(tmp_path, monkeypatch, home):
    """The portable package and the installed one: <folder>/runtime, <folder>/app/run.py - the lab beside them."""
    pkg = tmp_path / "SignalViewer"
    (pkg / "app").mkdir(parents=True)
    (pkg / "app" / "run.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(prefs, "_RUN_DIR", str(pkg / "app"))
    assert prefs.lab_dir() is None
    (pkg / "lab").mkdir()
    assert prefs.lab_dir() == str(pkg / "lab")
    # SV_LAB_DIR wins (a network share)
    monkeypatch.setenv(prefs.LAB_ENV, str(tmp_path / "share"))
    assert prefs.lab_dir() == str(tmp_path / "share")


def test_the_lab_folder_also_gives_study_templates_structures_and_its_files(lab, home, monkeypatch):
    """RC2: lab/study_templates (Sweeps ▸ From a template, read-only), lab/structures (the structure library and its
    decoding templates), lab/examples (a place in the Open dialog)."""
    import shutil
    root = os.path.join(HERE, "..", "..", "examples")
    lab_dir = os.environ[prefs.LAB_ENV]
    os.makedirs(os.path.join(lab_dir, "study_templates"))
    shutil.copy(os.path.join(root, "run_envelope", "pid.svstudy.json"), os.path.join(lab_dir, "study_templates", "Lab PID.svstudy.json"))
    os.makedirs(os.path.join(lab_dir, "structures"))
    for f in ("sensor.svmsg.json", "link.svdecode.json"):
        shutil.copy(os.path.join(root, "serial_link", f), os.path.join(lab_dir, "structures", f))
    os.makedirs(os.path.join(lab_dir, "examples"))
    monkeypatch.setattr("app.routes.messages.structures_dir", lambda: str(home / "structures"))

    tpls = client.get("/api/sweeps/study/templates").json()["templates"]
    mine = [t for t in tpls if t["kind"] == "lab"]
    assert len(mine) == 1 and mine[0]["path"].endswith("Lab PID.svstudy.json")
    assert client.post("/api/sweeps/study/templates/delete", json={"path": mine[0]["path"]}).status_code == 400
    assert client.post("/api/sweeps/study/templates/start", json={"path": mine[0]["path"]}).json()["study"]

    lib = client.get("/api/messages/library").json()["items"]
    assert [i["file"] for i in lib if i["source"] == "lab"] == ["sensor.svmsg.json"]
    decs = client.get("/api/messages/decodings").json()["items"]
    assert [d["file"] for d in decs if d.get("lab")] == ["link.svdecode.json"]

    std = client.get("/api/fs/places").json()["standard"]
    assert {"id": "lab", "path": os.path.join(lab_dir, "examples")} in std
    assert set(client.get("/api/lab").json()["folders"]) == {"templates", "study_templates", "structures", "examples"}


def test_no_lab_folder_no_lab_place(home):
    assert all(s["id"] != "lab" for s in client.get("/api/fs/places").json()["standard"])
    assert all(t["kind"] != "lab" for t in client.get("/api/sweeps/study/templates").json()["templates"])
