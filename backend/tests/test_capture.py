"""MS7: bytes captured off a network or a wire opened as recordings - a pcap / pcapng's UDP and TCP streams (one byte
signal each, every byte at its packet's time), a raw dump (.bin that is not an ArduPilot log), and
`signalviewer-cli messages` decoding them for CI (counts, the recording, the exit code, JUnit)."""
import json
import os
import struct
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from signalviewer import cli  # noqa: E402
from svcore import capture as C  # noqa: E402

client = TestClient(app)


def _frames(n=60):
    out = []
    for i in range(n):
        pay = struct.pack("<Bh", i % 256, 100 * i % 30000)
        body = bytes([len(pay), 0x30]) + pay
        out.append(b"\xAA\x55" + body + bytes([sum(body) & 0xFF]))
    return out


def _eth_udp(payload, sport=14550, dport=14555, src=(10, 0, 0, 1), dst=(10, 0, 0, 2), vlan=False):
    udp = struct.pack(">HHHH", sport, dport, 8 + len(payload), 0) + payload
    ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 0, 0, 64, 17, 0, bytes(src), bytes(dst)) + udp
    eth = b"\x00" * 12 + (b"\x81\x00\x00\x05" if vlan else b"") + b"\x08\x00"
    return eth + ip


def _eth_tcp(payload, sport=5000, dport=6000):
    tcp = struct.pack(">HHIIBBHHH", sport, dport, 1, 0, 5 << 4, 0x18, 1000, 0, 0) + payload
    ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(tcp), 0, 0, 64, 6, 0, bytes((1, 1, 1, 1)), bytes((2, 2, 2, 2))) + tcp
    return b"\x00" * 12 + b"\x08\x00" + ip


def _pcap(packets):
    out = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    for t, p in packets:
        out += struct.pack("<IIII", int(t), int(round((t % 1) * 1e6)), len(p), len(p)) + p
    return out


def _pcapng(packets):
    def block(bt, body):
        body += b"\x00" * ((4 - len(body) % 4) % 4)
        return struct.pack("<II", bt, 12 + len(body)) + body + struct.pack("<I", 12 + len(body))
    out = block(0x0A0D0D0A, struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1))
    out += block(1, struct.pack("<HHI", 1, 0, 65535) + struct.pack("<HHB3x", 9, 1, 9) + struct.pack("<HH", 0, 0))   # ns
    for t, p in packets:
        ts = int(round(t * 1e9))
        out += block(6, struct.pack("<IIIII", 0, ts >> 32, ts & 0xFFFFFFFF, len(p), len(p)) + p)
    return out


def _packets():
    pk = [(1000.0 + i * 0.02, _eth_udp(fr, vlan=i % 3 == 0)) for i, fr in enumerate(_frames())]
    pk += [(1000.005 + i * 0.1, _eth_tcp(b"$GPGGA,1*00\r\n")) for i in range(5)]
    pk.append((1000.3, b"\x00" * 12 + b"\x08\x06" + b"\x00" * 28))      # ARP: counted, not read
    return sorted(pk)


def test_pcap_and_pcapng_give_a_byte_signal_per_stream(tmp_path):
    for name, maker in (("cap.pcap", _pcap), ("cap.pcapng", _pcapng)):
        p = tmp_path / name
        p.write_bytes(maker(_packets()))
        flows, rep = C.read_capture(str(p))
        assert set(flows) == {"udp 14550>14555", "tcp 5000>6000"} and rep["otherPackets"] == 1, (name, rep)
        t, b = flows["udp 14550>14555"]
        assert len(b) == 60 * 8 and b[:2].tolist() == [0xAA, 0x55]
        assert t[0] == 0.0 and abs(t[8] - 0.02) < 1e-6 and t[7] == t[0]     # every byte at its packet's time
        r = client.post("/api/files/open", json={"paths": [str(p)]}).json()
        assert r["opened"], r
        names = {s["name"] for s in r["opened"][0]["signals"]}
        assert names == {"udp 14550>14555", "tcp 5000>6000"}, names


def test_a_bin_that_is_not_an_ardupilot_log_is_a_raw_dump(tmp_path):
    p = tmp_path / "uart.bin"
    p.write_bytes(b"".join(_frames()))
    run, rep = C.load_raw(str(p), "uart")
    assert list(run.signals) == ["byte"] and len(run.time) == 480 and abs(run.time[1] - 10 / 115200) < 1e-12
    assert "115200" in rep["timedAs"]
    r = client.post("/api/files/open", json={"paths": [str(p)]}).json()
    assert [s["name"] for s in r["opened"][0]["signals"]] == ["byte"] and not r.get("errors"), r


def test_the_cli_decodes_a_capture_for_ci(tmp_path, capsys):
    p = tmp_path / "cap.pcapng"
    p.write_bytes(_pcapng(_packets()))
    st = tmp_path / "s.svmsg.json"
    st.write_text(json.dumps({"kind": "binary", "header": "AA55", "length": {"offset": 2, "add": 5}, "type": {"offset": 3},
                              "checksum": {"scheme": "sum8", "from": 2},
                              "messages": [{"id": 0x30, "name": "TICK", "fields": [
                                  {"name": "seq", "type": "u8", "offset": 4, "role": "counter"}, {"name": "v", "type": "i16", "offset": 5}]}]}))
    out = tmp_path / "dec.csv"
    rc = cli.main(["messages", str(p), "--signal", "udp 14550>14555", "--structure", str(st), "--out", str(out),
                   "--junit", str(tmp_path / "j.xml"), "--json"])
    res = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert rc == 0 and res["streams"][0]["byMessage"] == {"TICK": 60} and res["streams"][0]["bad"] == 0
    assert out.exists() and "TICK.v" in out.read_text().splitlines()[0]
    assert 'failures="0"' in (tmp_path / "j.xml").read_text()
    data = bytearray(p.read_bytes())                       # one message corrupted: exit 1 (and 0 with --max-bad 1)
    k = data.find(b"\xAA\x55", len(data) // 2)
    data[k + 5] ^= 0xFF
    p.write_bytes(bytes(data))
    assert cli.main(["messages", str(p), "--signal", "udp 14550>14555", "--structure", str(st)]) == 1
    assert cli.main(["messages", str(p), "--signal", "udp 14550>14555", "--structure", str(st), "--max-bad", "1"]) == 0
