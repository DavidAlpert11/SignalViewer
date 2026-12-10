"""REV B1: the report library's own templates and parts to a file and back (Report ▸ Insert ▸ Export / Import)."""
import json

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_my_report_templates_go_to_a_file_and_back(tmp_path):
    p = str(tmp_path / "library")
    r = client.post("/api/report/library/export", json={"path": p, "reports": [{"name": "Flight review", "text": "# Review\n\n[[summary]]\n", "at": 5}],
                                                         "parts": [{"name": "Battery", "text": "[[plot BAT.Volt]]"}]})
    assert r.status_code == 200, r.text
    assert r.json() == {"path": p + ".json", "reports": 1, "parts": 1}
    d = json.loads((tmp_path / "library.json").read_text(encoding="utf-8"))
    assert d["kind"] == "signalviewer.reportLibrary" and d["reports"][0]["text"].startswith("# Review")
    back = client.post("/api/report/library/import", json={"path": p + ".json"}).json()
    assert back["reports"] == [{"name": "Flight review", "text": "# Review\n\n[[summary]]\n", "at": 5}]
    assert back["parts"][0]["name"] == "Battery"


def test_what_is_not_a_library_is_said(tmp_path):
    assert client.post("/api/report/library/export", json={"path": str(tmp_path / "x.json")}).status_code == 400
    (tmp_path / "t.json").write_text('{"version": 2, "id": "a", "name": "A layout", "slots": [], "tabs": []}')
    r = client.post("/api/report/library/import", json={"path": str(tmp_path / "t.json")})
    assert r.status_code == 400 and "not a report library file" in r.json()["detail"]
    (tmp_path / "b.json").write_text('{"kind": "signalviewer.reportLibrary", "reports": [{"text": "x"}]}')
    r = client.post("/api/report/library/import", json={"path": str(tmp_path / "b.json")})
    assert r.status_code == 400 and "without a name" in r.json()["detail"]
    assert client.post("/api/report/library/import", json={"path": str(tmp_path / "none.json")}).status_code == 404
