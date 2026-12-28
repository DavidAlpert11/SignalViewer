"""RB-1: files from a newer version and damaged files. A session / template with a higher version than the app knows
opens, and the answer says so (`newer`: the page shows one notice); damaged JSON gives "The file <name> is not a valid
session: <where>", a JSON list 400 (it answered 500 "'list' object has no attribute 'get'")."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

from app import prefs  # noqa: E402
from app.main import app  # noqa: E402
from study_clock import no_waiting  # noqa: F401

client = TestClient(app, raise_server_exceptions=False)
SESSION = {"format": "signalviewer-session", "version": 3, "ws": {"tabs": []}, "runs": []}


def _load(tmp_path, text, name="s.svsession"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return client.post("/api/session/load", json={"path": str(p)})


def test_a_session_of_a_newer_version_opens_and_says_so(tmp_path):
    r = _load(tmp_path, json.dumps({**SESSION, "version": 99, "hologram": {"x": 1}}))
    assert r.status_code == 200 and r.json()["newer"] == {"version": 99, "reads": 3}
    assert "newer" not in _load(tmp_path, json.dumps(SESSION)).json()


def test_a_damaged_session_says_the_file_and_where(tmp_path):
    r = _load(tmp_path, json.dumps(SESSION, indent=1)[:-25], "half.svsession")
    d = r.json()["detail"]
    assert r.status_code == 400 and d.startswith("The file half.svsession is not a valid session:") and "line " in d and "earlier copy" in d
    for text in ("[1, 2]", "null", "7"):
        r = _load(tmp_path, text, "list.svsession")
        assert r.status_code == 400 and "list.svsession is not a valid session" in r.json()["detail"]


def test_a_template_of_a_newer_version_is_read_as_far_as_known(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "TEMPLATE_DIR", str(tmp_path / "tpl"))
    os.makedirs(prefs.TEMPLATE_DIR)
    tpl = {"version": 99, "name": "Future", "slots": [{"id": "main", "name": "File"}], "future": True,
           "tabs": [{"name": "T", "rows": 1, "cols": 1, "plots": []}]}
    p = tmp_path / "future.json"
    p.write_text(json.dumps(tpl))
    r = client.post("/api/templates/import", json={"path": str(p)})
    assert r.status_code == 200, r.text
    assert r.json()["newer"] == {"version": 99, "reads": 2} and r.json()["templates"][0]["name"] == "Future"
    half = tmp_path / "half.json"
    half.write_text(json.dumps(tpl)[:40])
    d = client.post("/api/templates/import", json={"path": str(half)}).json()["detail"]
    assert "The file half.json is not a valid template" in d and "Unterminated" not in d.split(":")[1]


def test_the_ping_tells_the_server_s_start():
    a, b = client.post("/api/ping").json(), client.post("/api/ping").json()
    assert a["ok"] and a["start"] and a["start"] == b["start"]      # RB-1: a page that outlived a restart sees another


def test_a_damaged_study_file_says_the_file_and_where(tmp_path):
    import pytest
    from svcore import study as S
    p = tmp_path / "half.svstudy.json"
    p.write_text('{\n "version": 1,\n "name": "x",\n "tables": [')
    with pytest.raises(ValueError, match=r"half\.svstudy\.json is not a valid study: .* line 4"):
        S.load(str(p))
