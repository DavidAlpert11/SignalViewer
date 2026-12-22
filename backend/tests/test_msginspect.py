"""MSG4: the guided view of a byte stream - the patterns that recur (header / footer candidates), the first messages
byte by byte with each byte's role and each field's value, the whole stream counted by the structure."""
import json
import os

import numpy as np

from svcore import msginspect as M
from svcore import protocol as P

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")


def _csv(folder, name):
    return np.genfromtxt(os.path.join(EX, folder, name), delimiter=",", names=True)


def _struct(name):
    return json.load(open(os.path.join(EX, "serial_link", name), encoding="utf-8"))


def test_patterns_find_the_header_first():
    d = _csv("serial_link", "link_tx_rx.csv")
    r = M.inspect([(d["time"], d["rx_byte"])])
    assert r["suggested"] and r["structure"]["header"] == "EB90"
    top = r["patterns"][0]
    assert top["hex"] == "EB 90" and top["role"] == "header" and top["count"] >= 1990
    assert any(p["role"] == "start" for p in r["patterns"])           # header + type + length of the common message


def test_frames_roles_and_values_by_the_users_structure():
    d = _csv("serial_link", "link_tx_rx.csv")
    st = _struct("link_rx.svmsg.json")
    r = M.inspect([(d["time"], d["rx_byte"])], None, st, n=40)
    assert not r["suggested"]
    full = P.parse([(d["time"], d["rx_byte"])], st)["report"]
    assert r["summary"]["messages"] == full["frames"] and r["summary"]["bad"] == full["bad"] == 2
    assert r["summary"]["byMessage"]["ATTITUDE"] == full["messages"]["ATTITUDE"]
    att = next(f for f in r["frames"] if f["message"] == "ATTITUDE")
    assert att["roles"][:4] == ["header", "header", "type", "length"] and att["roles"][-2:] == ["checksum", "checksum"]
    assert len(att["bytes"]) == att["len"] == len(att["roles"]) == len(att["fields"])
    names = [f["name"] for f in next(m for m in st["messages"] if m["name"] == "ATTITUDE")["fields"]]
    alt = att["values"][names.index("alt")]
    assert 49 < alt < 81                                               # i32 LSB first, cm -> m: the real value
    j = names.index("alt")
    assert [x for x, f in zip(att["roles"], att["fields"]) if f == j] == ["field"] * 4


def test_footer_and_text_streams():
    d = _csv("serial_link", "sensor_uart.csv")
    r = M.inspect([(d["time"], d["sensor_byte"])], None, _struct("sensor.svmsg.json"))
    f = r["frames"][0]
    assert f["roles"][-2:] == ["footer", "footer"] and f["roles"][-3] == "checksum"
    assert any(p["role"] == "footer" for p in r["patterns"])
    text = "".join("$GPGGA,12000%d.00,3200.0000,N,03448.0000,E,1,08,0.9,10.0,M,0.0,M,,*00\r\n" % i for i in range(8))
    b = np.frombuffer(text.encode(), dtype=np.uint8).astype(float)
    r = M.inspect([(np.arange(len(b)) * 1e-3, b)], None, dict(P.NMEA, checksum=None), n=3)
    assert r["text"] and len(r["frames"]) == 3 and r["frames"][0]["message"] == "GGA"
    assert abs(r["frames"][0]["values"][1] - 32.0) < 1e-9 and r["summary"]["messages"] == 8


def test_a_stream_it_cannot_frame_says_why():
    rng = np.random.default_rng(1)
    b = rng.integers(0, 256, 3000).astype(float)
    r = M.inspect([(np.arange(len(b)) * 1e-3, b)])
    assert r["error"] and r["frames"] == [] and len(r["head"]) == 64
    bad = M.inspect([(np.arange(len(b)) * 1e-3, b)], None, {"kind": "binary", "header": "AA55", "size": 8,
                                                         "messages": [{"id": 0, "name": "M", "fields": []}]})
    assert bad["frames"] == [] and "header" in bad["error"]


def _burst_stream(pause, cut, hdr=(0xA5, 0x5A), ftr=(0x0D, 0x0A), n=300, seed=3):
    """Messages header + 8 bytes + footer, 0.1 ms per byte and `pause` s between messages; the recording starts
    `cut` bytes into the first message (as one that was already running)."""
    rng = np.random.default_rng(seed)
    t, b, now = [], [], 0.0
    for _ in range(n):
        for x in list(hdr) + list(rng.integers(0, 256, 8)) + list(ftr):
            b.append(float(x))
            t.append(now)
            now += 0.0001
        now += pause
    return np.array(t)[cut:], np.array(b)[cut:]


def test_the_time_tells_the_header_from_the_footer():
    """MSG6 (owner, 2026-11-22: "the automatic detection took the footer for the header too - maybe by time: the
    footer ends a message"). Started inside a message, the bytes alone frame from the footer as well as from the
    header; the pauses between messages say which opens one: the header comes right after a pause."""
    from svcore import bytestream as bs
    for cut in range(1, 11):
        for hdr, ftr in (((0xA5, 0x5A), (0x0D, 0x0A)), ((0x0D, 0x0A), (0xA5, 0x5A))):
            bs._CACHE.clear()
            r = bs.decode([_burst_stream(0.01, cut, hdr, ftr)])
            assert r["header"] == "%02X %02X" % hdr, (cut, hdr, r["header"])
            assert r["byTime"] == {"after": 1.0, "before": 0.0}
    # steps 2 and 3: the footer is a pattern of its own that ends a message, the header one that starts it
    out = M.inspect([_burst_stream(0.01, 5)])
    assert out["pauses"] and out["structure"]["header"] == "A55A" and out["structure"]["footer"] == "0D0A"
    pats = {p["hex"]: p for p in out["patterns"]}
    assert pats["A5 5A"]["time"] == "start" and pats["0D 0A"]["time"] == "end"
    assert "0D 0A A5 5A" not in pats                       # across a pause: two messages' bytes, not one pattern


def test_no_pauses_no_time():
    """Sent back to back at a steady rate: the time says nothing, nothing is read from it."""
    from svcore import bytestream as bs
    t, b = _burst_stream(0.0, 0)
    assert bs.pauses(t) is None
    out = M.inspect([(t, b)])
    assert not out["pauses"] and all("time" not in p for p in out["patterns"])
    # bytes stamped in packets (one time per message): the packets are the bursts
    tp = np.repeat(np.arange(300) * 0.01, 12)
    assert bs.pauses(tp) is not None and bs.pauses(tp).sum() == 300


# MS4 - a byte pattern searched in the whole stream; every message as a row of a table

def test_a_byte_pattern_in_the_whole_stream_with_the_message_it_is_in():
    import pytest
    d = _csv("serial_link", "link_tx_rx.csv")
    st = _struct("link_rx.svmsg.json")
    sig = [(d["time"], d["rx_byte"])]
    full = P.parse(sig, st)["report"]
    r = M.search(sig, None, "EB 90", st, n=5)
    # every header counted - the frames, the broken ones and the bytes outside any (nothing sampled)
    assert r["count"] >= full["frames"] + full["bad"] and len(r["hits"]) == 5
    assert r["hits"][0]["match"] == [0xEB, 0x90] and r["hits"][0]["message"] in r["byMessage"]
    assert sum(v for k, v in r["byMessage"].items() if k not in ("bad", "outside")) == full["frames"]
    att = next(m for m in st["messages"] if m["name"] == "ATTITUDE")
    w = M.search(sig, None, "EB90 %02X ??" % int(att["id"]), st)          # a wildcard: the ATTITUDE messages
    assert w["count"] >= full["messages"]["ATTITUDE"] and set(w["byMessage"]) <= {"ATTITUDE", "bad"}
    assert w["every"] and w["every"] > 0
    with pytest.raises(ValueError, match="hex"):
        M.search(sig, None, "EB 9", st)
    with pytest.raises(ValueError, match="hex"):
        M.search(sig, None, "?? ??", st)


def test_every_message_as_a_row_and_the_route_writes_the_table(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    d = _csv("serial_link", "link_tx_rx.csv")
    st = _struct("link_rx.svmsg.json")
    rows = M.frames_table([(d["time"], d["rx_byte"])], None, st)
    full = P.parse([(d["time"], d["rx_byte"])], st)["report"]
    assert rows[0] == ["time", "message", "id", "length", "status", "bytes"]
    assert sum(1 for r in rows[1:] if r[4] == "ok") + sum(1 for r in rows[1:] if r[4] == "unknown") == full["frames"]
    assert sum(1 for r in rows[1:] if r[4] == "bad") == full["bad"]
    first = rows[1]
    assert first[5].startswith("EB 90") and len(first[5].split()) == first[3]
    c = TestClient(app)
    run = store.open_file(os.path.join(EX, "serial_link", "link_tx_rx.csv"))
    out = c.post("/api/messages/export-frames", json={"sources": [f"{run.id}/rx_byte"], "structure": st,
                                                      "path": str(tmp_path / "frames")}).json()
    assert out["rows"] == len(rows) - 1 and out["path"].endswith("frames.csv")
    assert (tmp_path / "frames.csv").read_text().splitlines()[0] == "time,message,id,length,status,bytes"
    hit = c.post("/api/messages/search", json={"sources": [f"{run.id}/rx_byte"], "structure": st, "pattern": "EB 90"}).json()
    assert hit["count"] >= full["frames"]
    assert c.post("/api/messages/search", json={"sources": [f"{run.id}/rx_byte"], "pattern": "zz"}).status_code == 400


def test_the_time_between_messages_in_words():
    """MS-T: per message, what its intervals show - one rate with its jitter, two rates, bursts - and the gaps at whole
    multiples of the period counted as lost messages; the serial link's ATTITUDE every 20 ms, its silence counted."""
    from svcore.bytestream import timing_shape
    rng = np.random.default_rng(1)
    one = 0.02 + rng.normal(0, 3e-4, 1000)
    one[[100, 500]] = 0.04
    one[700] = 0.06
    sh = timing_shape(one)
    assert sh["kind"] == "one" and abs(sh["period"] - 0.02) < 1e-3 and 1e-4 < sh["jitter"] < 6e-4
    assert sh["lost"] == {"gaps": 3, "messages": 4}
    two = np.r_[np.full(500, 0.02), np.full(500, 0.1)] + rng.normal(0, 1e-4, 1000)
    assert timing_shape(two)["kind"] == "two"                                  # 50 Hz a while, then 10 Hz
    burst = timing_shape(np.tile(np.r_[np.full(4, 0.002), 0.1], 200))
    assert burst["kind"] == "bursts" and burst["burst"]["size"] == 5
    assert timing_shape(rng.exponential(0.05, 1000))["kind"] == "irregular"   # sent when something happens
    assert timing_shape(np.full(5, 0.1))["kind"] == "few"
    d = _csv("serial_link", "link_tx_rx.csv")
    r = M.inspect([(d["time"], d["rx_byte"])], None, _struct("link_rx.svmsg.json"))
    att = r["summary"]["timing"]["ATTITUDE"]
    assert att["kind"] == "one" and abs(att["period"] - 0.02) < 1e-6 and att["lost"]["messages"] > 0
    assert 0 < att["duration"] < 0.01


def test_one_count_in_the_summary_and_an_error_that_says_what_to_do():
    """MSG-1 (the review's items 3, 9): the summary's count is the one the list and the report give - found = good +
    bad checksum + broken; a structure that finds nothing says what happened and the step that fixes it."""
    d = _csv("serial_link", "link_tx_rx.csv")
    tx = [(d["time"], d["tx_byte"])]
    st = _struct("link_tx.svmsg.json")
    s = M.inspect(tx, None, st)["summary"]
    assert (s["found"], s["good"], s["bad"], s["broken"]) == (s["good"] + 3, s["good"], 2, 1)
    assert M.count(tx, None, st) == {k: s[k] for k in ("found", "good", "bad", "broken")}
    from svcore import bytestream as bs
    assert P.counts(bs.decode(tx)) == M.count(tx, None, st)             # the framing found by itself agrees
    assert M.count(tx, None, {"kind": "binary"}) is None                # not a valid structure: the caller keeps its own
    r = M.inspect(tx, None, {**st, "header": "1234"})
    assert r["error"].startswith("No message starts with 12 34: set the header in step 2")
    r = M.inspect(tx, None, {**st, "checksum": {"scheme": "crc16ccitt", "from": 2}})
    assert "every one has a bad checksum (crc16ccitt)" in r["error"] and r["summary"]["good"] == 0
