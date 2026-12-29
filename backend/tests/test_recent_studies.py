"""V9: the studies opened and saved are remembered beside the recordings and the sessions, for the first screen of Sweeps."""
import json

from fastapi.testclient import TestClient

from app import prefs
from app.main import app
from app.routes.fs import EXAMPLES

client = TestClient(app)


def _studies():
    return [x["name"] for x in client.get("/api/recent").json()["items"] if x["kind"] == "study"]


def test_a_study_saved_or_opened_is_recent_and_an_example_is_not(tmp_path):
    d = {"version": 1, "name": "wing", "tables": [{"id": "T1", "paths": ["a.csv"], "constraints": [], "objective": {"expr": "miss", "sense": "min"}}]}
    assert client.post("/api/sweeps/study/save", json={"path": str(tmp_path / "wing"), "study": d}).status_code == 200
    (tmp_path / "tail.svstudy.json").write_text(json.dumps(d))
    assert client.post("/api/sweeps/study/open", json={"study_path": str(tmp_path / "tail.svstudy.json")}).status_code == 200
    client.post("/api/sweep/save-text", json={"path": str(tmp_path / "t.svsweep"), "text": "{}"})
    client.post("/api/sweep/save-text", json={"path": str(tmp_path / "report.html"), "text": "x"})
    assert _studies()[:3] == ["t.svsweep", "tail.svstudy.json", "wing.svstudy.json"]
    assert client.post("/api/sweeps/study/open", json={"study_path": f"{EXAMPLES}/run_envelope/pid.svstudy.json"}).status_code == 200
    assert "pid.svstudy.json" not in _studies() and "report.html" not in _studies()


def test_fifty_studies_are_kept_whatever_else_was_opened(tmp_path):
    for k in range(55):
        prefs.add_recent(str(tmp_path / f"s{k}.svstudy.json"), "study")
    for k in range(40):
        prefs.add_recent(str(tmp_path / f"f{k}.csv"), "file")
    got = client.get("/api/recent").json()["items"]
    assert [x["name"] for x in got if x["kind"] == "study"][:2] == ["s54.svstudy.json", "s53.svstudy.json"]
    assert sum(x["kind"] == "study" for x in got) == 50 and sum(x["kind"] == "file" for x in got) == 12
