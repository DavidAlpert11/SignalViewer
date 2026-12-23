"""MSG1: messages in a byte stream - framing found by itself, known answers (counts, order, period, checksum errors, a
corrupted byte resynced), columns, a direction column, the derived op and the report part on the demo."""
import os

import numpy as np
import pytest

from svcore import bytestream as bs
from svcore.analysis import OpError, compute
from svcore.example_data import make_serial_link as sl

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "serial_link")


def stream(frames, dt=0.001, gap_at=None):
    t, y, at = [], [], 0.0
    for k, f in enumerate(frames):
        if gap_at is not None and k == gap_at:
            at += 2.0
        for x in f:
            t.append(at)
            y.append(float(x))
            at += dt / 20
        at += dt
    return np.array(t), np.array(y)


def ab(typ, payload):
    return sl.tx_frame(typ, bytes(payload))


def test_crc_and_fletcher_known_values():
    assert bs.crc16_ccitt(b"123456789") == 0x29B1          # CRC-16/CCITT-FALSE check value
    assert bs.crc16_modbus(b"123456789") == 0x4B37         # CRC-16/MODBUS check value
    # Fletcher-16 as UBX: both sums wrap at 256 (not the textbook mod 255): a = 495 % 256, b = sum of the running a
    assert bs.fletcher16(b"abcde") == (495 % 256, (97 + 195 + 294 + 394 + 495) % 256)


def test_length_type_checksum_order_found():
    frames = []
    for k in range(300):
        frames.append(ab(0x20, [k % 256] * 8))
        if k % 3 == 0:
            frames.append(ab(0x10, [1, 2, 3, 4]))
    t, y = stream(frames)
    r = bs.decode([(t, y)])
    assert r["header"] == "AA 55"
    assert r["rule"]["how"] == "length" and r["rule"]["off"] == 2 and r["rule"]["add"] == 5
    assert r["typeOffset"] == 3
    assert r["checksum"]["scheme"] == "sum8" and r["errors"] == 0 and r["resyncs"] == 0 and r["outside"] == 0
    assert r["count"] == 400
    by = {x["type"]: x for x in r["types"]}
    assert by[0x20]["count"] == 300 and by[0x10]["count"] == 100 and by[0x20]["lengths"] == [13] and by[0x10]["lengths"] == [9]
    assert r["order"]["period"] == 4 and r["order"]["sequence"] == [0x20, 0x10, 0x20, 0x20]


def test_checksum_error_and_corrupted_length_resynced():
    frames = [bytearray(ab(0x20, [7] * 8)) for _ in range(200)]
    frames[50][6] ^= 0xFF                                  # a payload byte: a checksum error, the frame still framed
    frames[120][2] = 0x40                                  # the length byte: the walk resyncs, that message is lost
    t, y = stream([bytes(f) for f in frames])
    r = bs.decode([(t, y)])
    assert r["errors"] == 1 and r["resyncs"] == 1
    assert r["count"] == 199
    assert not r["messages"]["ok"][50]


def test_gap_found_and_needle_bytes_all_counted():
    frames = [ab(0x20, [1] * 8) for _ in range(100)]
    t, y = stream(frames, gap_at=60)
    r = bs.decode([(t, y)])
    assert r["count"] == 100 and r["inFrames"] == len(y)    # every byte in a message
    assert len(r["gaps"]) == 1 and r["gaps"][0]["dt"] == pytest.approx(2.0 + 0.001, abs=0.01)


def test_crc16_and_header_after_type():
    frames = [sl.rx_frame(0x82 if k % 2 else 0x81, bytes([k % 256] * (12 if k % 2 else 10))) for k in range(200)]
    t, y = stream(frames)
    r = bs.decode([(t, y)])
    assert r["header"] == "EB 90" and r["checksum"]["scheme"] == "crc16ccitt" and r["errors"] == 0
    assert r["rule"]["how"] == "length" and r["rule"]["off"] == 3 and r["typeOffset"] == 2
    assert r["order"]["period"] == 2


def test_not_a_byte_stream_says_why():
    t = np.arange(100) * 0.1
    with pytest.raises(bs.StreamError, match="0..255"):
        bs.decode([(t, np.sin(t) * 1000)])
    with pytest.raises(bs.StreamError, match="No repeating messages"):
        bs.decode([(t, (np.arange(100) * 37 % 256).astype(float))])
    with pytest.raises(OpError):
        compute("messages", [(t, np.sin(t))], {"what": "type"})


def test_forced_options():
    frames = [ab(0x20, [1] * 8) for _ in range(50)]
    t, y = stream(frames)
    r = bs.decode([(t, y)], {"header": "AA55", "checksum": "none"})
    assert r["checksum"] is None and r["count"] == 50
    with pytest.raises(bs.StreamError, match="hex"):
        bs.decode([(t, y)], {"header": "AA5"})


def _csv(name, text=False):
    # an empty cell is NaN only when read as floats (dtype=None would make it -1)
    return np.genfromtxt(os.path.join(EX, name), delimiter=",", names=True, dtype=None if text else float, encoding="utf-8")


def test_demo_two_signals_columns_and_mixed():
    d = _csv("link_tx_rx.csv")
    tx = bs.decode([(d["time"], d["tx_byte"].astype(float))])
    rx = bs.decode([(d["time"], d["rx_byte"].astype(float))])
    assert (tx["header"], tx["checksum"]["scheme"], tx["count"], tx["errors"], tx["resyncs"]) == ("AA 55", "sum8", 1829, 2, 1)
    assert (rx["header"], rx["checksum"]["scheme"], rx["count"], rx["errors"]) == ("EB 90", "crc16ccitt", 1992, 2)
    # 1497 setpoints (one resynced), 298 commands + 1 sent again, 29 heartbeats, the handshake twice
    assert {x["type"]: x["count"] for x in tx["types"]} == {0x20: 1497, 0x10: 299, 0x05: 29, 0x01: 2, 0x02: 2}
    assert {x["type"]: x["count"] for x in rx["types"]} == {0xA0: 1423, 0xA1: 285, 0x90: 280, 0x81: 2, 0x82: 2}
    assert {x["type"]: round(x["period"], 3) for x in tx["types"] if x["count"] > 10} == {0x20: 0.02, 0x10: 0.1, 0x05: 1.0}
    assert len(rx["gaps"]) == 1 and rx["gaps"][0]["from"] == pytest.approx(17.99, abs=0.01)
    c = _csv("link_columns.csv")
    cols = bs.decode([(c["time"], c["byte_%d" % i].astype(float)) for i in range(16)])
    assert (cols["count"], cols["errors"], cols["resyncs"]) == (1829, 2, 1)
    m = _csv("link_mixed.csv", text=True)
    d_rx = (m["dir"] == "RX").astype(float)
    both = [(m["time"], m["byte"].astype(float)), (m["time"], d_rx)]
    assert bs.decode(both, {"dir": 1})["count"] == 1992
    assert bs.decode(both, {"dir": 0})["count"] == 1829
    t, y = compute("messages", both, {"what": "interval", "dir": 0})
    assert len(t) == 1829 and np.nanmax(y) == pytest.approx(19.5, abs=0.01)  # the handshake's two HELLOs apart
    t, y = compute("messages", [(d["time"], d["rx_byte"].astype(float))], {"what": "ok"})
    assert int((y == 0).sum()) == 2


def test_demo_writes_what_git_has(tmp_path):
    sl.main(str(tmp_path))
    for f in ("link_tx_rx.csv", "link_mixed.csv", "link_columns.csv"):
        assert (tmp_path / f).read_bytes() == open(os.path.join(EX, f), "rb").read()


def test_report_part_on_the_demo():
    from app.store import Store
    from app.reportparts import Part, find_streams, messages, scan
    st = Store()
    for f in ("link_tx_rx.csv", "link_mixed.csv"):
        st.open_file(os.path.join(EX, f))
    rids = [r for r in st.runs if r != "derived"]
    found = find_streams(st, rids)
    names = sorted(s_["name"] for s_ in found)
    assert names == ["byte RX", "byte TX", "rx_byte", "tx_byte"]
    items, extra = [], {}
    p = Part(st, items, extra, "en")
    messages(p, rids, "", {})
    md = "\n".join(p.md)
    assert "1,830 messages found: 1,827 good, 2 bad checksum, 1 broken" in md and "1,992 messages found: 1,990 good, 2 bad checksum" in md and "AA 55" in md and "EB 90" in md and "crc16ccitt" in md
    assert "0x20" in md and "No messages for" in md
    assert len(items) == 8          # latency, order, rate, interval, checksum errors - one plot each; RG9: 3 histograms
    # the packet's structure (owner, 2026-11-19): the fixed header, the length / type byte, the payload, the checksum
    assert "| Header | 0–1 | fixed AA 55 |" in md and "| Length | 2 |" in md and "| Message type | 3 | 5 kinds: 0x01, 0x02, 0x05, 0x10, 0x20 |" in md
    assert "| Message type | 2 | 5 kinds: 0x81, 0x82, 0x90, 0xA0, 0xA1 |" in md and "crc16ccitt over the bytes from 2" in md
    assert "The messages in order" not in md and "0x01 0x02 0x20 0x20" in md     # MSG-1: the order that repeats and the plot say it
    assert md.count("**The packet** - what every message") == 2 and md.count("**The packet** - the same as in") == 2
    assert any(h["level"] == "warn" for h in p.highlights)
    assert {s_["name"] for s_ in scan(st)["streams"]} == set(names)
    # CH4: the anomalies of the same link in the two files - a row each, the second against the first (the same)
    assert "**Anomalies - the same channel in 2 files** (each cell against the first file, link_tx_rx.csv)" in md
    rows = [ln for ln in md.splitlines() if ln.startswith("| link_")]
    assert len(rows) == 2 and "| No reply |" in md and "(+" not in rows[1] and "(-" not in rows[1]
    assert rows[0] == "| link_tx_rx.csv | tx_byte ↔ rx_byte | 33 | 21 | 0 | 12 | 4 | 1 | 5 | 3 | 18 | 1 | 1 |"
    assert rows[1] == "| link_mixed.csv | byte TX ↔ byte RX | 33 | 21 | 0 | 12 | 4 | 1 | 5 | 3 | 18 | 1 | 1 |"


def test_defined_streams_tx_rx_both():
    """Owner, 2026-11-19: a signal defined as only TX, only RX, or both with a direction column (TX's code given)."""
    from app.store import Store
    from app.reportparts import find_streams
    st = Store()
    a = st.open_file(os.path.join(EX, "link_tx_rx.csv")).id
    m = st.open_file(os.path.join(EX, "link_mixed.csv")).id
    lab = st.labels(f"{m}/dir")
    tx_code = [int(k) for k, v in lab.items() if v == "TX"][0]
    defs = [{"sources": [f"{a}/rx_byte"], "carries": "rx"},
            {"sources": [f"{m}/byte"], "carries": "both", "dir": f"{m}/dir", "txValue": tx_code}]
    got = {s_["name"]: s_["r"]["count"] for s_ in find_streams(st, [a, m], defs)}
    assert got["rx_byte RX"] == 1992 and got["byte TX"] == 1829 and got["byte RX"] == 1992
    assert got["tx_byte"] == 1829                          # not defined: found by itself
    assert "rx_byte" not in got                            # defined: not found twice


def test_requests_replies_handshake_on_the_demo():
    """Owner, 2026-11-19: answers, reply packets, a handshake - known answers from the demo's protocol."""
    d = _csv("link_tx_rx.csv")
    e = bs.exchange(bs.decode([(d["time"], d["tx_byte"])]), bs.decode([(d["time"], d["rx_byte"])]))
    by = {(q["request"], q["reply"]): q for q in e["pairs"]}
    assert set(by) == {(0x01, 0x81), (0x02, 0x82), (0x10, 0x90)}      # streaming (0x20, 0x05, 0xA0, 0xA1): no reply
    c = by[(0x10, 0x90)]
    assert c["how"] == "id" and c["echo"] == {"request": 0, "reply": 0}                # the sequence byte echoed
    assert (c["requests"], c["replies"], len(c["unanswered"]), len(c["orphans"])) == (299, 280, 18, 0)
    assert [round(x, 2) for x in c["retries"]] == [10.22] and [round(x, 2) for x in c["retried"]] == [10.2]
    assert sum(1 for u in c["unanswered"] if 18.0 <= u < 19.5) == 15               # the dropout: 15 commands lost
    assert 0.005 <= c["latency"]["min"] and c["latency"]["max"] <= 0.0081            # 3-6 ms + the bytes on the wire
    hs = e["handshake"]
    assert [round(h["t"], 1) for h in hs] == [0.0, 19.5]                             # opened, and a reconnect
    assert [(x["dir"], x["type"]) for x in hs[1]["steps"]] == [("TX", 1), ("RX", 0x81), ("TX", 2), ("RX", 0x82)]
    t, y = compute("messages", [(d["time"], d["tx_byte"]), (d["time"], d["rx_byte"])], {"what": "latency", "link": True})
    assert len(t) == 284 and np.all(np.diff(t) >= 0)                                 # 2 + 2 + 280 answered


def _node_csv(path):
    """link_mixed.csv with a numeric direction column of three values: 5 (TX), 9 (RX) and 12 - another node's 60
    bytes after the end (MSG5)."""
    lines = open(os.path.join(EX, "link_mixed.csv"), encoding="utf-8").read().splitlines()
    out = ["time,byte,node"] + [ln.rsplit(",", 1)[0] + "," + ("5" if ln.endswith("TX") else "9") for ln in lines[1:]]
    t_end = float(lines[-1].split(",")[0])
    out += ["%.6f,%d,12" % (t_end + 0.001 * (i + 1), (i * 37) % 256) for i in range(60)]
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return str(path)


def test_any_column_is_a_direction_the_user_says_tx_and_rx(tmp_path):
    """MSG5 (owner, 2026-11-22): "any column with several values, the user says which value is TX and which RX" - a
    numeric node column 5 / 9 / 12: its values counted, TX 5 and RX 9 decoded as before, node 12's bytes in neither."""
    from app.store import Store
    from app.reportparts import find_streams
    st = Store()
    m = st.open_file(_node_csv(tmp_path / "nodes.csv")).id
    vals, counts, distinct = bs.direction_values(st.signal(f"{m}/node")[1])
    assert vals == [5.0, 9.0, 12.0] and counts[2] == 60 and distinct == 3
    assert bs.direction_values(np.arange(100.0))[0] == []                      # 100 values: not a direction column
    defs = [{"sources": [f"{m}/byte"], "carries": "both", "dir": f"{m}/node", "txValue": 5, "rxValue": 9}]
    got = {s_["name"]: s_["r"]["count"] for s_ in find_streams(st, [m], defs)}
    assert got == {"byte TX": 1829, "byte RX": 1992}


def test_direction_values_route(tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    run = c.post("/api/files/open", json={"paths": [_node_csv(tmp_path / "nodes.csv")]}).json()["opened"][0]
    try:
        r = c.post("/api/messages/direction-values", json={"id": f"{run['id']}/node"}).json()
        assert [x["v"] for x in r["values"]] == [5, 9, 12] and r["values"][2]["n"] == 60 and r["most"] == 32
        r = c.post("/api/messages/direction-values", json={"id": f"{run['id']}/time"})
        assert r.status_code in (200, 404)
        t = c.post("/api/messages/direction-values", json={"id": f"{run['id']}/byte"}).json()
        assert t["values"] == [] and t["distinct"] > 32                         # the bytes themselves: too many values
    finally:
        c.delete(f"/api/runs/{run['id']}")


def test_fast_checksums_equal_the_byte_by_byte_ones():
    # 1.40: the C CRC (binascii) and the loop-free Fletcher / XOR give the same values as the per-byte definitions
    rng = np.random.default_rng(3)

    def ccitt(d):
        c = 0xFFFF
        for x in d:
            c ^= x << 8
            for _ in range(8):
                c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
        return c

    def fl(d):
        a = b = 0
        for x in d:
            a = (a + x) & 0xFF
            b = (b + a) & 0xFF
        return a, b
    for n in (0, 1, 2, 7, 40, 300):
        d = bytes(rng.integers(0, 256, n, dtype=np.uint8))
        assert bs.crc16_ccitt(d) == ccitt(d) and bs.fletcher16(d) == fl(d)
        x = 0
        for v in d:
            x ^= v
        assert bs.checksum_ok(b"\xaa\x55" + d + bytes([x]), "xor8", 2) == (n > 0)


def test_the_checksum_found_for_frames_at_once_is_the_one_checked_frame_by_frame():
    # 1.40: _find_checksum's one-byte sums computed for every frame at once - the same fractions as checksum_ok
    rng = np.random.default_rng(5)
    for scheme in bs.SCHEMES:
        raw, frames = b"", []
        for i in range(60):
            body = bytes(rng.integers(0, 256, int(rng.integers(1, 12)), dtype=np.uint8))
            if scheme in bs.SCHEMES_1:
                tail = bytes([[x for x in range(256) if bs.checksum_ok(b"\xaa\x55" + body + bytes([x]), scheme, 2)][0]])
            elif scheme == "crc16ccitt":
                tail = bs.crc16_ccitt(body).to_bytes(2, "big")
            elif scheme == "crc16modbus":
                tail = bs.crc16_modbus(body).to_bytes(2, "little")
            elif scheme == "fletcher16":
                tail = bytes(bs.fletcher16(body))
            else:
                tail = bs.Check(scheme).value(body)
            assert bs.checksum_ok(b"\xaa\x55" + body + tail, scheme, 2)
            fr = b"\xaa\x55" + body + (tail if i % 7 else bytes([tail[0] ^ 1]) + tail[1:])
            frames.append((len(raw), len(fr)))
            raw += fr
        got = bs._find_checksum(raw, frames, {})
        assert got is not None and got[0] == scheme and got[1] == 2
        assert got[2] == pytest.approx(np.mean([bs.checksum_ok(raw[p:p + L], scheme, 2) for p, L in frames[::1]]))


def _walk_reference(b, P, rule, h, check, maxlen):
    """_walk as it was before 1.40 (one header at a time) - what the quicker one must give, frame for frame."""
    n = len(b)
    raw = b.tobytes()
    frames, resyncs, outside = [], [], 0
    j, i = 0, 0
    while True:
        while j < len(P) and P[j] < i:
            j += 1
        if j >= len(P):
            outside += n - i
            break
        p = int(P[j])
        outside += p - i
        L = bs._len_at(b, p, rule)
        end = p + L
        if 3 <= L <= maxlen and end <= n:
            on_header = end == n or (end + 1 < n and b[end] == h[0] and b[end + 1] == h[1]) or end + 1 == n
            ok = bs.checksum_ok(raw[p:end], check[0], check[1]) if check else None
            if on_header or ok:
                frames.append((p, L, ok))
                i = end
                continue
        resyncs.append(p)
        i = p + 1
        outside += 1
    return frames, resyncs, outside


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_the_quicker_walk_gives_the_same_frames(seed):
    rng = np.random.default_rng(seed)
    out = bytearray()
    for _ in range(3000):
        typ = int(rng.integers(0, 3))
        body = bytes(rng.integers(0, 256, 2 + typ * 3, dtype=np.uint8))
        fr = b"\xaa\x55" + bytes([len(body), typ]) + body
        fr += bytes([sum(fr[2:]) & 0xFF])
        if rng.random() < 0.03:                         # a broken frame, junk, a lost byte
            fr = fr[:int(rng.integers(1, len(fr)))]
        if rng.random() < 0.02:
            fr += bytes(rng.integers(0, 256, 3, dtype=np.uint8))
        out += fr
    b = np.frombuffer(bytes(out), dtype=np.uint8)
    P = bs._starts(b, (0xAA, 0x55))
    rules = [{"how": "length", "off": 2, "add": 5}, {"how": "fixed", "len": 9},
             {"how": "type", "off": 3, "lens": {0: 7, 1: 10, 2: 13}}]
    for rule in rules:
        for check in (None, ("sum8", 2)):
            for maxlen in (8, 1024):
                assert bs._walk(b, P, rule, (0xAA, 0x55), check, maxlen) == _walk_reference(b, P, rule, (0xAA, 0x55), check, maxlen)


def test_each_type_says_how_long_its_messages_took():
    """MT1: per type, the median and longest time from a message's first byte to its last (header to footer)."""
    t, b = [], []
    now = 0.0
    for k in range(40):
        fr = bytes([0xEB, 0x90, 1 + k % 2, 5, k, 0])                  # header, type, length 5 + 1 ... a fixed size
        for byte in fr:
            t.append(now); b.append(byte); now += 0.0005 if k % 2 else 0.001   # type 2's bytes twice as fast
        now += 0.02
    r = bs.decode([(np.array(t), np.array(b, dtype=np.float64))])          # the framing found by itself
    d = {x["type"]: x for x in r["types"]}
    assert set(d) == {1, 2} and r["count"] == 40
    assert abs(d[1]["duration"] - 0.005) < 1e-9 and abs(d[2]["duration"] - 0.0025) < 1e-9
    assert abs(d[1]["maxDuration"] - 0.005) < 1e-9


# MS1 - a checksum by its parameters: the catalogue's check values ("123456789"), found by itself, a custom CRC, `to`

CHECK_VALUES = {"crc8": 0xF4, "crc8maxim": 0xA1, "crc16ccitt": 0x29B1, "crc16xmodem": 0x31C3, "crc16kermit": 0x2189,
                "crc16x25": 0x906E, "crc16modbus": 0x4B37, "crc16arc": 0xBB3D, "crc32": 0xCBF43926, "crc32c": 0xE3069283}


@pytest.mark.parametrize("name", sorted(CHECK_VALUES))
def test_the_crc_catalogue_gives_its_check_values(name):
    p = bs.CRC_PRESETS[name]
    assert bs.crc_value(b"123456789", p) == CHECK_VALUES[name]
    assert bs.Check(name).value(b"123456789") == CHECK_VALUES[name].to_bytes(p[0] // 8, p[6])
    custom = {"scheme": "crc", "width": p[0], "poly": hex(p[1]), "init": hex(p[2]), "refin": p[3], "refout": p[4],
              "xorout": p[5], "order": p[6]}
    assert bs.Check(custom).value(b"123456789") == bs.Check(name).value(b"123456789")   # the same by its parameters


def _crc_stream(name, n=300, order=None):
    rng = np.random.default_rng(11)
    ck = bs.Check({"scheme": name, **({"order": order} if order else {})})
    out = []
    for i in range(n):
        body = bytes([i % 3]) + bytes(rng.integers(0, 256, 9, dtype=np.uint8))
        fr = b"\xaa\x55" + bytes([len(body) + 2 + ck.size]) + body
        out.append(fr + ck.value(fr[2:]))
    return np.frombuffer(b"".join(out), dtype=np.uint8)


@pytest.mark.parametrize("name", ["crc16arc", "crc16x25", "crc32", "crc32c", "crc8maxim"])
def test_a_crc_of_the_catalogue_is_found_by_itself(name):
    b = _crc_stream(name)
    r = bs.decode([(np.arange(len(b)) * 1e-3, b.astype(float))])
    assert r["checksum"] and r["checksum"]["scheme"] == name, r["checksum"]
    assert r["count"] == 300 and r["errors"] == 0 and r["ckLen"] == bs.CRC_PRESETS[name][0] // 8


def test_a_custom_crc_and_its_range_in_a_structure():
    from svcore import protocol as P
    # CRC-16 poly 0x3D65 (CRC-16/EN-13757: init 0, xorout FFFF), big-endian, over bytes 3..10 only (a spare byte after)
    spec = {"scheme": "crc", "width": 16, "poly": "0x3D65", "init": 0, "refin": False, "refout": False,
            "xorout": "0xFFFF", "order": "big", "from": 3, "to": 11}
    ck = bs.Check(spec)
    assert bs.crc_value(b"123456789", ck.crc) == 0xC2B7               # the catalogue's check value
    frames = []
    for i in range(20):
        fr = b"\xaa\x55\x0e" + bytes(range(i, i + 8)) + b"\x00"
        frames.append(fr + ck.value(fr[3:11]))
    bad = bytearray(frames[5])
    bad[4] ^= 0xFF
    frames[5] = bytes(bad)
    proto = {"kind": "binary", "header": "AA55", "length": {"offset": 2, "add": 0}, "checksum": spec,
             "messages": [{"id": 0, "name": "M", "fields": [{"name": "a", "offset": 3, "type": "u8"}]}]}
    out, rep = P.frames_binary(b"".join(frames), P.check(proto))
    assert rep["bad"] == 1 and sum(1 for f in out if f[3] == "ok") == 19
    assert bs.checksum_ok(frames[0], spec, 3, 11) and not bs.checksum_ok(frames[0], spec, 3)   # `to` matters
    with pytest.raises(P.ProtocolError, match="8, 16 or 32"):
        P.check({**proto, "checksum": {**spec, "width": 12}})
