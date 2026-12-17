"""REV-S2: My conditions - a library of conditions in the app's folder, by signal name, and a file to give a colleague."""
import json

from fastapi.testclient import TestClient

from app.main import app


def test_my_conditions_are_kept_exported_and_imported(tmp_path, monkeypatch):
    import app.prefs as prefs
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "app"))
    c = TestClient(app)
    assert c.get("/api/conditions/mine").json()["conditions"] == []
    mine = [{"name": "Cruise", "text": '{Mode} == "CRUISE"', "minDur": 2},
            {"name": "Hot", "text": "{MotorTemp} > 80", "exit": "{MotorTemp} < 75", "mergeGap": 0},
            {"name": "Both", "text": "", "combine": {"op": "and", "ids": ["c1", "c2"]}},      # made of others: not kept
            {"name": "Cruise", "text": '{Mode} == "CRUISE"', "minDur": 5}]                     # one per name: the later
    kept = c.put("/api/conditions/mine", json={"conditions": mine}).json()["conditions"]
    assert kept == [{"name": "Hot", "text": "{MotorTemp} > 80", "exit": "{MotorTemp} < 75"},
                    {"name": "Cruise", "text": '{Mode} == "CRUISE"', "minDur": 5.0}]
    assert c.get("/api/conditions/mine").json()["conditions"] == kept
    out = tmp_path / "team"
    r = c.post("/api/conditions/export", json={"path": str(out), "conditions": kept}).json()
    assert r["path"].endswith("team.json") and r["conditions"] == 2
    assert json.loads((tmp_path / "team.json").read_text(encoding="utf-8"))["kind"] == "signalviewer.conditions"
    assert c.post("/api/conditions/import", json={"path": str(tmp_path / "team.json")}).json()["conditions"] == kept
    (tmp_path / "other.json").write_text('{"kind": "something"}', encoding="utf-8")
    r = c.post("/api/conditions/import", json={"path": str(tmp_path / "other.json")})
    assert r.status_code == 400 and "not a conditions file" in r.json()["detail"]


def test_my_investigations_keep_one_per_name_and_kind_with_settings_as_they_are(tmp_path, monkeypatch):
    """IV6: cases saved as templates (their settings without the data) - kept in the app's folder as My conditions."""
    import app.prefs as prefs
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "app"))
    c = TestClient(app)
    assert c.get("/api/investigations/mine").json()["templates"] == []
    mine = [{"name": "Kt change", "kind": "divergence", "settings": {"align": "start", "range": "whole", "future": [1, 2]}},
            {"name": "Kt change", "kind": "whatChanged", "settings": {"a": 2, "b": 8, "scope": "file"}},
            {"name": "", "kind": "divergence", "settings": {}},                     # no name: not kept
            {"name": "No settings", "kind": "divergence"},                           # no settings: not kept
            {"name": "Kt change", "kind": "divergence", "settings": {"align": "auto", "range": "whole"}}]   # the later wins
    kept = c.put("/api/investigations/mine", json={"templates": mine}).json()["templates"]
    assert kept == [{"name": "Kt change", "kind": "whatChanged", "settings": {"a": 2, "b": 8, "scope": "file"}},
                    {"name": "Kt change", "kind": "divergence", "settings": {"align": "auto", "range": "whole"}}]
    assert c.get("/api/investigations/mine").json()["templates"] == kept


def test_my_investigations_go_to_a_file_and_come_back(tmp_path):
    """IV7b: exported and imported as My conditions are (one mechanism: the same two helpers)."""
    c = TestClient(app)
    mine = [{"name": "Kt change", "kind": "divergence", "settings": {"align": "start"}}]
    r = c.post("/api/investigations/export", json={"path": str(tmp_path / "team"), "templates": mine}).json()
    assert r["path"].endswith("team.json") and r["templates"] == 1
    assert c.post("/api/investigations/import", json={"path": r["path"]}).json()["templates"] == mine
    assert c.post("/api/investigations/export", json={"path": str(tmp_path / "x"), "templates": []}).status_code == 400
    (tmp_path / "cond.json").write_text('{"kind": "signalviewer.conditions", "conditions": []}', encoding="utf-8")
    bad = c.post("/api/investigations/import", json={"path": str(tmp_path / "cond.json")})
    assert bad.status_code == 400 and "not an investigations file" in bad.json()["detail"]
