"""MS5: structures imported from a C header, an ICD table (CSV) and a MAVLink XML - each decodes real bytes: the
frame from the file when it has one (a header struct, MAVLink's own with its CRC and crc_extra), else from the
structure found; fields in order, bit fields, arrays, text, enums."""
import struct

import numpy as np
import pytest

from svcore import protocol as P
from svcore import structimport as SI

HEADER_H = """
#include <stdint.h>
#define MSG_ATT_ID 0x20
#define MSG_STAT_ID 0x21
#define FRAME_SYNC 0xAA55
typedef struct __attribute__((packed)) {
    uint16_t sync;      /* AA 55 */
    uint8_t  len;       // payload bytes
    uint8_t  id;
} frame_header_t;

typedef struct __attribute__((packed)) {
    int16_t roll;
    int16_t pitch;
    float   q[4];
} MSG_ATT;

// id: 0x21
typedef struct __attribute__((packed)) {
    uint8_t armed : 1;
    uint8_t mode  : 3;
    char    name[6];
    uint32_t uptime_ms;
} MSG_STAT;
"""


def _stream(frames, dt=0.02):
    t, b = [], []
    for i, fr in enumerate(frames):
        for k, x in enumerate(fr):
            t.append(i * dt + k * 1e-5)
            b.append(x)
    return np.asarray(t), np.asarray(b, dtype=float)


def test_a_c_header_with_its_frame_header_decodes_the_stream():
    frames = []
    for i in range(60):
        if i % 2 == 0:
            pay = struct.pack("<hh4f", i, -i, 1.0, 0.5, 0.25, float(i))
            mid = 0x20
        else:
            pay = struct.pack("<B6sI", 1 | (2 << 1), b"AUTO\x00\x00", 1000 * i)
            mid = 0x21
        frames.append(b"\xAA\x55" + bytes([len(pay), mid]) + pay)
    out = SI.load("link.h", HEADER_H)
    st = P.check(out["structure"])
    assert st["length"] == {"offset": 2, "add": 4} and st["type"] == {"offset": 3}
    assert st["header"] == "AA55"                          # FRAME_SYNC, as written: the bytes on the wire
    att = next(m for m in st["messages"] if m["name"] == "MSG_ATT")
    assert att["id"] == 0x20 and [f["offset"] for f in att["fields"]] == [4, 6, 8] and att["fields"][2]["count"] == 4
    stat = next(m for m in st["messages"] if m["name"] == "MSG_STAT")
    assert stat["id"] == 0x21 and stat["fields"][1]["bits"] == [1, 3] and stat["fields"][2] == {"name": "name", "offset": 5, "type": "ascii", "size": 6}
    r = P.parse([_stream(frames)], st)
    assert r["report"]["messages"] == {"MSG_ATT": 30, "MSG_STAT": 30}
    assert list(r["signals"]["MSG_ATT.q[3]"][1][:3]) == [0.0, 2.0, 4.0]
    assert set(r["signals"]["MSG_STAT.mode"][1]) == {2.0}
    assert r["signals"]["MSG_STAT.uptime_ms"][1][1] == 3000


def test_a_c_struct_without_a_frame_takes_the_one_found():
    cur = {"kind": "binary", "header": "EB90", "length": {"offset": 3, "add": 6}, "type": {"offset": 2},
           "checksum": {"scheme": "crc16ccitt", "from": 2}, "messages": [{"id": 0, "name": "X", "fields": []}]}
    out = SI.load("att.h", "struct ATTITUDE { int16_t roll; int16_t pitch; uint16_t yaw; }; // id: 0xA0", cur)
    st = P.check(out["structure"])
    assert st["header"] == "EB90" and st["checksum"]["scheme"] == "crc16ccitt"
    assert [f["offset"] for f in st["messages"][0]["fields"]] == [4, 6, 8]
    assert any("byte 4" in n for n in out["notes"])
    with pytest.raises(SI.ImportError_, match="not known"):
        SI.from_c("struct A { mytype_t x; };")


def test_an_icd_table_in_any_column_order():
    text = "Message;ID;Byte;Signal;Data type;Factor;Unit;Byte order\n" \
           "NAV;0x10;4;lat;int32;1e-7;deg;LSB\nNAV;0x10;8;lon;int32;1e-7;deg;LSB\nNAV;0x10;12;alt;uint16;0.1;m;MSB\n" \
           "STATUS;0x11;4;volts;uint16;0.01;V;LSB\n"
    st = SI.from_csv(text)
    nav = st["messages"][0]
    assert nav["id"] == 0x10 and nav["fields"][2] == {"name": "alt", "offset": 12, "type": "u16", "scale": 0.1, "unit": "m", "endian": "be"}
    assert st["messages"][1]["name"] == "STATUS"
    with pytest.raises(SI.ImportError_, match="offset"):
        SI.from_csv("message,field,type\nA,x,u8\n")


MAV_XML = """<?xml version="1.0"?>
<mavlink><enums><enum name="MAV_STATE"><entry value="3" name="MAV_STATE_STANDBY"/><entry value="4" name="MAV_STATE_ACTIVE"/></enum></enums>
<messages>
 <message id="0" name="HEARTBEAT">
  <field type="uint8_t" name="type">t</field><field type="uint8_t" name="autopilot">a</field>
  <field type="uint8_t" name="base_mode">b</field><field type="uint32_t" name="custom_mode">c</field>
  <field type="uint8_t" name="system_status" enum="MAV_STATE">s</field><field type="uint8_t_mavlink_version" name="mavlink_version">v</field>
 </message>
 <message id="30" name="ATTITUDE">
  <field type="uint32_t" name="time_boot_ms" units="ms">t</field><field type="float" name="roll" units="rad">r</field>
  <field type="float" name="pitch" units="rad">p</field><field type="float" name="yaw" units="rad">y</field>
  <field type="float" name="rollspeed">a</field><field type="float" name="pitchspeed">b</field><field type="float" name="yawspeed">c</field>
 </message>
</messages></mavlink>"""


def _mav(version, msgid, payload, extra, seq):
    if version == 1:
        body = bytes([len(payload), seq, 1, 1, msgid]) + payload
        head = b"\xFE"
    else:
        payload = payload.rstrip(b"\x00") or payload[:1]        # MAVLink 2 drops the trailing zeros
        body = bytes([len(payload), 0, 0, seq, 1, 1]) + msgid.to_bytes(3, "little") + payload
        head = b"\xFD"
    crc = SI._x25(body + bytes([extra]))
    return head + body + crc.to_bytes(2, "little")


@pytest.mark.parametrize("version", [1, 2])
def test_a_mavlink_definition_frames_checks_and_decodes(version):
    st = SI.from_mavlink(MAV_XML, version)
    assert st["checksum"]["extra"] == {"0": 50, "30": 39}             # MAVLink's own crc_extra for the two
    hb = st["messages"][0]
    assert [f["name"] for f in hb["fields"]][:2] == ["custom_mode", "type"]   # the wire order: largest type first
    assert hb["fields"][-2]["labels"] == {"3": "MAV_STATE_STANDBY", "4": "MAV_STATE_ACTIVE"}
    frames = []
    for i in range(40):
        if i % 2:
            frames.append(_mav(version, 0, struct.pack("<IBBBBB", 0, 2, 3, 0, 4, 3), 50, i))
        else:
            frames.append(_mav(version, 30, struct.pack("<I6f", 100 * i, 0.1, 0.0, 0.0, 0.0, 0.0, 0.0), 39, i))
    bad = bytearray(frames[4])
    bad[-1] ^= 0xFF
    frames[4] = bytes(bad)                                            # one corrupted: counted, left out
    r = P.parse([_stream(frames)], P.check(st))
    assert r["report"]["messages"] == {"HEARTBEAT": 20, "ATTITUDE": 19} and r["report"]["bad"] == 1
    assert set(r["signals"]["HEARTBEAT.system_status"][1]) == {4.0}
    assert set(r["signals"]["ATTITUDE.yawspeed"][1]) == {0.0}         # dropped as trailing zeros in MAVLink 2: 0
    assert abs(r["signals"]["ATTITUDE.roll"][1][0] - 0.1) < 1e-6
