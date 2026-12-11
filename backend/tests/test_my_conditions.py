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
