"""1.40 (owner, 2026-11-29): a decoding template - a stream's whole set-up by signal names - saved to the library,
listed apart from the structures, and matched to the open files that have its signals."""
import json
import os
import shutil

import pytest
from fastapi.testclient import TestClient

from app import prefs
from app.main import app
from app.store import store

DEMO = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "serial_link")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path))
    for rid in list(store.order):
        store.remove(rid)
    return TestClient(app)


def _template():
    tx = json.load(open(os.path.join(DEMO, "link_tx.svmsg.json")))
    rx = json.load(open(os.path.join(DEMO, "link_rx.svmsg.json")))
    return {"sources": ["tx_byte", "rx_byte"], "carries": "pair", "structures": {"TX": tx, "RX": rx}}


def test_save_list_and_match(client, tmp_path):
    r = client.post("/api/messages/decodings/save", json={"template": _template(), "name": "Ground link"})
    assert r.status_code == 200 and r.json()["path"].endswith("Ground_link.svdecode.json")
    assert client.post("/api/messages/decodings/save", json={"template": _template(), "name": "Ground link"}).status_code == 409
    items = client.get("/api/messages/decodings").json()["items"]
    assert [x["name"] for x in items] == ["Ground link"] and items[0]["template"]["structures"]["TX"]["kind"] == "binary"
    # the structure library does not list it as a (broken) structure
    assert all(not x.get("file", "").endswith(".svdecode.json") for x in client.get("/api/messages/library").json()["items"])
    data = tmp_path / "data"                           # the example's folder has a template of its own
    data.mkdir()
    for f in ("link_tx_rx.csv", "sensor_uart.csv"):
        shutil.copy(os.path.join(DEMO, f), data / f)
    a = store.open_file(str(data / "link_tx_rx.csv")).id
    b = store.open_file(str(data / "sensor_uart.csv")).id
    m = client.post("/api/messages/decodings/match", json={}).json()["matches"]
    assert [(x["run"], x["sources"]) for x in m] == [(a, [f"{a}/tx_byte", f"{a}/rx_byte"])] and b != a


def test_a_template_beside_the_recording_is_met(client, tmp_path):
    """FI 15: a decoding template that came with the files (beside the recording) fits it without the library - and
    is offered before the library's."""
    client.post("/api/messages/decodings/save", json={"template": _template(), "name": "Ground link"})
    a = store.open_file(os.path.join(DEMO, "link_tx_rx_day2.csv")).id
    m = client.post("/api/messages/decodings/match", json={"runs": [a]}).json()["matches"]
    assert [os.path.basename(x["key"]) for x in m] == ["link.svdecode.json", "Ground_link.svdecode.json"]
    assert m[0]["sources"] == [f"{a}/tx_byte", f"{a}/rx_byte"]


def test_a_wrong_template_is_said(client):
    bad = {**_template(), "structures": {"TX": {"kind": "binary"}}}
    r = client.post("/api/messages/decodings/save", json={"template": bad, "name": "x"})
    assert r.status_code == 400 and "structure" in r.json()["detail"].lower()
    assert client.post("/api/messages/decodings/save", json={"template": {**_template(), "sources": []}}).status_code == 400
