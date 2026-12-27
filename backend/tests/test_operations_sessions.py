"""ARCH-3: a session with made signals and changes on signals saved by 1.62 and by 1.64 (the packages of those versions, run) opens the
same: every signal's name, operation and formula, and the numbers those versions drew when they opened it themselves."""
import json
import os
import shutil

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.store import store

HERE = os.path.join(os.path.dirname(__file__), "data", "made_sessions")
client = TestClient(app)


def _post(path, body):
    r = client.post(path, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _empty():
    for name in list(store.derived):
        store.remove_derived(name)
    for r in client.get("/api/runs").json():
        client.delete(f"/api/runs/{r['id']}")


@pytest.mark.parametrize("version", ["1_62", "1_64"])
def test_a_session_with_every_operation_opens_as_it_did(version, tmp_path):
    for f in ("sa.csv", "sb.csv"):
        shutil.copy(os.path.join(HERE, f), tmp_path / f)
    with open(os.path.join(HERE, f"made_{version}.json"), encoding="utf-8") as f:
        was = json.load(f)
    with open(os.path.join(HERE, f"made_{version}.svsession"), encoding="utf-8") as f:
        text = f.read()
    _empty()
    _post("/api/files/open", {"paths": [str(tmp_path / "sa.csv"), str(tmp_path / "sb.csv")]})
    runs = {r["name"]: r["id"] for r in client.get("/api/runs").json()}
    for r in json.loads(text)["runs"]:                    # (the page asks for the same ids again)
        text = text.replace(r["id"], runs[r["name"]])
    doc = json.loads(text)
    got = _post("/api/derived/restore", {"items": doc["derived"]})
    assert not got["failed"]
    _post("/api/transforms", {"specs": doc["transforms"]})
    made = next(r for r in client.get("/api/runs").json() if r["format"] == "derived")["signals"]
    assert [{k: s.get(k) for k in ("name", "op", "formula")} for s in made] == [{k: s[k] for k in ("name", "op", "formula")} for s in was["signals"]]
    assert len(was["values"]) == 86
    for key, w in was["values"].items():
        rid, _, name = key.partition("/")
        t, y = store.signal(f"{runs.get(rid, rid)}/{name}")
        at = np.searchsorted(t, np.array(w["t"]) - 1e-6)
        want = np.array([np.nan if v is None else v for v in w["y"]], float)
        assert np.asarray(y, float)[at] == pytest.approx(want, rel=2e-6, abs=1e-5, nan_ok=True), key
    _empty()
