"""EX: the serial-link example (Help > Examples): a link from bytes to signals - its files, its layout and written
report, the faults the story is built around (the battery controller's fields the proposal reads wrong, the next
day's late replies), the bit fields and states the structures give, and the decoding template meeting the second day."""
import json
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from svcore.example_data import make_serial_link_example as mx  # noqa: E402

EX = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "serial_link"))


def _bytes(path: str, col: str):
    import csv
    with open(path, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r[col] != ""]
    return np.array([float(r["time"]) for r in rows]), np.array([float(r[col]) for r in rows])


def _json(name: str):
    with open(os.path.join(EX, name), encoding="utf-8") as f:
        return json.load(f)


def test_the_menu_entry_opens_the_layout_on_the_five_recordings():
    from app.routes.fs import EXAMPLE_SETS
    ex = next(e for e in EXAMPLE_SETS if e["id"] == "serialLink")
    assert ex["open"] == "layout"
    assert ex["files"][:5] == [f"serial_link/{f}" for _s, f in mx.FILES]
    assert ex["files"][5:] == ["serial_link/link.template.json", "serial_link/link.template.he.json"]
    assert not [e for e in EXAMPLE_SETS if e["id"] in ("linkStructure", "channel")]         # taken in


def test_the_battery_controller_is_framed_by_itself_but_its_fields_need_the_repair():
    """CRC-16 Modbus is found; the proposal reads the 24-bit voltage as 16 bits and the two texts as one - the structure
    file (the answer) reads the pack at 67 V resting and sagging below 65.536 V under load; two CRC errors counted."""
    from svcore import bytestream as bs
    from svcore.protocol import parse, suggest
    sig = _bytes(os.path.join(EX, "power_uart.csv"), "power_byte")
    r = bs.decode([sig])
    assert r["header"] == "C3 3C" and r["checksum"]["scheme"] == "crc16modbus" and r["errors"] == 2 and r["count"] == 345
    s = suggest([sig])
    pack, _energy, ident = (m["fields"] for m in s["messages"])
    assert pack[0]["offset"] == 4 and pack[0]["type"] in ("u16", "i16")          # not u24: the repair
    assert ident == [{"name": "text_4", "type": "ascii", "offset": 4, "size": 14}]  # serial + firmware as one
    assert _energy[0]["type"] == "f64"
    out = parse([sig], _json("power.svmsg.json"))
    v = out["signals"]["PACK.voltage"][1]
    assert v.max() > 66.5 and v.min() < 65.0 and v.max() - v.min() < 4         # one smooth sag, no 65.5 V jump
    assert list(out["labels"]["IDENT.serial"].values()) == ["BP16-073"] and list(out["labels"]["IDENT.firmware"].values()) == ["FW2.41"]
    assert out["report"]["messages"] == {"PACK": 298, "ENERGY": 30, "IDENT": 15}


def _day(name: str):
    from svcore.bytestream import decode
    from svcore.channel import anomalies
    t, a = _bytes(os.path.join(EX, name), "tx_byte")
    t2, b = _bytes(os.path.join(EX, name), "rx_byte")
    return anomalies([("TX", decode([(t, a)])), ("RX", decode([(t2, b)]))])


def test_the_two_days_differ_and_the_comparison_says_by_what():
    from svcore.channel import compare_files
    one, two = _day("link_tx_rx.csv"), _day("link_tx_rx_day2.csv")
    assert (one["counts"]["unanswered"], one["counts"]["gap"], one["counts"]["reconnect"], one["counts"]["late"]) == (18, 3, 1, 0)
    assert (two["counts"]["unanswered"], two["counts"]["gap"], two["counts"]["reconnect"], two["counts"]["late"]) == (7, 0, 0, 5)
    assert two["counts"]["retry"] == 2 and two["counts"]["checksum"] == 5
    out = {(x["file"], x["kind"]) for x in compare_files([("day1", one), ("day2", two)])["standsOut"]}
    assert out == {("day1", "gap"), ("day1", "unanswered"), ("day2", "late")}


def test_the_decoding_template_meets_the_next_day(tmp_path, monkeypatch):
    """The shipped link.svdecode.json, put in the structure library, is offered for both days' files (same signal names)."""
    from fastapi.testclient import TestClient
    from app import prefs
    from app.main import app
    from app.store import store
    monkeypatch.setattr(prefs, "APP_DIR", str(tmp_path))
    for rid in list(store.order):
        store.remove(rid)
    client = TestClient(app)
    r = client.post("/api/messages/decodings/save", json={"template": _json("link.svdecode.json")})
    assert r.status_code == 200, r.text
    a = store.open_file(os.path.join(EX, "link_tx_rx.csv")).id
    b = store.open_file(os.path.join(EX, "link_tx_rx_day2.csv")).id
    store.open_file(os.path.join(EX, "power_uart.csv"))
    m = client.post("/api/messages/decodings/match", json={}).json()["matches"]
    assert sorted(x["run"] for x in m) == sorted([a, b])
    for rid in list(store.order):
        store.remove(rid)


@pytest.mark.parametrize("lang,suffix", [("en", ""), ("he", ".he")])
def test_the_layout_and_report_fit_the_recordings(lang, suffix):
    """Every plot of the layout binds to the example's files; the written report (the same text as the .md) fills every
    part once the guide has made the recordings - the link and the two devices' messages, the decoded MANUAL -> AUTO."""
    from app.autoreport import prepare
    from app.reportparts import expand_all
    from app.store import Store
    from svcore import templates as tplm
    from svcore.protocol import parse, to_run
    tpl = _json(f"link.template{suffix}.json")
    with open(os.path.join(EX, f"link_report{suffix}.md"), encoding="utf-8") as f:
        assert tpl["report"]["text"] == f.read()
    st = Store()
    rids = [st.open_file(os.path.join(EX, f)).id for _s, f in mx.FILES]
    runs = st.list()
    bind = tplm.auto_bind(tplm.expand(tpl, [tpl]), runs)
    assert [bind[s["id"]] for s in tpl["slots"]] == rids
    res = tplm.resolve(tpl, [tpl], bind, runs)
    assert res["missing"] == [] and res["dropped"] == [] and len(res["tabs"]) == 4
    assert sum(len(t["plots"]) for t in res["tabs"]) == 13
    # what the guide does: the link's two directions by its structure files -> two recordings
    link = os.path.join(EX, "link_tx_rx.csv")
    for col, fn, name in (("tx_byte", "link_tx.svmsg.json", "link TX"), ("rx_byte", "link_rx.svmsg.json", "link RX")):
        out = parse([_bytes(link, col)], _json(fn))
        lr, _new = st.add_pushed(name, to_run(name, "python:messages/" + name, out), True)
        rids.append(lr.id)
    for c in tpl["conditions"]:                          # the layout's conditions hold in the decoded recordings
        got = st.evaluate_condition(c["text"])
        on = [r for r in got.values() if r.get("intervals")]
        assert len(on) == 1 and 10.0 < on[0]["intervals"][0][0] < 10.2, (c, got)
        assert all("error" not in r for r in got.values())
    marked, items, problems = prepare(st, tpl["report"]["text"], rids, lang)
    assert problems == [] and not [it for it in items if it.get("error")]
    assert [it["part"] for it in items if it["kind"] == "part"] == ["toc", "messages", "states", "messages", "messages"]
    text, _series = expand_all(st, marked, items, lang)
    assert "⚠" not in text and "AUTO" in text and "MANUAL" in text
    for found in ("AA 55", "EB 90", "C3 3C", "A5 5A", "crc16modbus", "xor8", "sum8", "crc16ccitt"):
        assert found in text, found


def test_the_structures_give_bits_and_states():
    """SETPOINT's armed / auto bits and STATUS.mode's labels: armed from 1 s, auto and AUTO from 10 s (the first day)."""
    from svcore.protocol import parse
    link = os.path.join(EX, "link_tx_rx.csv")
    tx = parse([_bytes(link, "tx_byte")], _json("link_tx.svmsg.json"))
    rx = parse([_bytes(link, "rx_byte")], _json("link_rx.svmsg.json"))
    (ta, armed), (tu, auto) = tx["signals"]["SETPOINT.armed"], tx["signals"]["SETPOINT.auto"]
    assert set(np.unique(armed)) == {0, 1} and 0.9 < ta[np.argmax(armed > 0)] < 1.1
    assert 9.9 < tu[np.argmax(auto > 0)] < 10.1
    tm, mode = rx["signals"]["STATUS.mode"]
    assert rx["labels"]["STATUS.mode"] in ({1: "MANUAL", 2: "AUTO"}, {"1": "MANUAL", "2": "AUTO"})
    assert 9.9 < tm[np.argmax(mode == 2)] < 10.3


def test_the_generator_writes_what_git_has(tmp_path):
    mx.main(str(tmp_path))
    for f in os.listdir(tmp_path):
        assert (tmp_path / f).read_bytes() == open(os.path.join(EX, f), "rb").read(), f
