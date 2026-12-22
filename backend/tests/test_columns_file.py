"""SM-E15 (owner, 2026-12-22): the Columns step's definition saved to a file, kept as a template, read back."""
import os

import pytest
from fastapi.testclient import TestClient

TEXT = "name,role,values,file,link\nמרחק,parameter,1:3,../model/config.xml,\n"


@pytest.fixture
def c(tmp_path, monkeypatch):
    from app import prefs
    from app.main import app
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path / "home"))
    return TestClient(app)


def _load(c, **req):
    return c.post("/api/sweeps/columns/load", json=req)


def test_a_file_and_a_template(c, tmp_path):
    assert c.get("/api/sweeps/columns/templates").json()["templates"] == []
    r = c.post("/api/sweeps/columns/save", json={"path": str(tmp_path / "my"), "text": TEXT}).json()
    assert r["path"] == str(tmp_path / "my.csv") and open(r["path"], "rb").read().startswith(b"\xef\xbb\xbf")
    assert _load(c, path=r["path"]).json()["text"].replace("\r\n", "\n") == TEXT
    r = c.post("/api/sweeps/columns/save", json={"name": "Drone", "text": TEXT}).json()
    assert [x["name"] for x in r["templates"]] == ["Drone"] and os.path.dirname(r["path"]) == r["folder"]
    assert "parameter" in _load(c, name="Drone").json()["text"]
    assert c.post("/api/sweeps/columns/delete", json={"name": "Drone"}).json()["templates"] == []


def test_excel_in_hebrew_and_a_study(c, tmp_path):
    (tmp_path / "x.csv").write_bytes(TEXT.encode("cp1255"))
    assert "מרחק" in _load(c, path=str(tmp_path / "x.csv")).json()["text"]
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    r = _load(c, path=os.path.join(root, "examples", "run_envelope", "bin_xml.svstudy.json")).json()
    assert r["text"] is None and r["study"]["launcher"]["sources"] == {"distance": "../model/config.xml"}


@pytest.mark.parametrize("name", ["", "..", "../x", "a/b", "a:b", "x" * 101])
def test_a_template_stays_in_its_folder(c, name):
    for what in ("save", "load", "delete"):
        assert c.post(f"/api/sweeps/columns/{what}", json={"name": name, "text": ""}).status_code == 400


def test_what_cannot_be_read_is_said(c, tmp_path):
    r = _load(c, path=str(tmp_path / "none.csv"))
    assert r.status_code == 400 and "none.csv" in r.text
