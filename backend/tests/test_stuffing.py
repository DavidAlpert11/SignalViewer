"""MS2 (owner, 2026-12-09): byte stuffing undone before framing - SLIP, HDLC (7E / 7D), COBS - found by itself, the
messages read from the bytes as sent, a broken packet counted, never a false find on bytes that are not stuffed."""
import numpy as np
import pytest

from svcore import bytestream as bs
from svcore import protocol as P
from svcore import stuffing as SF


def slip(p):
    return bytes(sum(([0xDB, 0xDC] if x == 0xC0 else [0xDB, 0xDD] if x == 0xDB else [x] for x in p), [])) + b"\xc0"


def hdlc(p):
    return b"\x7e" + bytes(sum(([0x7D, x ^ 0x20] if x in (0x7E, 0x7D) else [x] for x in p), []))


def cobs(p):
    out, blk = bytearray(), bytearray()
    for x in p:
        if x == 0:
            out.append(len(blk) + 1)
            out += blk
            blk = bytearray()
        else:
            blk.append(x)
            if len(blk) == 254:
                out.append(255)
                out += blk
                blk = bytearray()
    out.append(len(blk) + 1)
    out += blk
    return bytes(out) + b"\x00"


ENC = {"slip": slip, "hdlc": hdlc, "cobs": cobs}


def bodies(n=150, seed=4):
    rng = np.random.default_rng(seed)
    ck = bs.Check("crc16x25")
    out = []
    for i in range(n):
        # every byte the stuffing must hide: its delimiters and escapes, inside the values
        b = bytes([1 + i % 3, 0xC0, 0xDB, 0x7E, 0x7D, 0x00, i % 256]) + bytes(rng.integers(0, 256, 5, dtype=np.uint8))
        out.append(b + ck.value(b))
    return out


@pytest.mark.parametrize("kind", SF.KINDS)
def test_the_bytes_as_sent_and_every_packet(kind):
    ps = bodies()
    raw = np.frombuffer(b"".join(ENC[kind](p) for p in ps), dtype=np.uint8)
    t, u, (st, L, bad) = SF.unstuff(np.arange(len(raw)) * 1e-3, raw, kind)
    assert [u[s:s + n].tobytes() for s, n in zip(st, L)] == ps
    assert not bad.any() and np.all(np.diff(t) >= 0)
    assert SF.found(raw) == kind


@pytest.mark.parametrize("kind", SF.KINDS)
def test_found_by_itself_decoded_and_a_broken_packet_counted(kind):
    ps = bodies()
    enc = [ENC[kind](p) for p in ps]
    e = bytearray(enc[10])                    # an escape with nothing valid after it / a COBS chain past its 00
    if kind == "slip":
        e[-2:-1] = b"\xdb"
        e[-3] = 0xDB
    elif kind == "hdlc":
        e += b"\x7d"
    else:
        e[0] = 0xFE
    enc[10] = bytes(e)
    raw = np.frombuffer(b"".join(enc), dtype=np.uint8)
    r = bs.decode([(np.arange(len(raw)) * 1e-3, raw.astype(float))])
    assert r["stuffing"] == kind and r["rule"]["how"] == "packets"
    assert r["checksum"]["scheme"] == "crc16x25" and r["typeOffset"] == 0
    assert r["count"] >= 149 and r["errors"] >= 1 and r["errors"] <= 2      # the broken one counted, not dropped


def test_a_structure_with_stuffing_reads_the_fields_from_the_bytes_as_sent():
    ps = bodies()
    raw = np.frombuffer(b"".join(hdlc(p) for p in ps), dtype=np.uint8).astype(float)
    t = np.arange(len(raw)) * 1e-3
    proto = P.suggest([(t, raw)])
    assert proto["stuffing"] == "hdlc" and proto["header"] == "" and not proto.get("length")
    proto["messages"][0]["fields"] = [{"name": "flag", "offset": 3, "type": "u8"}, {"name": "esc", "offset": 4, "type": "u8"},
                                      {"name": "n", "offset": 6, "type": "u8"}]
    out = P.parse([(t, raw)], proto)
    assert np.all(out["signals"]["MSG_01.flag"][1] == 0x7E) and np.all(out["signals"]["MSG_01.esc"][1] == 0x7D)
    assert out["report"]["frames"] == 150 and out["report"]["bad"] == 0
    with pytest.raises(P.ProtocolError, match="stuffing"):
        P.check({**proto, "stuffing": "kiss"})
    with pytest.raises(P.ProtocolError, match="header"):
        P.check({**proto, "stuffing": None})


def test_not_found_on_bytes_that_are_not_stuffed():
    rng = np.random.default_rng(0)
    for _ in range(5):
        assert SF.found(rng.integers(0, 256, 20000).astype(np.uint8)) is None
    assert SF.found(np.tile(np.array([0, 3, 6, 10], dtype=np.uint8), 150)) is None          # a few states cycling
    assert SF.found((np.arange(5000) // 7 % 256).astype(np.uint8)) is None                  # a quantity in small steps
    # a framed link (header AA 55) is read by its header, as before
    fr = b"".join(b"\xaa\x55\x08" + bytes([i % 3, 0, 0xC0, 0x7E]) + bytes([0]) for i in range(200))
    b = np.frombuffer(fr, dtype=np.uint8)
    r = bs.decode([(np.arange(len(b)) * 1e-3, b.astype(float))])
    assert not r.get("stuffing") and r["header"] == "AA 55"


def test_the_report_says_a_stuffed_link():
    from app.reportparts_messages import structure
    from app.reportparts_base import S
    ps = bodies()
    raw = np.frombuffer(b"".join(cobs(p) for p in ps), dtype=np.uint8)
    r = bs.decode([(np.arange(len(raw)) * 1e-3, raw.astype(float))])
    rows = structure(r, S["en"])
    assert "COBS" in rows[0][2] and any("crc16x25" in x[2] for x in rows)
