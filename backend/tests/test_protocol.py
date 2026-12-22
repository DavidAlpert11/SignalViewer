"""MSG2: a message structure -> a recording. Known answers: the serial link demo's values (written by formulas in
make_serial_link: LSB / MSB first, signed, 32-bit, float, bits, scale), the NMEA file (positions, the lost fix, a bad
checksum, a maker's own sentence), the proposals (binary fields guessed, NMEA recognised), the .nmea reader."""
import json
import math
import os
import struct

import numpy as np
import pytest

from svcore import protocol as P
from svcore.example_data import make_gps_nmea as gn
from svcore.example_data import make_serial_link as sl

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")


def _link(col):
    d = np.genfromtxt(os.path.join(EX, "serial_link", "link_tx_rx.csv"), delimiter=",", names=True)
    return [(d["time"], d[col])]


def _struct(name):
    return json.load(open(os.path.join(EX, "serial_link", name), encoding="utf-8"))


def test_binary_fields_lsb_msb_signed_bits_float():
    tx = P.parse(_link("tx_byte"), _struct("link_tx.svmsg.json"))
    assert tx["report"]["messages"] == {"HELLO": 2, "CONFIG": 2, "SETPOINT": 1495, "COMMAND": 299, "HEARTBEAT": 29}
    t, roll = tx["signals"]["SETPOINT.roll_cmd"]
    want = np.array([round(sl.roll_cmd(x - 0.0003) * 100) / 100 for x in t])        # the frame's first byte: t + 0.3 ms
    assert np.allclose(roll, want, atol=0.011)                                      # i16 LSB first, x0.01, negative too
    assert roll.min() < -19.9 and roll.max() > 19.9
    _t, armed = tx["signals"]["SETPOINT.armed"]
    assert set(np.unique(armed)) == {0.0, 1.0} and armed[0] == 0                    # bit 0 of the flags byte
    _t, param = tx["signals"]["COMMAND.param"]
    assert np.allclose(param[:20], [1.5 * (n % 20) for n in range(20)])             # f32 LSB first
    rx = P.parse(_link("rx_byte"), _struct("link_rx.svmsg.json"))
    _t, alt = rx["signals"]["ATTITUDE.alt"]
    assert 50.0 <= alt.min() < 50.2 and 79.9 < alt.max() <= 80.0                    # i32 LSB first, cm -> m
    _t, yaw = rx["signals"]["ATTITUDE.yaw"]
    assert yaw.min() >= 0 and yaw.max() > 359                                       # u16 MSB first
    _t, temp = rx["signals"]["STATUS.temp"]
    assert temp.min() == 25 and temp.max() == 30                                    # i8
    assert rx["labels"]["STATUS.mode"] == {1: "MANUAL", 2: "AUTO"}
    assert rx["report"]["bad"] == 2                                                 # the two CRC errors left out, counted


def test_suggested_binary_structure_reads_like_the_real_one():
    s = P.suggest(_link("rx_byte"))
    assert (s["header"], s["length"], s["type"], s["checksum"]) == ("EB90", {"offset": 3, "add": 6}, {"offset": 2},
                                                                     {"scheme": "crc16ccitt", "from": 2})
    att = next(m for m in s["messages"] if m["id"] == 0xA0)
    got = [(f["offset"], f["type"], f["endian"]) for f in att["fields"]]
    assert got[3][0] == 10 and got[3][1] in ("i32", "u32") and got[3][2] == "le"       # a positive altitude: either reads
    assert got[:3] + got[4:] == [(4, "i16", "be"), (6, "i16", "be"), (8, "u16", "be"), (14, "i16", "le")]
    tx = P.suggest(_link("tx_byte"))
    sp = next(m for m in tx["messages"] if m["id"] == 0x20)
    assert [(f["offset"], f["type"]) for f in sp["fields"][:3]] == [(4, "i16"), (6, "i16"), (8, "u16")]
    cmd = next(m for m in tx["messages"] if m["id"] == 0x10)
    assert [f["type"] for f in cmd["fields"]] == ["u8", "u8", "f32"] and cmd["fields"][0]["name"] == "counter"
    # what it proposed is a structure the parser takes as it is
    out = P.parse(_link("rx_byte"), s)
    assert out["report"]["messages"]["MSG_A0"] == 1421


def test_nmea_file_and_uart():
    run, rep = P.load_nmea(os.path.join(EX, "gps_nmea", "receiver.nmea"), "receiver.nmea")
    assert rep["messages"] == {"GGA": 899, "RMC": 900, "VTG": 180, "GSA": 180, "GSV": 180}
    assert rep["bad"] == 1 and rep["unknown"] == {"PDEMO": 180}
    lat = run.signals["GGA.lat [deg]"]
    t = lat.time
    want = [gn.track(x)[0] for x in t]
    ok = np.isfinite(lat.data)
    assert np.allclose(lat.data[ok], np.array(want)[ok], atol=2e-6)                 # ddmm.mmmm -> degrees
    assert int((~ok).sum()) == 25                                                    # the fix lost 5 s (5 Hz)
    assert t[0] == 0 and t[-1] == pytest.approx(179.8)                               # time from the sentences' own clock
    st = run.signals["RMC.status"]
    assert set(st.labels.values()) == {"A", "V"}
    d = np.genfromtxt(os.path.join(EX, "gps_nmea", "receiver_uart.csv"), delimiter=",", names=True)
    s = P.suggest([(d["time"], d["rx_byte"])])
    assert s["kind"] == "text" and s["checksum"] == "nmea"
    assert [m["id"] for m in s["messages"]][:2] == ["RMC", "GGA"] or [m["id"] for m in s["messages"]][:2] == ["GGA", "RMC"]
    pd = next(m for m in s["messages"] if m["id"] == "PDEMO")
    assert [(f["index"], f["type"]) for f in pd["fields"]] == [(1, "number"), (2, "number"), (3, "number")]
    out = P.parse([(d["time"], d["rx_byte"])], s)
    assert out["report"]["messages"]["PDEMO"] == 180 and out["report"]["bad"] == 1
    t2, temp = out["signals"]["PDEMO.f1"]
    assert temp[0] == pytest.approx(31.0) and temp[-1] == pytest.approx(31 + 179 / 60, abs=0.05)


def test_structure_mistakes_said():
    with pytest.raises(P.ProtocolError, match="no messages"):
        P.check({"kind": "binary", "messages": []})
    with pytest.raises(P.ProtocolError, match="i17"):
        P.check({"kind": "binary", "header": "AA55", "size": 8, "messages": [{"id": 1, "name": "A", "fields": [{"name": "x", "offset": 2, "type": "i17"}]}]})
    with pytest.raises(P.ProtocolError, match="how long"):
        P.check({"kind": "binary", "header": "AA55", "messages": [{"id": 1, "name": "A", "fields": []}]})
    for bad in ("ZZ", "AAZZ", "AA5G"):                      # not hex: said, never dropped to a shorter header
        with pytest.raises(P.ProtocolError, match="not hex"):
            P.check({"kind": "binary", "header": bad, "size": 8, "messages": [{"id": 1, "name": "A", "fields": []}]})
    with pytest.raises(P.ProtocolError, match="not hex"):
        P.check({"kind": "binary", "header": "AA55", "footer": "0DXA", "messages": [{"id": 1, "name": "A", "fields": []}]})
    P.check({"kind": "binary", "header": "AA 55", "size": 8, "messages": [{"id": 1, "name": "A", "fields": []}]})
    # MSG-1: no recording - what happened and what to do, never empty brackets
    with pytest.raises(P.ProtocolError, match=r"No message starts with 12 34: set the header in step 2 .*Propose again"):
        P.to_run("x", "python:x", P.parse(_link("tx_byte"), {"kind": "binary", "header": "1234", "size": 8,
                                                             "messages": [{"id": 0, "name": "A", "fields": [{"name": "v", "offset": 2}]}]}))


def test_no_recording_says_what_happened_and_what_to_do():
    """MSG-1 (the review's item 9): each way a structure gives nothing names the step that fixes it."""
    tx = _link("tx_byte")
    st = json.load(open(os.path.join(EX, "serial_link", "link_tx.svmsg.json"), encoding="utf-8"))
    def why(change):
        with pytest.raises(P.ProtocolError) as e:
            P.to_run("x", "python:x", P.parse(tx, {**st, **change}))
        assert "()" not in str(e.value) and "step" in str(e.value)
        return str(e.value)
    assert "every one has a bad checksum (crc16ccitt): set the checksum in step 2" in why({"checksum": {"scheme": "crc16ccitt", "from": 2}})
    assert "none of a type the structure describes (seen: 0x" in why({"messages": [{"id": 0x77, "name": "X", "fields": [{"name": "v", "offset": 4}]}]})
    with pytest.raises(P.ProtocolError, match="none gives a value: add fields in step 3, or tick a message in step 4"):
        P.to_run("x", "python:x", P.parse(tx, st, {"skip": [m["name"] for m in st["messages"]]}))      # every message left out
    assert "No message starts with AB CD" in why({"header": "ABCD"})


def test_one_count_from_a_structure_and_from_the_framing_found():
    """MSG-1 (item 3): found = good + bad checksum + broken - by the structure and by the framing found by itself."""
    from svcore import bytestream as bs
    tx = _link("tx_byte")
    st = json.load(open(os.path.join(EX, "serial_link", "link_tx.svmsg.json"), encoding="utf-8"))
    a = P.counts(P.parse(tx, st)["report"])
    b = P.counts(bs.decode(tx))
    assert a == b and a["found"] == a["good"] + a["bad"] + a["broken"]
    assert a["bad"] == 2 and a["broken"] == 1 and a["good"] > 1800


def test_nmea_checksum_and_hemispheres():
    assert P.nmea_ok("$GPGGA,120000.00,3204.8000,N,03446.8000,E,1,09,0.9,35.0,M,18.2,M,,*52") is True
    assert P.nmea_ok("$GPGGA,120000.00,3204.8000,N,03446.8000,E,1,09,0.9,35.0,M,18.2,M,,*53") is False
    assert P._num("3204.8000", "lat", "S") == pytest.approx(-32.08)
    assert P._num("03446.8000", "lon", "W") == pytest.approx(-(34 + 46.8 / 60))
    assert P._num("235959.50", "hhmmss") == pytest.approx(86399.5)
    assert math.isnan(P._num("", "number"))


def test_demo_files_are_what_the_generators_write(tmp_path):
    gn.main(str(tmp_path / "g"))
    sl.main(str(tmp_path / "s"))
    for sub, f in (("g", "receiver.nmea"), ("g", "receiver_uart.csv"), ("s", "link_tx.svmsg.json"), ("s", "link_rx.svmsg.json")):
        folder = {"g": "gps_nmea", "s": "serial_link"}[sub]
        assert (tmp_path / sub / f).read_bytes() == open(os.path.join(EX, folder, f), "rb").read()


def test_parse_route_makes_a_recording_with_the_given_id():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store
    c = TestClient(app)
    lr = store.open_file(os.path.join(EX, "serial_link", "link_tx_rx.csv"))
    r = c.post("/api/messages/parse", json={"sources": [f"{lr.id}/tx_byte"], "params": {}, "structure": _struct("link_tx.svmsg.json"),
                                            "name": "tx - messages", "id": "msgtest1"}).json()
    assert r["run"] == "msgtest1" and "msgtest1/SETPOINT.roll_cmd [deg]" in r["signals"]
    s = c.post("/api/messages/suggest", json={"sources": [f"{lr.id}/rx_byte"], "params": {}}).json()["structure"]
    assert s["header"] == "EB90"
    bad = c.post("/api/messages/parse", json={"sources": [f"{lr.id}/tx_byte"], "params": {}, "structure": {"kind": "x"}})
    assert bad.status_code == 400 and "kind" in bad.json()["detail"]
    assert c.get("/api/messages/nmea").json()["structure"]["name"] == "NMEA 0183"
    n = store.open_file(os.path.join(EX, "gps_nmea", "receiver.nmea"))
    assert "GGA.lat [deg]" in n.run.signals


def test_footer_no_length_byte():
    """Owner, 2026-11-20: "a footer" - the sensor board: A5 5A | type | payload | xor8 | 0D 0A, no length byte."""
    d = np.genfromtxt(os.path.join(EX, "serial_link", "sensor_uart.csv"), delimiter=",", names=True)
    sig = [(d["time"], d["sensor_byte"])]
    out = P.parse(sig, _struct("sensor.svmsg.json"))
    assert out["report"]["messages"] == {"IMU": 1999, "BARO": 400, "MAG": 200} and out["report"]["bad"] == 1
    _t, az = out["signals"]["IMU.az"]
    assert -1.031 <= az.min() and az.max() <= -0.969                                # i16 LSB first, x0.001 g
    _t, p_ = out["signals"]["BARO.pressure"]
    assert p_[0] == 101325 and p_[-1] == pytest.approx(101325 - 12 * 19.95 * 10, abs=1)     # u32
    # the footer alone tells where a message ends: the same without the sizes
    s = P.suggest(sig)
    assert (s["header"], s["footer"], s["checksum"], s["length"]) == ("A55A", "0D0A", {"scheme": "xor8", "from": 2}, None)
    assert [(f["offset"], f["type"], f["endian"]) for f in s["messages"][0]["fields"][:5]] == [(3, "i16", "le")] * 1 + [
        (5, "i16", "le"), (7, "i16", "le"), (9, "i16", "le"), (11, "i16", "le")]
    baro = next(m for m in s["messages"] if m["id"] == 2)
    assert [(f["offset"], f["type"]) for f in baro["fields"]] == [(3, "u32"), (7, "i16")] or baro["fields"][0]["type"] in ("u32", "i32")
    st = _struct("sensor.svmsg.json")
    for m in st["messages"]:
        m.pop("size", None)
    assert P.parse(sig, st)["report"]["messages"]["IMU"] == 1999
    with pytest.raises(P.ProtocolError, match="footer"):
        P.check({**st, "footer": "0D0"})


def test_an_icd_layout_is_a_structure_too():
    """The ICD layout (T61) of the sensor board read as a structure: the same packets, the same values."""
    icd = {"name": "Sensor board", "byte_order": "little",
           "header": {"sync": "0xA55A", "size": 3, "id": {"offset": 2, "type": "u8"}},
           "packets": [{"id": 1, "name": "IMU", "size": 12, "fields": [
               {"name": "az", "offset": 4, "type": "i16", "scale": 0.001, "unit": "g"},
               {"name": "mode", "offset": 0, "type": "u8", "enum": {"0": "A"}}]},
               {"id": 3, "name": "MAG", "size": 6, "fields": [{"name": "mx", "offset": 0, "type": "i16", "byte_order": "big", "scale": 0.1}]}]}
    st = P.check(P.from_icd(icd))
    assert st["header"] == "A55A" and st["type"] == {"offset": 2} and st["messages"][0]["size"] == 15
    assert st["messages"][0]["fields"][0] == {"name": "az", "offset": 7, "type": "i16", "endian": "le", "scale": 0.001, "unit": "g"}
    d = np.genfromtxt(os.path.join(EX, "serial_link", "sensor_uart.csv"), delimiter=",", names=True)
    a = P.parse([(d["time"], d["sensor_byte"])], st)
    b = P.parse([(d["time"], d["sensor_byte"])], _struct("sensor.svmsg.json"))
    ta, ya = a["signals"]["IMU.az"]
    tb, yb = b["signals"]["IMU.az"]
    assert len(ta) == len(tb) + 1                           # no checksum in the ICD: the frame hit by noise is kept
    keep = np.isin(ta, tb)
    assert np.allclose(ya[keep], yb)
    assert np.allclose(a["signals"]["MAG.mx"][1], b["signals"]["MAG.mx"][1])


def _frames_with(payloads, header=b"\xAA\x55"):
    """A stream of fixed-length frames: header + payload, 1 ms apart."""
    data = b"".join(header + p for p in payloads)
    t = np.arange(len(data)) * 0.001
    return [(t, np.frombuffer(data, dtype=np.uint8).astype(float))]


def test_double_ascii_and_a_conversion_formula():
    """MSG8 (owner, 2026-11-22: "convert hex to double and to ascii; a variable of two bytes LSB / MSB with a conversion
    formula, as on the other variables; 8 bytes to a double"): a frame AA 55 | u16 LSB first | f64 MSB first | 6 bytes
    of text. The u16 through "x*0.01 - 40", the double read MSB first, the text a state of its texts."""
    pays = []
    for k in range(20):
        pays.append(struct.pack("<H", 5000 + k) + struct.pack(">d", 1.5 * k) + (b"SN%03d\0" % (k % 3)))
    sig = _frames_with(pays)
    proto = {"kind": "binary", "header": "AA55", "size": 18, "messages": [{"id": 0, "name": "M", "fields": [
        {"name": "temp", "offset": 2, "type": "u16", "endian": "le", "formula": "x*0.01 - 40", "unit": "C"},
        {"name": "speed", "offset": 4, "type": "f64", "endian": "be"},
        {"name": "serial", "offset": 12, "type": "ascii", "size": 6}]}]}
    out = P.parse(sig, proto)
    _t, temp = out["signals"]["M.temp"]
    assert np.allclose(temp, (5000 + np.arange(20)) * 0.01 - 40)
    assert np.allclose(out["signals"]["M.speed"][1], 1.5 * np.arange(20))
    codes = out["signals"]["M.serial"][1]
    lab = out["labels"]["M.serial"]
    assert [lab[int(c)] for c in codes[:4]] == ["SN000", "SN001", "SN002", "SN000"]
    # the guided view: the text itself and the converted value
    from svcore import msginspect as MI
    fr = MI.inspect(sig, structure=proto)["frames"][1]
    assert fr["values"][0] == pytest.approx(10.01) and fr["values"][1] == pytest.approx(1.5) and fr["values"][2] == "SN001"
    assert fr["roles"][12:18] == ["field"] * 6
    # a formula that is not one: said with the field's name
    bad = json.loads(json.dumps(proto))
    bad["messages"][0]["fields"][0]["formula"] = "x +* 2"
    with pytest.raises(P.ProtocolError, match="M.temp"):
        P.check(bad)
    bad["messages"][0]["fields"][0]["formula"] = "y * 2"
    with pytest.raises(P.ProtocolError, match="unknown name 'y'"):
        P.parse(sig, bad)


def test_the_proposal_reads_a_counter_a_double_and_text():
    """MSG9 (owner, 2026-11-22): one kind of message of one length - AA 55 | a 16-bit counter | a double | 6 bytes of
    text with a NUL. Before: the counter's high byte taken for a type byte (three kinds of message), the NUL for a
    footer, the double for a float and loose bytes. Now each as it is, in both byte orders."""
    from svcore import bytestream as bs
    for fmt, en in (("<H", "le"), (">H", "be")):
        data = b"".join(b"\xAA\x55" + struct.pack(fmt, 5000 + k) + struct.pack(">d", 1.5 * k) + (b"SN%03d\0" % (k % 3)) for k in range(400))
        t = np.array([i * 0.0005 + (i // 18) * 0.01 for i in range(len(data))])
        bs._CACHE.clear()
        s = P.suggest([(t, np.frombuffer(data, np.uint8).astype(float))])
        assert s["type"] is None and s["size"] == 18 and not s.get("footer") and len(s["messages"]) == 1
        got = [(f["offset"], f["type"], f.get("endian"), f.get("size")) for f in s["messages"][0]["fields"]]
        assert got == [(2, "u16", en, None), (4, "f64", "be", None), (12, "ascii", None, 6)], got


def test_each_message_timing():
    """MT1: per message type - its duration (first to last byte), the interval since the previous of its type, the
    line's silence before it, its length; every message, a bad one (checksum) too as the silence's edge."""
    proto = {"kind": "binary", "header": "AA55", "type": {"offset": 2}, "length": {"offset": 3},
             "messages": [{"id": 1, "name": "A", "fields": [{"name": "x", "offset": 4, "type": "u8"}]},
                          {"id": 2, "name": "B", "fields": [{"name": "y", "offset": 4, "type": "u8"}]}]}
    frames = [bytes([0xAA, 0x55, 1, 5, 7]), bytes([0xAA, 0x55, 2, 6, 9, 0]), bytes([0xAA, 0x55, 1, 5, 8])]
    t, b, now = [], [], 0.0
    for k, fr in enumerate(frames):
        for byte in fr:                                   # 1 ms per byte, 10 ms of silence between frames
            t.append(now); b.append(byte); now += 0.001
        now += 0.010
    out = P.parse([(np.array(t), np.array(b, dtype=np.float64))], proto)
    s = out["signals"]
    assert set(k for k in s if ".timing." in k) == {f"{m}.timing.{x}" for m in "AB" for x in P.TIMING}
    assert np.allclose(s["A.timing.duration"][1], [0.004, 0.004]) and np.allclose(s["B.timing.duration"][1], [0.005])
    assert np.allclose(s["A.timing.bytes"][1], [5, 5]) and np.allclose(s["B.timing.bytes"][1], [6])
    assert np.isnan(s["A.timing.interval"][1][0]) and np.isclose(s["A.timing.interval"][1][1], 0.031)   # A: 5 bytes + 10 ms, B: 6 bytes + 10 ms
    assert np.isnan(s["A.timing.gap_before"][1][0]) and np.isclose(s["A.timing.gap_before"][1][1], 0.011)
    assert np.isclose(s["B.timing.gap_before"][1][0], 0.011)
    assert out["units"]["A.timing.duration"] == "s" and out["units"]["A.timing.bytes"] == "B"
    # the recording: the timing signals beside the fields, with their units
    run = P.to_run("x", "python:x", out)
    assert "A.timing.duration [s]" in run.signals and "B.timing.bytes [B]" in run.signals


def test_text_message_timing():
    """MT1: sentences with byte times - the same timing per sentence type."""
    text = "$GPAAA,1*00\r\n$GPAAA,2*00\r\n"
    t = np.arange(len(text)) * 0.001
    proto = {"kind": "text", "start": "$", "messages": [{"id": "GPAAA", "name": "AAA", "fields": [{"name": "v", "index": 1}]}]}
    out = P.parse([(t, np.frombuffer(text.encode("latin-1"), dtype=np.uint8).astype(np.float64))], proto)
    s = out["signals"]
    assert np.allclose(s["AAA.timing.bytes"][1], [11, 11]) and np.allclose(s["AAA.timing.duration"][1], [0.010, 0.010])
    assert np.isclose(s["AAA.timing.interval"][1][1], 0.013)


def test_a_counter_and_the_devices_clock_marked_or_found():
    """MS6: a field marked as the sequence counter (any width, wrapping) gives the messages missing before each message;
    one marked as the device's time (its tick found by itself) the delay from the device and its clock's drift. A
    proposed structure marks both by itself - never an angle that ramps at a clock's rate (it wraps at 360 deg)."""
    import struct
    rng = np.random.default_rng(3)
    n = 3000
    keep = np.ones(n, dtype=bool)
    keep[[500, 501, 502, 1700]] = False                       # four messages lost on the way
    tx = []
    for i in range(n):
        body = bytes([0x30, 9]) + struct.pack("<HIh", i % 65536, (1_000_000 + i * 20) % 2 ** 32, int(1000 * np.sin(i / 50)))
        tx.append(b"\xAA\x55" + body + bytes([sum(body) & 0xFF]))
    t, b = [], []
    for i in np.flatnonzero(keep):
        t0 = i * 0.020 * (1 + 20e-6) + 0.002 + rng.uniform(0, 0.003)      # the capture's clock 20 ppm faster
        for k, x in enumerate(tx[i]):
            t.append(t0 + k * 1e-4)
            b.append(x)
    sig = (np.asarray(t), np.asarray(b, dtype=float))
    st = P.suggest([sig])
    roles = {f.get("role"): f for f in st["messages"][0]["fields"] if f.get("role")}
    assert roles["counter"]["type"] == "u16" and roles["time"]["tick"] == 0.001, st["messages"][0]["fields"]
    out = P.parse([sig], st)
    nm = st["messages"][0]["name"]
    c, k = out["report"]["counters"][nm], out["report"]["clocks"][nm]
    assert c["lost"] == 4 and c["jumps"] == 2 and c["repeats"] == 0
    assert 0.002 < k["delayMax"] < 0.0045 and abs(k["driftPpm"] - 20) < 5
    lost = out["signals"][nm + ".timing.lost"][1]
    assert np.nansum(lost) == 4 and out["units"][nm + ".timing.delay"] == "s"
    with pytest.raises(P.ProtocolError, match="whole number"):
        P.check({**st, "messages": [{**st["messages"][0], "fields": [{"name": "x", "type": "f32", "offset": 4, "role": "time"}]}]})


def test_wide_lengths_two_byte_ids_a_layout_by_mode_byte_and_arrays():
    """MS3: a 2-byte length (MSB first) found by itself and given; a 2-byte message id; one id whose layout a mode byte
    chooses (`when`); a fixed array and one whose count is another field (a GSV's satellites) - one signal per element,
    NaN past the count."""
    import struct
    from svcore import msginspect as M
    rng = np.random.default_rng(5)
    frames = []
    for i in range(400):
        if i % 2:
            mode = i % 4 // 2 + 1                                   # 1: a position, 2: a status - same id 0x0102
            body = struct.pack("<B", mode) + (struct.pack("<ii", 32_000_000 + i, 34_000_000 - i) if mode == 1 else struct.pack("<HB", 1200 + i, 7))
            mid = 0x0102
        else:
            n = 3 + i % 5                                            # satellites in view: their SNRs
            body = struct.pack("<B", n) + bytes(int(30 + (i + k) % 20) for k in range(n)) + struct.pack("<hhh", 1, -2, 3)
            mid = 0x0201
        pay = struct.pack(">H", mid) + body
        fr = b"\xC0\xDE" + struct.pack(">H", len(pay) + 300) + pay   # a length that needs two bytes
        fr += b"\x00" * 300 + bytes([sum(fr[2:] + b"\x00" * 0) & 0xFF])
        frames.append(fr)
    t, b = [], []
    for i, fr in enumerate(frames):
        for k, x in enumerate(fr):
            t.append(i * 0.05 + k * 1e-5)
            b.append(x)
    sig = (np.asarray(t), np.asarray(b, dtype=float))
    from svcore import bytestream as bs
    r = bs.decode([sig])
    assert r["rule"]["how"] == "length" and r["rule"].get("size") == 2 and r["rule"]["endian"] == "be", r["rule"]
    st = {"kind": "binary", "header": "C0DE", "length": {"offset": 2, "size": 2, "endian": "be", "add": 5 - 4 + 1},
          "type": {"offset": 4, "size": 2, "endian": "be"}, "checksum": None,
          "messages": [
              {"id": 0x0102, "name": "POS", "when": {"offset": 6, "value": 1},
               "fields": [{"name": "lat", "type": "i32", "offset": 7, "scale": 1e-6}, {"name": "lon", "type": "i32", "offset": 11, "scale": 1e-6}]},
              {"id": 0x0102, "name": "STAT", "when": {"offset": 6, "value": 2},
               "fields": [{"name": "volts", "type": "u16", "offset": 7, "scale": 0.01}]},
              {"id": 0x0201, "name": "SATS", "fields": [{"name": "n", "type": "u8", "offset": 6},
                                                        {"name": "snr", "type": "u8", "offset": 7, "count": "n"}]}]}
    st["length"]["add"] = r["rule"]["add"]
    out = P.parse([sig], st)
    assert out["report"]["messages"] == {"POS": 100, "STAT": 100, "SATS": 200}, out["report"]
    assert abs(out["signals"]["POS.lat"][1][0] - 32.000001) < 1e-9
    snr6 = out["signals"]["SATS.snr[6]"][1]                       # only messages with 7 satellites have it
    assert np.isnan(snr6).sum() == 160 and np.isfinite(snr6).sum() == 40
    assert "SATS.snr[7]" not in out["signals"]
    fixed = {**st, "messages": [*st["messages"][:2], {"id": 0x0201, "name": "SATS", "fields": [
        {"name": "snr", "type": "u8", "offset": 7, "count": 3}]}]}
    assert set(k for k in P.parse([sig], fixed)["signals"] if k.startswith("SATS.snr")) == {"SATS.snr[0]", "SATS.snr[1]", "SATS.snr[2]"}
    ins = M.inspect([sig], None, fixed, n=4)
    f0 = ins["frames"][0]
    assert f0["roles"][2:6] == ["length", "length", "type", "type"] and f0["roles"][7:10] == ["field"] * 3
    assert ins["summary"]["byMessage"] == {"POS": 100, "STAT": 100, "SATS": 200}
    with pytest.raises(P.ProtocolError, match="when"):
        P.check({**st, "messages": [{**m, "when": None} for m in st["messages"]]})
    with pytest.raises(P.ProtocolError, match="count"):
        P.check({**st, "messages": [{"id": 1, "name": "A", "fields": [{"name": "x", "type": "u8", "offset": 6, "count": "nope"}]}]})
