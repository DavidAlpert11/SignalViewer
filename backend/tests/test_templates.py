"""Template files: one JSON per template, version-1 migration, import / export, validation."""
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


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path))
    monkeypatch.setattr(prefs, "TEMPLATE_DIR", str(tmp_path / "templates"))
    return tmp_path


def tpl(name, **kw):
    return {"version": 2, "name": name, "slots": [{"id": "main", "name": "File"}], "tabs": [TAB], **kw}


def test_save_list_replace_delete(home):
    a = client.post("/api/templates", json={"template": tpl("Pressure check")}).json()["template"]
    assert a["id"] == "Pressure-check" and os.path.isfile(home / "templates" / "Pressure-check.json")
    # a new template with a taken name gets a free id; saving with its id replaces it
    b = client.post("/api/templates", json={"template": tpl("Pressure check"), "replace": False}).json()["template"]
    assert b["id"] == "Pressure-check-2"
    client.post("/api/templates", json={"template": {**a, "description": "edited"}})
    r = client.get("/api/templates").json()
    assert r["folder"].endswith("templates")
    by = {x["id"]: x for x in r["templates"]}
    assert by["Pressure-check"]["description"] == "edited" and len(by) == 2
    client.delete("/api/templates/Pressure-check-2")
    assert [x["id"] for x in client.get("/api/templates").json()["templates"]] == ["Pressure-check"]


def test_collection_and_hebrew_names(home):
    c = client.post("/api/templates", json={"template": {"version": 2, "name": "סקירה מלאה", "slots": [{"id": "main", "name": "קובץ"}],
                                                          "tabs": [], "includes": ["bi-ap-attitude", "Pressure-check"]}}).json()["template"]
    assert c["id"] == "סקירה-מלאה" and c["includes"] == ["bi-ap-attitude", "Pressure-check"]
    assert client.post("/api/templates", json={"template": {"version": 2, "name": "x", "slots": [{"id": "m", "name": "f"}], "tabs": []}}).status_code == 400


def test_version1_file_is_migrated(home):
    (home / "templates.json").write_text(json.dumps([{"name": "Old view", "rows": 2, "cols": 1, "plots": TAB["plots"] * 2}]), encoding="utf-8")
    r = client.get("/api/templates").json()["templates"]
    assert len(r) == 1 and r[0]["version"] == 2 and r[0]["tabs"][0]["rows"] == 2 and r[0]["slots"][0]["id"] == "main"
    assert not (home / "templates.json").exists() and (home / "templates.json.migrated").exists()


def test_export_import_and_bad_files(home, tmp_path):
    client.post("/api/templates", json={"template": tpl("A")})
    client.post("/api/templates", json={"template": tpl("B")})
    out = tmp_path / "share.json"
    client.post("/api/templates/export", json={"path": str(out), "ids": ["A", "B"]})
    data = json.loads(out.read_text(encoding="utf-8"))
    assert [t["name"] for t in data["templates"]] == ["A", "B"] and "file" not in data["templates"][0]
    imp = client.post("/api/templates/import", json={"path": str(out)}).json()["templates"]
    assert [t["id"] for t in imp] == ["A-2", "B-2"]                      # imported next to the originals
    bad = tmp_path / "bad.json"
    bad.write_text('{"hello": 1}', encoding="utf-8")
    assert client.post("/api/templates/import", json={"path": str(bad)}).status_code == 400
    (home / "templates" / "broken.json").write_text("{not json", encoding="utf-8")
    assert any(t.get("broken") for t in client.get("/api/templates").json()["templates"])


def test_choose_templates_folder(home, tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "DEFAULT_TEMPLATE_DIR", str(home / "templates"))
    client.post("/api/templates", json={"template": tpl("Kept")})
    shared = tmp_path / "shared"
    shared.mkdir()
    (shared / "Kept.json").write_text('{"keep": "theirs"}', encoding="utf-8")   # same name there: not overwritten
    client.post("/api/templates", json={"template": tpl("Second")})
    r = client.post("/api/templates/folder", json={"path": str(shared)}).json()
    assert r["folder"] == str(shared) and r["copied"] == 1 and not r["default"]
    assert (shared / "Kept.json").read_text(encoding="utf-8") == '{"keep": "theirs"}'
    # remembered, and used for listing / saving from now on
    assert json.loads((home / "settings.json").read_text())["templateDir"] == str(shared)
    client.post("/api/templates", json={"template": tpl("New there")})
    assert (shared / "New-there.json").is_file()
    assert client.get("/api/templates").json()["folder"] == str(shared)
    # back to the default folder; old files stay where they were
    r = client.post("/api/templates/folder", json={"path": None}).json()
    assert r["default"] and r["folder"] == str(home / "templates")
    assert "templateDir" not in json.loads((home / "settings.json").read_text())


def test_unusable_templates_folder_is_refused(home, tmp_path):
    blocker = tmp_path / "a_file"
    blocker.write_text("x")
    assert client.post("/api/templates/folder", json={"path": str(blocker / "sub")}).status_code == 400


def test_first_run_default_folder_is_available(home, monkeypatch):
    """F14: on a first run (no template saved yet) the library said "The templates folder is not
    available". The default folder is made when asked about; a chosen folder that is gone is not."""
    monkeypatch.setattr(prefs, "DEFAULT_TEMPLATE_DIR", str(home / "templates"))
    assert not (home / "templates").exists()
    r = client.get("/api/templates").json()
    assert r["exists"] and r["default"] and (home / "templates").is_dir()
    gone = home / "usb" / "templates"
    monkeypatch.setattr(prefs, "TEMPLATE_DIR", str(gone))
    r = client.get("/api/templates").json()
    assert not r["exists"] and not gone.exists()


def test_default_tabs_optional_and_cleaned(home):
    """U1: `defaultTabs` (the tabs opened without asking) is optional; junk is dropped, never an error."""
    two = [TAB, {**TAB, "name": "U"}]
    a = client.post("/api/templates", json={"template": tpl("Two", tabs=two, defaultTabs=["U", "U", "", 3])}).json()["template"]
    assert a["defaultTabs"] == ["U"]
    b = client.post("/api/templates", json={"template": tpl("Old", tabs=two)}).json()["template"]
    assert "defaultTabs" not in b                                   # an old template stays as it was
    c = client.post("/api/templates", json={"template": tpl("Bad", tabs=two, defaultTabs="U")}).json()["template"]
    assert "defaultTabs" not in c
    # resolve (also the command line's batch reports) still opens every tab when nothing is chosen
    import svcore.templates as T
    assert len(T.expand(a, [a])["tabs"]) == 2


def test_builtin_reviews_name_existing_default_tabs():
    """The built-in full reviews open Attitude + Flight by default (owner, 2026-11-07); the names must exist.
    UR2: the ArduPilot review opens on Flight first (its map beside the plots)."""
    import svcore.templates as T
    b = T.builtin_templates()
    for tid in ("bi-ap-review", "bi-mav-review"):
        t = next(x for x in b if x["id"] == tid)
        names = [x["name"] for x in T.expand(t, b)["tabs"]]
        assert sorted(t["defaultTabs"]) == ["Attitude", "Flight"] and set(t["defaultTabs"]) <= set(names)


def test_the_any_data_generators_are_first_and_the_ui_judges_their_fit():
    """CC15: Actuator effort, Frequency content and Many runs as an envelope are built-in generators of the *Any data*
    group, ahead of the flight-log groups; the effort and envelope fits are the UI's (it knows the names and how many
    files share a signal), the envelope's slot is every open file."""
    from svcore import templates as T
    b = T.builtin_templates()
    ids = [t["id"] for t in b]
    for i in ("bi-effort", "bi-spectrum", "bi-envelope"):
        assert next(t for t in b if t["id"] == i)["group"] == "general"
    first_flight = min(k for k, t in enumerate(b) if t["group"] != "general")
    assert max(ids.index(i) for i in ("bi-effort", "bi-spectrum", "bi-envelope")) < first_flight
    runs = [{"id": f"r{k}", "path": f"/x/run{k}.csv", "format": "csv", "signals": [{"name": "u"}, {"name": "y"}]} for k in range(3)]
    by = {t["id"]: t for t in b}
    assert T.fit(by["bi-effort"], b, runs) is None and T.fit(by["bi-envelope"], b, runs) is None
    assert T.fit(by["bi-spectrum"], b, runs) == 1.0
    assert T.auto_bind(T.expand(by["bi-envelope"], b), runs) == {"main": T.ALL}


def test_a_plots_made_lines_are_drawn_for_the_recipes_made_again():
    """US-1: a template's made (derived) signals come back when their recipe could be made on the new files - each
    where it stood among the plot's lines; one that could not is simply not there (the UI names it)."""
    from svcore import templates as tplm
    runs = [{"id": "r1", "format": "csv", "signals": [{"name": "Temp"}, {"name": "Pressure"}]}]
    t = {"id": "t", "name": "T", "slots": [{"id": "main", "name": "File"}], "tabs": [{"name": "A", "rows": 2, "cols": 1, "plots": [
        {"title": "p1", "signals": [{"name": "Temp"}], "made": [{"name": "diff", "at": 0, "axis": "right", "color": "#123456"},
                                                              {"name": "gone", "at": 1}]},
        {"title": "p2", "signals": [], "made": [{"name": "diff"}]},
        {"title": "p3", "signals": [], "made": [{"name": "gone"}]}]}]}
    r = tplm.resolve(t, [t], {"main": "r1"}, runs, made={"diff": "derived/diff"})
    p1, p2 = r["tabs"][0]["plots"]
    assert [s["sig"] for s in p1["signals"]] == ["derived/diff", "r1/Temp"]
    assert p1["signals"][0]["axis"] == "right" and p1["signals"][0]["color"] == "#123456"
    assert [s["sig"] for s in p2["signals"]] == ["derived/diff"]                 # a plot of made lines only is kept
    assert r["dropped"] == ["A › p3"]
    # without the map (the command line's batch report, an older caller): as before - the file's own lines
    r0 = tplm.resolve(t, [t], {"main": "r1"}, runs)
    assert [[s["sig"] for s in p["signals"]] for p in r0["tabs"][0]["plots"]] == [["r1/Temp"]]
