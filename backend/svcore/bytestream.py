"""
MSG1 (owner, 2026-11-19): messages in a byte stream - a serial link, a radio, a bus recorded byte by byte.

"Signals of messages that repeat: header1, header2, sometimes the size or the type, then the details and at the end
sometimes a checksum" - found by itself, every byte counted (CLAUDE.md: no point left out):

  input     one signal holding the stream byte by byte (t, 0..255), or several column signals byte_0..byte_N - one
            message per row, a missing value = no byte - joined row by row into one stream
  header    the 2-byte pair that recurs and frames best (the top pairs by count are tried)
  length    how a frame's length is known - a length byte at offset 2..4 (frame length = byte + a constant, in most
            frames), else the type byte (each type one length), else one fixed length
  type      the byte at offset 2..4 (not the length) with few values (<= 32) that best decides the length
  checksum  the last 1 or 2 bytes: sum8, xor8, -sum8, ~sum8 (over the frame with or without the header), CRC-16
            CCITT-FALSE, CRC-16 Modbus, Fletcher-16 (UBX) - the scheme that matches >= 80 % of the clean frames
  walk      from header to header with the length; a frame that does not end on a header (nor at the end) and fails
            its checksum is a broken frame: the walk resyncs to the next header (counted, its bytes counted as lost)

A link recorded both ways in one signal: the last source is the direction of each byte (a column beside it, e.g.
dir = TX / RX) and `dir` the value whose bytes are decoded - each direction is its own stream.

Everything can be forced (`header`, `length`, `type`, `checksum`). Pure: arrays in, dicts out.
"""
import binascii
import hashlib
import operator
import re
import zlib
from collections import Counter, OrderedDict
from functools import reduce
from typing import Dict, List, Optional, Sequence, Tuple

from svcore.memcache import CACHE as MEMCACHE

import numpy as np

from svcore.offload import offloaded

MAX_TYPES = 32
SCHEMES_1 = ("sum8", "xor8", "negsum8", "notsum8")          # the one-byte sums (fast for every frame at once)
# MS1 (owner, 2026-12-09: "an unknown CRC reads as no checksum"): the common CRCs of the catalogue, each by its
# parameters - width, poly, init, reflected in / out, xorout - and the order of its bytes on the wire. Found by
# themselves like the sums; any other CRC is given by its parameters (a structure's checksum {"scheme": "crc", ...}).
CRC_PRESETS: Dict[str, Tuple[int, int, int, bool, bool, int, str]] = {
    "crc8": (8, 0x07, 0x00, False, False, 0x00, "big"),
    "crc8maxim": (8, 0x31, 0x00, True, True, 0x00, "big"),
    "crc16ccitt": (16, 0x1021, 0xFFFF, False, False, 0x0000, "big"),         # CCITT-FALSE / IBM-3740
    "crc16xmodem": (16, 0x1021, 0x0000, False, False, 0x0000, "big"),
    "crc16kermit": (16, 0x1021, 0x0000, True, True, 0x0000, "little"),
    "crc16x25": (16, 0x1021, 0xFFFF, True, True, 0xFFFF, "little"),
    "crc16modbus": (16, 0x8005, 0xFFFF, True, True, 0x0000, "little"),
    "crc16arc": (16, 0x8005, 0x0000, True, True, 0x0000, "little"),
    "crc32": (32, 0x04C11DB7, 0xFFFFFFFF, True, True, 0xFFFFFFFF, "little"),
    "crc32c": (32, 0x1EDC6F41, 0xFFFFFFFF, True, True, 0xFFFFFFFF, "little"),
}
SCHEMES = SCHEMES_1 + tuple(CRC_PRESETS) + ("fletcher16",)


class StreamError(ValueError):
    """Not a byte stream, or no message framing in it - said so the engineer knows what to try."""


# ------------------------------------------------------------------------------------------------ the stream

def join_stream(signals: Sequence[Tuple[np.ndarray, np.ndarray]]) -> Tuple[np.ndarray, np.ndarray]:
    """One signal -> its bytes; several (one column per byte) -> row by row, a missing value skipped. Returns (t, b)."""
    if not signals:
        raise StreamError("Choose the signal that holds the bytes (or the byte columns, one message per row).")
    if len(signals) == 1:
        t, y = (np.asarray(a, dtype=np.float64) for a in signals[0])
        ok = np.isfinite(y) & np.isfinite(t)
        t, y = t[ok], y[ok]
    else:
        t0 = np.asarray(signals[0][0], dtype=np.float64)
        cols = []
        for t, y in signals:
            t, y = np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)
            if len(t) != len(t0) or not np.array_equal(t, t0):
                y = np.interp(t0, t, y, left=np.nan, right=np.nan) if len(t) > 1 else np.full(len(t0), np.nan)
                # a column on other samples: the nearest is not a byte of this row - only exact times count
                y[~np.isin(t0, t)] = np.nan
            cols.append(y)
        m = np.column_stack(cols)                       # rows x columns, in column order
        ok = np.isfinite(m) & np.isfinite(t0)[:, None]
        y = m[ok]                                       # row-major: row by row, column by column
        t = np.broadcast_to(t0[:, None], m.shape)[ok]
    if len(y) < 8:
        raise StreamError("Too few bytes (%d) to find messages in." % len(y))
    if np.any(np.abs(y - np.round(y)) > 1e-6) or y.min() < 0 or y.max() > 255:
        raise StreamError("Not a byte stream: its values are not whole numbers 0..255 (min %g, max %g)." % (y.min(), y.max()))
    return t, np.round(y).astype(np.uint8)


def _byte_like(y: np.ndarray) -> bool:
    y = np.asarray(y)
    if y.dtype.kind in "fiu" and len(y) >= 32:
        # PF-1: most signals are not bytes - said from their two ends with nothing copied (fmin / fmax pass a NaN
        # by). An infinite end says nothing about the finite values: the full look below.
        lo, hi = float(np.fmin.reduce(y)), float(np.fmax.reduce(y))
        if np.isfinite(lo) and np.isfinite(hi) and (lo < 0 or hi > 255):
            return False
    y = np.asarray(y, dtype=np.float64)
    ok = np.isfinite(y)
    if not ok.all():
        y = y[ok]
    if len(y) < 32 or y.min() < 0 or y.max() > 255:
        return False
    s = y[:: max(1, len(y) // 20000)]
    return bool(np.all(np.abs(s - np.round(s)) < 1e-6) and len(np.unique(s)) >= 8)


def is_byte_like(y: np.ndarray) -> bool:
    """A quick look before trying (the report's scan): whole numbers 0..255 with at least 8 different values.
    PF-1: asked once per array - the answer is kept with it (the shared memory cache, owned by the array as a plot's
    block summaries are: gone when the file is read again or closed), so the report's scan of a big file is its
    names and a few statistics, not a pass over every signal each time it is asked."""
    if not isinstance(y, np.ndarray) or len(y) < 4096:
        return _byte_like(y)
    key = ("bytelike", id(y), len(y))
    hit = MEMCACHE.get(key)
    if hit is None:
        hit = MEMCACHE.put(key, (_byte_like(y),), "bytelike", nbytes=64, owners=(y,))
    return bool(hit[0])


def is_measurement(y: np.ndarray) -> bool:
    """A quantity recorded in whole numbers (a throttle in %, a temperature, a counter) and not bytes: it moves in
    small steps - nine of ten samples within 2 of the one before. Bytes of messages jump. (1.50: an engine's
    Throttle_pct, a ramp 10..100 at every speed, was framed as messages and left out of the report's statistics.)"""
    y = np.asarray(y, dtype=np.float64)
    y = y[np.isfinite(y)]
    if len(y) < 2:
        return False
    return bool(np.mean(np.abs(np.diff(y)) <= 2) >= 0.9)


_BYTE_NAME = re.compile(r"(^|[._ ])(byte|bytes|raw|rx|tx|data|uart|serial|port\d*)([._ \d\[\]]|$)", re.I)


def is_byte_stream(name: str, t: np.ndarray, y: np.ndarray) -> bool:
    """CH13: a signal that carries a byte stream - byte-like, named like bytes or with messages found in it. Its pauses
    and empty cells (another direction's rows) are what it is: the data-quality check does not call them problems."""
    if not is_byte_like(y):
        return False
    if _BYTE_NAME.search(name):
        return True
    if is_measurement(y):
        return False
    try:
        return decode([(np.asarray(t), np.asarray(y))])["count"] >= 20
    except StreamError:
        return False


# ------------------------------------------------------------------------------------------------ checksums

def _crc_table(poly: int, reflected: bool) -> List[int]:
    tab = []
    for i in range(256):
        if reflected:
            c = i
            for _ in range(8):
                c = (c >> 1) ^ poly if c & 1 else c >> 1
        else:
            c = i << 8
            for _ in range(8):
                c = ((c << 1) ^ poly) if c & 0x8000 else c << 1
        tab.append(c & 0xFFFF)
    return tab


_CCITT = _crc_table(0x1021, False)
_MODBUS = _crc_table(0xA001, True)


def crc16_ccitt(data: bytes) -> int:
    # CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) - the standard library's C one (1.40: the scan spent seconds here)
    return binascii.crc_hqx(bytes(data), 0xFFFF)


def crc16_modbus(data: bytes) -> int:
    c = 0xFFFF
    for x in data:
        c = (c >> 8) ^ _MODBUS[(c ^ x) & 0xFF]
    return c


def fletcher16(data: bytes) -> Tuple[int, int]:
    # b sums every running a: byte i counts (n - i) times - the same mod 256, without a Python loop per byte
    n = len(data)
    return sum(data) & 0xFF, sum(map(operator.mul, data, range(n, 0, -1))) & 0xFF


def _reflect(v: int, w: int) -> int:
    return int(format(v, "0%db" % w)[::-1], 2)


_TABLES: Dict[Tuple[int, int, bool], np.ndarray] = {}


def crc_table(width: int, poly: int, refin: bool) -> np.ndarray:
    """The byte table of a CRC of 8, 16 or 32 bits (reflected: the reversed poly, the register shifted right)."""
    key = (width, poly, refin)
    if key not in _TABLES:
        mask, top = (1 << width) - 1, 1 << (width - 1)
        rp = _reflect(poly, width)
        tab = []
        for i in range(256):
            if refin:
                c = i
                for _ in range(8):
                    c = (c >> 1) ^ rp if c & 1 else c >> 1
            else:
                c = i << (width - 8)
                for _ in range(8):
                    c = ((c << 1) ^ poly) & mask if c & top else (c << 1) & mask
            tab.append(c)
        _TABLES[key] = np.array(tab, dtype=np.int64)
    return _TABLES[key]


class Check:
    """One checksum, resolved from a name (`sum8`, `crc16arc`...) or a structure's dict ({"scheme": "crc", "width":
    16, "poly": "0x8005", "init": 0, "refin": true, "refout": true, "xorout": 0, "order": "little"} - numbers as ints
    or hex text): its size in bytes and its value over a body. `order` overrides a preset's byte order."""

    def __init__(self, spec):
        d = spec if isinstance(spec, dict) else {"scheme": spec}
        name = str(d.get("scheme") or "").lower().replace("-", "").replace("_", "").replace("/", "")
        self.name = name
        self.crc: Optional[Tuple[int, int, int, bool, bool, int, str]] = None
        self.extra: Dict[int, int] = {}
        self.id_at, self.id_size = 4, 1
        if name in CRC_PRESETS:
            self.crc = CRC_PRESETS[name]
        elif name == "crc":
            def num(k, dflt=0):
                v = d.get(k, dflt)
                try:
                    return int(v, 0) if isinstance(v, str) else int(v)
                except (TypeError, ValueError):
                    raise StreamError("The CRC's %s must be a number (e.g. 0x1021), not \"%s\"." % (k, v))
            w = num("width", 16)
            if w not in (8, 16, 32):
                raise StreamError("A CRC is 8, 16 or 32 bits wide (got %s)." % w)
            m = (1 << w) - 1
            self.crc = (w, num("poly", 0x1021) & m, num("init") & m, bool(d.get("refin", False)),
                        bool(d.get("refout", d.get("refin", False))), num("xorout") & m, "big")
        elif name == "mavlink":                           # MS5: MAVLink's CRC - over the frame and its message's crc_extra
            self.crc = (16, 0x1021, 0xFFFF, True, True, 0, "little")
            self.extra = {int(k): int(v) for k, v in (d.get("extra") or {}).items()}
            self.id_at, self.id_size = int(d.get("idAt", 4)), int(d.get("idSize", 1))
        elif name not in SCHEMES_1 and name != "fletcher16":
            raise StreamError("Unknown checksum \"%s\": use one of %s, crc (by its parameters) or none."
                              % (d.get("scheme"), ", ".join(SCHEMES)))
        if self.crc and d.get("order") in ("big", "little"):
            self.crc = self.crc[:6] + (str(d["order"]),)
        self.size = self.crc[0] // 8 if self.crc else 1 if name in SCHEMES_1 else 2

    def value(self, body: bytes) -> bytes:
        """The checksum's bytes as they sit at the frame's end."""
        n = self.name
        if n == "fletcher16":
            a, b = fletcher16(body)
            return bytes((a, b))
        if n in SCHEMES_1:
            if n == "xor8":
                return bytes((reduce(operator.xor, body, 0),))
            sm = sum(body)
            return bytes(((sm if n == "sum8" else -sm if n == "negsum8" else ~sm) & 0xFF,))
        p = self.crc
        assert p is not None                              # neither a sum nor Fletcher: a CRC
        if n == "mavlink":
            mid = int.from_bytes(bytes(body[self.id_at:self.id_at + self.id_size]), "little")
            if mid not in self.extra:                     # a message it has no definition for: cannot be checked
                return b""
            return crc_value(bytes(body) + bytes((self.extra[mid],)), p).to_bytes(2, "little")
        w, poly, init, refin, refout, xo, order = p
        if n == "crc16ccitt" or (w, poly, init, refin, refout, xo) == (16, 0x1021, 0, False, False, 0):
            c = binascii.crc_hqx(bytes(body), init)                     # the C ones where there is one
        elif (w, poly, init, refin, refout, xo) == (32, 0x04C11DB7, 0xFFFFFFFF, True, True, 0xFFFFFFFF):
            c = zlib.crc32(bytes(body))
        else:
            c = crc_value(body, p)
        return c.to_bytes(w // 8, "big" if order == "big" else "little")


def crc_value(body: bytes, p: Tuple[int, int, int, bool, bool, int, str]) -> int:
    w, poly, init, refin, refout, xo, _o = p
    tab = crc_table(w, poly, refin).tolist()
    mask = (1 << w) - 1
    if refin:
        c = _reflect(init, w)
        for x in body:
            c = (c >> 8) ^ tab[(c ^ x) & 0xFF]
    else:
        sh = w - 8
        c = init
        for x in body:
            c = ((c << 8) & mask) ^ tab[((c >> sh) ^ x) & 0xFF]
    if refin != refout:
        c = _reflect(c, w)
    return (c ^ xo) & mask


def ck_len(scheme) -> int:
    """How many bytes a checksum (a name or a structure's dict) takes at the frame's end; 0 for none."""
    return Check(scheme).size if scheme else 0


def checksum_ok(frame: bytes, scheme, skip: int, to: Optional[int] = None) -> bool:
    """Does the frame's tail hold `scheme` over frame[skip:to] (to: the end of the bytes covered, counted from the
    frame's start; None: up to the checksum)? `scheme` a name or a structure's dict (a CRC by its parameters).
    (CRC-16 CCITT big-endian, Modbus little-endian, Fletcher-16 as UBX: ck_a then ck_b.)"""
    ck = scheme if isinstance(scheme, Check) else Check(scheme)
    k = ck.size
    if len(frame) < skip + k + 1:
        return False
    end = len(frame) - k if to is None else min(int(to), len(frame) - k)
    if end <= skip:
        return False
    return ck.value(frame[skip:end]) == bytes(frame[len(frame) - k:])


# ------------------------------------------------------------------------------------------------ framing

def parse_options(params: Dict) -> Dict:
    """`header AA55`, `length 2`, `type 3`, `checksum sum8` (from a report's options or the op's params)."""
    out: Dict = {}
    h = params.get("header")
    if h not in (None, ""):
        s = re.sub(r"[^0-9a-fA-F]", "", str(h).replace("0x", ""))
        if len(s) != 4:
            raise StreamError("A header is two bytes in hex, e.g. AA55 (got \"%s\")." % h)
        out["header"] = (int(s[:2], 16), int(s[2:], 16))
    for k in ("length", "type"):
        v = params.get(k)
        if v not in (None, ""):
            if str(v).lower() in ("none", "no", "-1"):
                out[k] = -1
            else:
                out[k] = int(float(v))
    c = params.get("checksum")
    if c not in (None, ""):
        c = str(c).lower().replace("-", "").replace("_", "")
        if c not in SCHEMES and c not in ("none", "no"):
            raise StreamError("Unknown checksum \"%s\": use one of %s or none." % (params.get("checksum"), ", ".join(SCHEMES)))
        out["checksum"] = None if c in ("none", "no") else c
    return out


def _starts(b: np.ndarray, h: Tuple[int, int]) -> np.ndarray:
    """Every place the header pair starts (overlaps of a repeated byte, AA AA AA, kept apart)."""
    p = np.flatnonzero((b[:-1] == h[0]) & (b[1:] == h[1]))
    if h[0] == h[1] and len(p) > 1:
        keep = [int(p[0])]
        for x in p[1:]:
            if x >= keep[-1] + 2:
                keep.append(int(x))
        p = np.asarray(keep)
    return p


PAUSE_TRUST = 0.5


def pauses(t: np.ndarray) -> Optional[np.ndarray]:
    """MSG6 (owner, 2026-11-22: "the footer was found as the header too - maybe by the time: a footer ends a
    message"): which bytes come right after a pause - the line quiet for longer than between a message's own bytes
    (4 x the usual step; bytes stamped in packets: any step at all). A header opens a burst, a footer closes one: the
    bytes alone cannot tell them apart in a recording that starts inside a message. None: the stream has no pauses
    to go by (sent back to back, or stamped at a steady rate)."""
    t = np.asarray(t, dtype=np.float64)
    if len(t) < 16:
        return None
    dt = np.diff(t)
    med = float(np.median(dt))
    if not np.isfinite(med) or med < 0:
        return None
    g = np.zeros(len(t), dtype=bool)
    g[0] = True
    g[1:] = dt > (4 * med if med > 0 else 0)
    k = int(g[1:].sum())
    return g if 4 <= k <= len(t) // 3 else None       # a pause every 3 bytes or fewer: no bursts to speak of


def by_time(g: Optional[np.ndarray], at: np.ndarray, k: int) -> Optional[Tuple[float, float]]:
    """How often a pattern of k bytes at `at` comes right after a pause (a start) and right before one (an end)."""
    if g is None or not len(at):
        return None
    after = float(np.mean(g[at]))
    nxt = at + k
    before = float(np.mean(g[nxt[nxt < len(g)]])) if np.any(nxt < len(g)) else 0.0
    return after, before


def _mode(a: np.ndarray) -> Tuple[int, float]:
    if not len(a):
        return 0, 0.0
    v, c = np.unique(a, return_counts=True)
    i = int(np.argmax(c))
    return int(v[i]), float(c[i]) / len(a)


def _frame_rule(b: np.ndarray, P: np.ndarray, force: Dict) -> Optional[Dict]:
    """How long the frames are, from the gaps between headers that sit close together (most frames back to back)."""
    if len(P) < 4:
        return None
    d = np.diff(P)
    near = d <= max(8, 3 * int(np.median(d)))           # the gaps around a dropout / junk do not vote
    Pn, dn = P[:-1][near], d[near]
    if len(dn) < 3:
        return None
    best: Optional[Dict] = None
    lo = force.get("length")
    offs = [lo] if lo is not None and lo >= 0 else ([] if lo == -1 else [2, 3, 4])
    for o in offs:
        # MS3: a length of one byte, or of two in either order (a 2-byte one only when it fits clearly better: the low
        # byte of a short frame's 2-byte length reads as one byte just as well)
        for size, en in ((1, "le"), (2, "le"), (2, "be")):
            ok = Pn + o + size - 1 < len(b)
            if ok.sum() < 3:
                continue
            v = _lenval(b, Pn[ok] + o, size, en)
            c, f = _mode(dn[ok] - v)
            # a length byte counts the payload (or the frame): the frame is it plus the header / checksum, never less
            if not 2 <= c <= 16 and c != 0:
                continue
            # frames all of one length: any constant byte "fits" - the length byte is the first that fits (nearly) as well
            if f >= 0.7 and (best is None or f > best["fit"] + 0.02):
                best = {"how": "length", "off": o, "add": c, "fit": f, **({"size": 2, "endian": en} if size == 2 else {})}
    if best and best["fit"] >= 0.9:
        return best
    to = force.get("type")
    for o in ([to] if to is not None and to >= 0 else [2, 3, 4]):
        ok = Pn + o < len(b)
        v = b[Pn[ok] + o].astype(int)
        vals = np.unique(v)
        if len(vals) < 2 or len(vals) > MAX_TYPES:
            continue
        lens = {int(x): _mode(dn[ok][v == x])[0] for x in vals}
        if len(set(lens.values())) == 1:                  # MSG9: one length for every value - a fixed length, said below
            continue
        lut = np.full(256, -1, dtype=np.int64)          # each type value's length, looked up for every gap at once
        for x, L in lens.items():
            lut[x & 0xFF] = L
        f = float(np.mean(dn[ok] == lut[v & 0xFF]))
        if f >= 0.7 and (best is None or f > best["fit"] + 0.05):
            best = {"how": "type", "off": o, "lens": lens, "fit": f}
    L, f = _mode(dn)
    if L >= 3 and f >= 0.7 and (best is None or f > best["fit"] + 0.05):
        best = {"how": "fixed", "len": L, "fit": f}
    return best


def _lenval(b: np.ndarray, at: np.ndarray, size: int = 1, endian: str = "le") -> np.ndarray:
    """MS3: a length field of 1-4 bytes at each position, LSB (le) or MSB (be) first."""
    at = np.asarray(at, dtype=np.int64)
    v = np.zeros(len(at), dtype=np.int64)
    for k in range(size):
        byte = b[at + k].astype(np.int64)
        v += byte << (8 * (k if endian == "le" else size - 1 - k))
    return v


def _len_at(b: np.ndarray, p: int, rule: Dict) -> int:
    if rule["how"] == "fixed":
        return int(rule["len"])
    size = int(rule.get("size", 1)) if rule["how"] == "length" else 1
    if p + rule["off"] + size - 1 >= len(b):
        return -1
    if rule["how"] == "length":
        return int(_lenval(b, np.asarray([p + rule["off"]]), size, rule.get("endian", "le"))[0]) + int(rule["add"])
    return int(rule["lens"].get(int(b[p + rule["off"]]), -1))


def _lens_at(b: np.ndarray, P: np.ndarray, rule: Dict) -> np.ndarray:
    """_len_at for every header position at once (-1: no length there)."""
    n = len(b)
    if rule["how"] == "fixed":
        return np.full(len(P), int(rule["len"]), dtype=np.int64)
    at = P + int(rule["off"])
    if rule["how"] == "length" and int(rule.get("size", 1)) > 1:      # MS3: a 2-4 byte length
        size = int(rule["size"])
        inside = at + size - 1 < n
        v = _lenval(b, np.where(inside, at, 0), size, rule.get("endian", "le")) if n else np.zeros(len(P), dtype=np.int64)
        return np.where(inside, v + int(rule["add"]), -1)
    inside = at < n
    v = np.where(inside, b[np.minimum(at, n - 1)].astype(np.int64), -1) if n else np.full(len(P), -1, dtype=np.int64)
    if rule["how"] == "length":
        return np.where(inside, v + int(rule["add"]), -1)
    lut = np.full(256, -1, dtype=np.int64)
    for k, L in rule["lens"].items():
        if 0 <= int(k) < 256:
            lut[int(k)] = int(L)
    return np.where(inside, lut[np.clip(v, 0, 255)], -1)


def _walk(b: np.ndarray, P: np.ndarray, rule: Dict, h: Tuple[int, int], check: Optional[Tuple[str, int]], maxlen: int):
    """From header to header. Returns the frames [(start, length, ok)], the resyncs (where each broken frame
    started, a byte index), bytes outside frames."""
    n = len(b)
    raw = b.tobytes()
    frames: List[Tuple[int, int, Optional[bool]]] = []
    resyncs: List[int] = []
    outside = 0
    # 1.40: each header's frame length and whether the next header follows it, for all headers at once - the walk
    # below only decides which of them chain (it was a Python loop doing all of it, seconds on a long stream)
    P = np.asarray(P, dtype=np.int64)
    Ls = _lens_at(b, P, rule)
    ends = P + Ls
    good = (Ls >= 3) & (Ls <= maxlen) & (ends <= n)
    e0 = np.minimum(ends, max(n - 1, 0))
    e1 = np.minimum(ends + 1, max(n - 1, 0))
    nxt = (ends + 1 < n) & (b[e0] == h[0]) & (b[e1] == h[1]) if n else np.zeros(len(P), dtype=bool)
    onh = (ends == n) | nxt | (ends + 1 == n)
    Pl, Ll, gl, ol = P.tolist(), Ls.tolist(), good.tolist(), onh.tolist()
    okl: Optional[List[bool]] = None
    if check and check[0] in SCHEMES_1 and len(P):         # every frame's one-byte checksum at once
        cs, cx = _sums(b)
        okl = _one_byte_ok(b, cs, cx, P, np.where(good, Ls, 0), check[0], check[1]).tolist()
    m = len(Pl)
    j, i = 0, 0                                         # j: the next header index at or after i
    while True:
        while j < m and Pl[j] < i:
            j += 1
        if j >= m:
            outside += n - i
            break
        p = Pl[j]
        outside += p - i
        if gl[j]:
            L = Ll[j]
            ok = (okl[j] if okl is not None else checksum_ok(raw[p:p + L], check[0], check[1])) if check else None
            if ol[j] or ok:
                frames.append((p, L, ok))
                i = p + L
                continue
        resyncs.append(p)                               # a broken frame: its bytes up to the next header are lost
        i = p + 1
        outside += 1
    return frames, resyncs, outside


def _find_checksum(raw: bytes, frames: Sequence[Tuple[int, int]], rule: Dict) -> Optional[Tuple[str, int, float]]:
    """The checksum that matches most of the (clean) frames, >= 80 %; skip = 0 (with the header) or 2 (without)."""
    if len(frames) < 4:
        return None
    sample = frames[:: max(1, len(frames) // 400)]
    best = None
    # the one-byte sums for every frame at once (cumulative sum / xor), the same test as checksum_ok (1.40)
    u = np.frombuffer(raw, dtype=np.uint8)
    cs, cx = _sums(u)
    ps = np.array([p for p, _L in sample], dtype=np.int64)
    ls = np.array([L for _p, L in sample], dtype=np.int64)
    for scheme in SCHEMES:
        ck = Check(scheme)
        for skip in (2, 0):
            if scheme in SCHEMES_1:
                f = float(np.mean(_one_byte_ok(u, cs, cx, ps, ls, scheme, skip)))
            elif scheme in ("crc16ccitt", "crc16xmodem", "crc32") or not len(ls) or int(ls.max()) > 64:
                f = float(np.mean([checksum_ok(raw[p:p + L], ck, skip) for p, L in sample]))   # C-fast frame by frame
            else:
                f = float(np.mean(_batch_check(u, ps, ls, ck, skip)))      # no C one: the frames side by side
            if f >= 0.8 and (best is None or f > best[2] + 1e-9):
                best = (scheme, skip, f)
    return best


def _one_byte_ok(u: np.ndarray, cs: np.ndarray, cx: np.ndarray, ps: np.ndarray, ls: np.ndarray, scheme: str,
                 skip: int) -> np.ndarray:
    """checksum_ok for a one-byte scheme on many frames at once, from the stream's cumulative sum / xor (1.40)."""
    end = ps + ls - 1                                    # the tail byte; the body is [p + skip, end)
    fits = ls >= skip + 2
    e, a0 = np.where(fits, end, 0), np.where(fits, ps + skip, 0)
    tail = u[np.clip(e, 0, max(len(u) - 1, 0))].astype(np.int64) if len(u) else np.zeros(len(ps), dtype=np.int64)
    if scheme == "xor8":
        v = (cx[e] ^ cx[a0]).astype(np.int64)
    else:
        body = cs[e] - cs[a0]
        v = body if scheme == "sum8" else -body if scheme == "negsum8" else ~body
    return fits & ((v & 0xFF) == tail)


def _sums(u: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    cs = np.r_[0, np.cumsum(u, dtype=np.int64)]
    cx = np.r_[0, np.bitwise_xor.accumulate(u)] if len(u) else np.zeros(1, dtype=np.uint8)
    return cs, cx


def _batch_check(u: np.ndarray, ps: np.ndarray, ls: np.ndarray, ck: Check, skip: int) -> np.ndarray:
    """checksum_ok for a CRC or Fletcher-16 on many frames at once (each frame's bytes walked side by side) - 1.40;
    MS1: any CRC of the catalogue by its table."""
    k = ck.size
    a0, e = ps + skip, ps + ls - k                       # the body [a0, e), the k tail bytes from e
    fits = ls >= skip + k + 1
    n = int((e - a0).max()) if len(ps) else 0
    top = len(u) - 1
    if ck.crc:
        w, poly, init, refin, refout, xo, order = ck.crc
        tab, mask = crc_table(w, poly, refin), (1 << w) - 1
        c = np.full(len(ps), _reflect(init, w) if refin else init, dtype=np.int64)
    fa = np.zeros(len(ps), dtype=np.int64)
    fb = np.zeros(len(ps), dtype=np.int64)
    for j in range(max(0, n)):
        idx = a0 + j
        on = idx < e
        x = u[np.clip(idx, 0, top)].astype(np.int64)
        if ck.crc:
            nc = (c >> 8) ^ tab[(c ^ x) & 0xFF] if refin else ((c << 8) & mask) ^ tab[((c >> (w - 8)) ^ x) & 0xFF]
            c = np.where(on, nc, c)
        else:
            fa = np.where(on, (fa + x) & 0xFF, fa)
            fb = np.where(on, (fb + fa) & 0xFF, fb)
    tail = [u[np.clip(e + i, 0, top)].astype(np.int64) for i in range(k)]
    if not ck.crc:
        return fits & (tail[0] == fa) & (tail[1] == fb)
    if refin != refout:
        c = np.array([_reflect(int(v), w) for v in c], dtype=np.int64)
    c = (c ^ xo) & mask
    ok = fits.copy()
    for i in range(k):
        sh = 8 * (k - 1 - i) if order == "big" else 8 * i
        ok &= tail[i] == ((c >> sh) & 0xFF)
    return ok


def _type_off(b: np.ndarray, frames, rule: Dict, force: Dict) -> Optional[int]:
    """The type byte: offset 2..4, not the length byte, few values (<= 32), best deciding the length; with one
    length for all, the offset with the most values (still few). None: no type byte."""
    if force.get("type") is not None:
        return None if force["type"] < 0 else int(force["type"])
    if rule["how"] == "type":
        return int(rule["off"])
    st = np.array([p for p, _L, _ok in frames])
    ln = np.array([L for _p, L, _ok in frames])
    if len(st) < 3:
        return None
    best, score = None, (-1.0, 0)
    for o in range(int(rule.get("first", 2)), 5):
        if rule["how"] == "length" and rule["off"] <= o < rule["off"] + int(rule.get("size", 1)):
            continue
        if np.any(ln <= o + 1):                        # inside the frame and before its checksum
            continue
        v = b[st + o].astype(int)
        vals = np.unique(v)
        if len(vals) < 2 or len(vals) > MAX_TYPES:
            continue
        lens = {int(x): _mode(ln[v == x])[0] for x in vals}
        f = float(np.mean(ln == np.array([lens[int(x)] for x in v])))
        # MSG9: all one length, nothing ties the byte to a kind of message - a type byte is then one whose kinds
        # take turns (it changes often), not the high byte of a slow value or a counter (it seldom changes)
        if len(np.unique(ln)) == 1 and int(np.count_nonzero(np.diff(v))) < max(3, 0.1 * len(v)):
            continue
        if (f, -len(vals)) > score and f >= 0.9:
            best, score = o, (f, -len(vals))
    return best


_CACHE: "OrderedDict[str, Dict]" = OrderedDict()


def one_direction(signals: Sequence[Tuple[np.ndarray, np.ndarray]], value) -> List[Tuple[np.ndarray, np.ndarray]]:
    """The bytes whose direction (the last source, on the same samples) is `value`."""
    if len(signals) < 2:
        raise StreamError("A direction needs two signals: the bytes and the direction of each byte.")
    (td, yd) = (np.asarray(a, dtype=np.float64) for a in signals[-1])
    out = []
    for t, y in signals[:-1]:
        t, y = np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)
        if len(td) == len(t) and np.array_equal(td, t):
            d = yd
        else:                                           # the direction column's value at each byte's time (held)
            i = np.clip(np.searchsorted(td, t, "right") - 1, 0, len(td) - 1)
            d = yd[i]
        keep = np.isclose(d, float(value))
        if not keep.any():
            raise StreamError("No byte has the direction %s." % value)
        out.append((t[keep], y[keep]))
    return out


DIRECTION_MOST = 32          # MSG5: a direction column has 2..32 values (a node address, a port, a code per side)


def direction_values(yd: np.ndarray) -> Tuple[List[float], List[int], int]:
    """MSG5 (owner, 2026-11-22: "any column with several values, the user says which is TX and which RX"): the
    column's values with how many samples each has - empty when it has fewer than 2 or more than DIRECTION_MOST;
    and how many different values it has."""
    y = np.asarray(yd, dtype=np.float64)
    v, n = np.unique(y[np.isfinite(y)], return_counts=True)
    if not 2 <= len(v) <= DIRECTION_MOST:
        return [], [], int(len(v))
    return [float(x) for x in v], [int(c) for c in n], int(len(v))


def directions(yd: np.ndarray) -> List[float]:
    """The values of a direction column worth splitting on (2..4 of them)."""
    v = np.unique(np.asarray(yd, dtype=np.float64)[np.isfinite(yd)])
    return [float(x) for x in v] if 2 <= len(v) <= 4 else []


def decode(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Optional[Dict] = None) -> Dict:
    """The messages in a byte stream and what characterises them. Raises StreamError when there are none."""
    params = params or {}
    if params.get("dir") not in (None, ""):
        signals = one_direction(signals, params["dir"])
    t, b = join_stream(signals)
    key = hashlib.sha1(b.tobytes() + t.tobytes() + repr(sorted((k, str(v)) for k, v in params.items()
                                                             if k in ("header", "length", "type", "checksum", "dir", "stuffing"))).encode()).hexdigest()
    if key in _CACHE:
        _CACHE.move_to_end(key)
        return _CACHE[key]
    out = _decode(t, b, params)                         # 1.40: in a worker process (svcore/offload.py)
    _CACHE[key] = out
    while len(_CACHE) > 32:                           # 1.40: the Messages page, the report and a session reopening share it
        _CACHE.popitem(last=False)
    return out


@offloaded
def _decode(t: np.ndarray, b: np.ndarray, params: Dict) -> Dict:
    from svcore import stuffing as SF
    force = parse_options(params)
    kind = str(params.get("stuffing") or "").lower()
    if kind in SF.KINDS:
        return _decode_packets(t, b, kind, force)
    if kind in ("", "auto") and "header" not in force:     # MS2: a stuffed link has no header - its delimiters frame it
        k = SF.found(b)
        if k:
            try:
                return _decode_packets(t, b, k, force)
            except StreamError:
                pass
    return _decode_headers(t, b, force)


def _decode_packets(t: np.ndarray, b: np.ndarray, kind: str, force: Dict) -> Dict:
    """MS2: the messages of a stuffed link - each packet between delimiters, its escapes undone (svcore/stuffing.py);
    a packet whose stuffing is broken is a broken message (counted). The rest as for a framed stream: a common header
    (shown when the packets start alike), the type byte, the checksum found over the packets."""
    from svcore import stuffing as SF
    n = len(b)
    t2, u, (st, ln, broken) = SF.unstuff(t, b, kind)
    if len(st) < 2:
        raise StreamError("No %s packets in the stream (fewer than 2 between its delimiters)." % kind.upper())
    raw = u.tobytes()
    pairs = [(int(p), int(L)) for p, L in zip(st, ln)]
    hd = Counter(raw[p:p + 2] for p, L in pairs if L >= 2).most_common(1)
    head = hd[0][0] if hd and hd[0][1] >= 0.9 * len(pairs) else b""
    rule = {"how": "packets", "kind": kind, "fit": 1.0, "first": len(head)}   # the type byte after the header, if any
    if "checksum" in force:
        cs = force["checksum"]
        check = None
        if cs:
            f2 = np.mean([checksum_ok(raw[p:p + L], cs, 2) for p, L in pairs[:400]])
            f0 = np.mean([checksum_ok(raw[p:p + L], cs, 0) for p, L in pairs[:400]])
            check = (cs, 2 if f2 > f0 else 0)
    else:
        found = _find_checksum(raw, [(p, L) for p, L, bad in zip(st.tolist(), ln.tolist(), broken.tolist()) if not bad] or pairs, rule)
        check = (found[0], found[1]) if found else None
    ck = Check(check[0]) if check else None
    skip = check[1] if check else 0
    okl: List[bool] = [not bad and (ck is None or checksum_ok(raw[p:p + L], ck, skip))
                       for (p, L), bad in zip(pairs, broken.tolist())]
    ok = np.asarray(okl, dtype=np.bool_)
    frames = [(p, L, bool(o)) for (p, L), o in zip(pairs, ok)]
    toff = _type_off(u, frames, rule, force)
    ty = u[np.minimum(st + toff, len(u) - 1)].astype(np.int64) if toff is not None else np.zeros(len(st), dtype=np.int64)
    tm = t2[st]
    out = {"bytes": n, "header": " ".join("%02X" % x for x in head), "framing": _rule_text(rule), "rule": rule,
           "stuffing": kind, "byTime": None, "typeOffset": toff,
           "checksum": None if not check else {"scheme": check[0], "over": "without the header" if check[1] else "with the header"},
           "messages": {"t": tm, "type": ty, "len": ln, "ok": ok, "start": st, "end": t2[np.minimum(st + ln - 1, len(t2) - 1)]},
           "count": int(len(st)), "errors": int((~ok).sum()), "resyncs": int(broken.sum()), "outside": 0,
           "broken": tm[broken], "inFrames": int(ln.sum()), "raw": u, "ckLen": ck_len(check[0]) if check else 0}
    out.update(characterise(tm, ty, ln, ok, bool(check) or bool(broken.any()), t2[np.minimum(st + ln - 1, len(t2) - 1)]))
    return out


def _decode_headers(t: np.ndarray, b: np.ndarray, force: Dict) -> Dict:
    n = len(b)
    raw = b.tobytes()
    if "header" in force:
        cands = [force["header"]]
    else:
        code = b[:-1].astype(np.int64) * 256 + b[1:]
        cnt = np.bincount(code, minlength=65536)
        top = np.argsort(cnt)[::-1][:20]
        cands = [(int(c) >> 8, int(c) & 0xFF) for c in top if cnt[c] >= 4]
    best = None
    g = pauses(t) if "header" not in force else None
    for h in cands:
        P = _starts(b, h)
        rule = _frame_rule(b, P, force)
        if not rule:
            continue
        maxlen = (1024 if int(rule.get("size", 1)) == 1 else 65535 + 16) if rule["how"] == "length" else 4 * int(max(rule.get("lens", {}).values() or [rule.get("len", 8)]))
        frames, _r, _o = _walk(b, P, rule, h, None, maxlen)
        covered = sum(L for _p, L, _ok in frames)
        # the pair that frames most of the stream; on a tie (the same frames shifted by a byte) the one whose frames
        # carry a checksum - the true start
        sc = covered / n * rule["fit"]
        if sc >= 0.3:
            cs = _find_checksum(raw, [(p, L) for p, L, _ok in frames], rule)
            sc *= 1 + (cs[2] if cs else 0)
            # MSG6: the time - a header comes right after a pause, a footer right before one
            # only when most of the pattern's places sit at a pause: bytes stamped per chunk (a link recorded to a
            # .svraw) have pauses at arbitrary bytes, a few per cent of any pattern, which is noise, not framing
            bt = by_time(g, P, 2)
            if bt and max(bt) >= PAUSE_TRUST:
                sc *= max(0.2, 1 + bt[0] - bt[1])
        if best is None or sc > best[0] + 1e-9:
            best = (sc, h, P, rule, maxlen)
    if best is None or best[0] < 0.3:
        raise StreamError("No repeating messages found: no 2-byte header frames the stream (give one: header AA55).")
    _sc, h, P, rule, maxlen = best
    first, _r, _o = _walk(b, P, rule, h, None, maxlen)
    if "checksum" in force:
        cs = force["checksum"]
        check = None
        if cs:
            fs = [(p, L) for p, L, _ok in first]
            f1 = np.mean([checksum_ok(raw[p:p + L], cs, 2) for p, L in fs[:400]]) if fs else 0
            f0 = np.mean([checksum_ok(raw[p:p + L], cs, 0) for p, L in fs[:400]]) if fs else 0
            check = (cs, 2 if f1 >= f0 else 0)
    else:
        found = _find_checksum(raw, [(p, L) for p, L, _ok in first], rule)
        check = (found[0], found[1]) if found else None
    frames, resyncs, outside = _walk(b, P, rule, h, check, maxlen)
    if not frames:
        raise StreamError("No complete message in the stream.")
    toff = _type_off(b, frames, rule, force)
    st = np.array([p for p, _L, _ok in frames], dtype=np.int64)
    ln = np.array([L for _p, L, _ok in frames], dtype=np.int64)
    ok = np.array([True if v is None else v for _p, _L, v in frames], dtype=bool)
    ty = b[st + toff].astype(np.int64) if toff is not None else np.zeros(len(st), dtype=np.int64)
    tm = t[st]
    bt = by_time(g, P, 2)
    out = {"bytes": n, "header": "%02X %02X" % h, "framing": _rule_text(rule), "rule": rule,
           "byTime": None if not bt else {"after": round(bt[0], 3), "before": round(bt[1], 3)},
           "typeOffset": toff, "checksum": None if not check else {"scheme": check[0], "over": "without the header" if check[1] else "with the header"},
           "messages": {"t": tm, "type": ty, "len": ln, "ok": ok, "start": st, "end": t[np.minimum(st + ln - 1, len(t) - 1)]},
           "count": int(len(st)), "errors": int((~ok).sum()) if check else 0, "resyncs": len(resyncs), "outside": int(outside),
           "broken": t[np.asarray(resyncs, dtype=np.int64)] if resyncs else np.zeros(0),       # CH2: when each frame broke
           "inFrames": int(ln.sum()), "raw": b,
           "ckLen": ck_len(check[0]) if check else 0}
    out.update(characterise(tm, ty, ln, ok, bool(check), t[np.minimum(st + ln - 1, len(t) - 1)]))
    return out


def _rule_text(rule: Dict) -> str:
    if rule["how"] == "length":
        if int(rule.get("size", 1)) > 1:
            return "length of %d bytes at offset %d, %s first (frame = it %s %d)" % (rule["size"], rule["off"], "LSB" if rule.get("endian", "le") == "le" else "MSB",
                                                                                   "+" if rule["add"] >= 0 else "−", abs(rule["add"]))
        return "length byte at offset %d (frame = byte %s %d)" % (rule["off"], "+" if rule["add"] >= 0 else "−", abs(rule["add"]))
    if rule["how"] == "type":
        return "each type has its own length (type byte at offset %d)" % rule["off"]
    if rule["how"] == "packets":
        return {"slip": "SLIP packets (C0 between them, DB escapes undone)", "hdlc": "HDLC frames (7E between them, 7D escapes undone)",
                "cobs": "COBS packets (00 between them, decoded)"}[rule["kind"]]
    return "fixed length %d bytes" % rule["len"]


def characterise(tm: np.ndarray, ty: np.ndarray, ln: np.ndarray, ok: np.ndarray, checked: bool,
                 te: Optional[np.ndarray] = None) -> Dict:
    """Per type: count, share, lengths, rate, period and jitter, first / last, checksum errors; the order (the
    repeating sequence, else the commonest transitions); the largest gaps between messages."""
    n = len(tm)
    types: List[Dict] = []
    for v in np.unique(ty):
        m = ty == v
        tt = tm[m]
        d = np.diff(tt)
        span = float(tt[-1] - tt[0]) if len(tt) > 1 else 0.0
        types.append({"type": int(v), "count": int(m.sum()), "share": float(m.sum()) / n,
                      "lengths": sorted(int(x) for x in np.unique(ln[m])),
                      "rate": (len(tt) - 1) / span if span > 0 else None,
                      "period": float(np.median(d)) if len(d) else None, "jitter": float(np.std(d)) if len(d) > 1 else None,
                      "maxInterval": float(d.max()) if len(d) else None,
                      "first": float(tt[0]), "last": float(tt[-1]), "errors": int((~ok[m]).sum()) if checked else 0,
                      # MT1: how long a whole message took on the line (its first byte to its last), median and longest
                      **({"duration": float(np.round(np.median(te[m] - tt), 9)), "maxDuration": float(np.round(np.max(te[m] - tt), 9))}
                         if te is not None else {}),
                      # MS-T: what the intervals show - one rate, two, bursts, irregular - and the gaps that are losses
                      "shape": timing_shape(d, (te[m] - tt) if te is not None else None)})
    types.sort(key=lambda x: -int(x["count"]))
    order: Dict = {"period": None, "sequence": [], "fit": None, "transitions": []}
    if len(np.unique(ty)) > 1 and n >= 4:
        for p in range(1, min(400, n // 2) + 1):
            f = float(np.mean(ty[p:] == ty[:-p]))
            if f >= 0.9:
                order.update(period=p, sequence=[int(x) for x in ty[:p]], fit=f)
                break
        tr = Counter(zip(ty[:-1].tolist(), ty[1:].tolist()))
        order["transitions"] = [{"from": int(a), "to": int(c), "count": int(k)} for (a, c), k in tr.most_common(8)]
    gaps = []
    if n > 2:
        d = np.diff(tm)
        med = float(np.median(d))
        for i in np.argsort(d)[::-1][:5]:
            if med > 0 and d[i] > 5 * med:
                gaps.append({"from": float(tm[i]), "to": float(tm[i + 1]), "dt": float(d[i])})
        gaps.sort(key=lambda g: g["from"])
    return {"types": types, "order": order, "gaps": gaps,
            "duration": float(tm[-1] - tm[0]) if n > 1 else 0.0}


def timing_shape(d: np.ndarray, dur: Optional[np.ndarray] = None) -> Dict:
    """MS-T (owner, 2026-12-09: "let the user recognise structures of the time between packets and of a packet, with
    histograms"): what the intervals of one message type show, in words the panel and the histograms carry.

    The intervals are grouped where their sorted values jump by more than x1.5 (on a log scale: the histogram's
    separate humps). One hump: one rate (its period, its jitter as 1.48 x the median deviation); two with the short one
    most of them: bursts (how many messages a burst, spaced how, every how long); two otherwise: two rates; more:
    irregular. Small humps (< 5 % of the intervals) at whole multiples of the period are gaps where messages were lost
    - counted, with how many messages they miss. `dur`: each message's own duration on the line (first byte to last)."""
    d = np.asarray(d, dtype=np.float64)
    d = d[np.isfinite(d) & (d > 0)]
    out: Dict = {"n": int(len(d))}
    if dur is not None and len(dur):
        out["duration"] = float(np.median(dur))
        out["maxDuration"] = float(np.max(dur))
    if len(d) < 8:
        out["kind"] = "few"
        return out
    x = np.sort(d)
    cut = np.flatnonzero(x[1:] > 1.5 * x[:-1]) + 1
    groups = np.split(x, cut)
    big = [g for g in groups if len(g) >= 0.05 * len(d)]
    small = [g for g in groups if len(g) < 0.05 * len(d)]
    modes = [{"at": float(np.median(g)), "share": round(len(g) / len(d), 3),
              "jitter": float(1.4826 * np.median(np.abs(g - np.median(g))))} for g in big]
    for m in modes:                                             # a clock's rounding is not jitter (1e-15 s on 0.1 s)
        if m["jitter"] < 1e-6 * m["at"]:
            m["jitter"] = 0.0
    out["modes"] = modes
    out["longest"] = float(x[-1])
    main = max(big, key=len) if big else x
    period = float(np.median(main))
    if len(big) == 1 and modes[0]["jitter"] <= 0.25 * period:
        out.update(kind="one", period=period, jitter=modes[0]["jitter"])
    elif len(big) == 1:                                         # one wide hump: sent when something happens, no rate
        out.update(kind="irregular", period=period)
    elif len(big) == 2:
        a, b = sorted(modes, key=lambda m: m["at"])
        # bursts: the short intervals come in runs, each ended by a long one (they alternate in time); two rates: each
        # holds for a while (a 50 Hz part, then a 10 Hz part) - few changes between them
        long_ = d > np.sqrt(a["at"] * b["at"])
        changes = int(np.count_nonzero(long_[1:] != long_[:-1]))
        if a["share"] >= 0.5 and b["at"] >= 3 * a["at"] and changes >= 1.5 * min(long_.sum(), (~long_).sum()):
            size = 1.0 + a["share"] / max(b["share"], 1e-9)
            out.update(kind="bursts", period=b["at"], burst={"size": round(size, 1), "inside": a["at"], "every": b["at"] + (size - 1) * a["at"]},
                       jitter=b["jitter"])
            period = b["at"]
        else:
            out.update(kind="two", period=period, jitter=max(modes, key=lambda m: m["share"])["jitter"])
    else:
        out.update(kind="irregular", period=period)
    # the gaps: intervals of the small humps at a whole multiple (>= 2) of the period - messages missing there
    gaps, missing = 0, 0
    if out["kind"] in ("one", "bursts"):
        for g in small:
            r = g / period
            k = np.round(r)
            hit = (k >= 2) & (np.abs(r - k) <= 0.15 * k)
            gaps += int(hit.sum())
            missing += int((k[hit] - 1).sum())
    out["lost"] = {"gaps": gaps, "messages": missing}
    return out


# ------------------------------------------------------------------------------------------------ as signals

WHATS = ("type", "length", "ok", "interval", "count", "latency", "anomalies")


def messages_signal(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Dict) -> Tuple[np.ndarray, np.ndarray]:
    """The derived operation `messages`: one quantity at the messages' times (their first byte's).
    type / length / ok (1 = checksum good) / interval (s since the last message of the same type) / count (so far)."""
    what = params.get("what", "type")
    if what not in WHATS:
        raise StreamError("Unknown message quantity \"%s\": use one of %s." % (what, ", ".join(WHATS)))
    if what == "latency":
        return latency_signal(signals, params)
    if what == "anomalies":
        return anomalies_signal(signals, params)
    r = decode(signals, params)
    m = r["messages"]
    t = np.asarray(m["t"], dtype=np.float64)
    if what == "type":
        y = m["type"].astype(np.float64)
    elif what == "length":
        y = m["len"].astype(np.float64)
    elif what == "ok":
        y = m["ok"].astype(np.float64)
    elif what == "count":
        y = np.arange(1, len(t) + 1, dtype=np.float64)
    else:
        y = np.full(len(t), np.nan)
        for v in np.unique(m["type"]):
            idx = np.flatnonzero(m["type"] == v)
            y[idx[1:]] = np.diff(t[idx])
    return t, y


def link_sides(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Dict) -> Tuple[Dict, Dict]:
    """The two directions of a link: one signal + its direction column (params dir = TX's code, rxdir = RX's), or two
    signals, TX then RX (params link)."""
    keep = {k: params[k] for k in ("header", "checksum") if params.get(k)}
    if params.get("rxdir") not in (None, ""):
        return decode(signals, {**keep, "dir": params["dir"]}), decode(signals, {**keep, "dir": params["rxdir"]})
    if len(signals) != 2:
        raise StreamError("A reply's latency needs both directions: the TX and the RX signal, or the bytes and their direction.")
    return decode([signals[0]], keep), decode([signals[1]], keep)


REPLY_WITHIN = 0.5      # s: a reply this long after its request is paired with it, unless the stream says otherwise


def reply_within(*params: Optional[Dict]) -> float:
    """REV B1: how long a request waits for its reply - the stream definition's `reply` (s; the longer of a link's
    two), else REPLY_WITHIN. A value that is not a positive number is ignored."""
    vals = []
    for p in params:
        try:
            v = float((p or {}).get("reply") or 0)
        except (TypeError, ValueError):
            continue
        if 0 < v < 3600:
            vals.append(v)
    return max(vals) if vals else REPLY_WITHIN


def latency_signal(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Dict) -> Tuple[np.ndarray, np.ndarray]:
    """Each answered request's reply latency (s), at the request's time - every pair type in one signal."""
    a, b = link_sides(signals, params)
    e = exchange(a, b, timeout=reply_within(params))
    t = np.array([x for p_ in e["pairs"] for x in p_["t"]], dtype=np.float64)
    y = np.array([x for p_ in e["pairs"] for x in p_["lat"]], dtype=np.float64)
    if not len(t):
        raise StreamError("No message here answers another (no request / reply pairs found between the two directions).")
    o = np.argsort(t, kind="stable")
    return t[o], y[o]


def anomalies_signal(signals: Sequence[Tuple[np.ndarray, np.ndarray]], params: Dict) -> Tuple[np.ndarray, np.ndarray]:
    """CH3: the channel's anomalies so far (svcore/channel.py) - both directions when the params say so (link /
    rxdir, as the latency), else the one stream."""
    from svcore.channel import anomalies, count_signal
    if params.get("link") or params.get("rxdir") not in (None, ""):
        a, b = link_sides(signals, params)
        sides = [("TX", a), ("RX", b)]
    else:
        sides = [("TX", decode(signals, params))]
    return count_signal(anomalies(sides))


def messages_name(n: List[str], p: Dict) -> str:
    src = n[0] if len(n) == 1 else "%s…%s" % (n[0], n[-1]) if n else "?"
    return "%s(%s)" % ({"type": "msg_type", "length": "msg_len", "ok": "msg_ok", "interval": "msg_interval",
                        "count": "msg_count", "latency": "reply_latency", "anomalies": "anomalies"}.get(str(p.get("what")), "messages"), src)


# ------------------------------------------------------------------------------------------------ both ways

def _payload(r: Dict, i: int) -> np.ndarray:
    """Message i's bytes after the header and its length / type bytes, before the checksum."""
    m = r["messages"]
    st, L = int(m["start"][i]), int(m["len"][i])
    first = 2 + sum(1 for o in (r["rule"].get("off") if r["rule"]["how"] == "length" else None, r["typeOffset"]) if o is not None)
    return r["raw"][st + first: st + L - r["ckLen"]]


def _echo(ra: Dict, ia: np.ndarray, rb: Dict, ib: np.ndarray) -> Optional[Tuple[int, int, float]]:
    """A byte of the request echoed in its reply (a sequence number, an id): (offset in the request's payload,
    offset in the reply's, share of the pairs it holds for) when >= 80 %."""
    if len(ia) < 2:
        return None
    pa = [_payload(ra, int(i)) for i in ia]
    pb = [_payload(rb, int(j)) for j in ib]
    na, nb = min(len(x) for x in pa), min(len(x) for x in pb)
    best = None
    for j in range(min(na, 8)):
        # an id / a sequence number takes many values - a byte that hardly moves (the high byte of a slow value,
        # a constant) matches by itself
        if len({int(x[j]) for x in pa}) < min(16, max(1, len(pa) // 2)):
            continue
        for k in range(min(nb, 8)):
            f = float(np.mean([x[j] == y[k] for x, y in zip(pa, pb)]))
            if f >= 0.8 and (best is None or f > best[2]):
                best = (j, k, f)
    return best


@offloaded
def exchange(ra: Dict, rb: Dict, names: Tuple[str, str] = ("TX", "RX"), timeout: float = 0.5) -> Dict:
    """Two directions of one link: which message answers which (owner, 2026-11-19: "a handshake, answers, reply
    packets"), how fast, what went unanswered, retries; the handshake and where it repeats.

    A reply type y (in the other direction) answers a request type x when the messages of x are mostly (>= 50 %)
    followed by a y within `timeout`, about as many (0.5..1.5 per request), and either a byte of the request comes
    back in the reply (a sequence number / id, >= 80 %) - then each request is paired with the reply that echoes it -
    or x is rare (<= 10 messages, a handshake's) and always answered. Streaming types (sent on their own clock) have
    no reply."""
    sides = [(ra, rb, names[0], names[1]), (rb, ra, names[1], names[0])]
    pairs: List[Dict] = []
    for A, B, na, nb in sides:
        # a type that answers in one direction is not a request in the other (and the reverse)
        replies = {(p_["to"], p_["reply"]) for p_ in pairs}
        requests = {(p_["from"], p_["request"]) for p_ in pairs}
        ta, tb = A["messages"]["t"], B["messages"]["t"]
        tya, tyb = A["messages"]["type"], B["messages"]["type"]
        if A["typeOffset"] is None or B["typeOffset"] is None:
            continue
        used_y: set = set()
        for x in sorted(np.unique(tya).tolist(), key=lambda v: int((tya == v).sum())):
            if (na, x) in replies:
                continue
            ia = np.flatnonzero(tya == x)
            best = None
            for y in np.unique(tyb).tolist():
                if y in used_y or (nb, y) in requests:
                    continue
                iy = np.flatnonzero(tyb == y)
                ratio = len(iy) / len(ia)
                if not 0.5 <= ratio <= 1.5:
                    continue
                k = np.searchsorted(tb[iy], ta[ia], "right")
                has = k < len(iy)
                lat = np.full(len(ia), np.inf)
                lat[has] = tb[iy[k[has]]] - ta[ia][has]
                got = lat <= timeout
                frac = float(got.mean())
                if frac < 0.5:
                    continue
                echo = _echo(A, ia[got], B, iy[k[got]])
                rare = len(ia) <= 10 and frac == 1.0
                if not echo and not rare:
                    continue
                score = (round(echo[2], 2) if echo else 0, frac, -float(np.median(lat[got])))
                if best is None or score > best[0]:
                    best = (score, y, echo)
            if best:
                used_y.add(best[1])
                pairs.append(_pair(A, B, na, nb, int(x), int(best[1]), best[2], timeout))
    out: Dict = {"pairs": pairs, "timeout": timeout}
    out.update(_sessions(ra, rb, names, pairs))
    return out


def _pair(A: Dict, B: Dict, na: str, nb: str, x: int, y: int, echo, timeout: float) -> Dict:
    ta, tb = A["messages"]["t"], B["messages"]["t"]
    ia = np.flatnonzero(A["messages"]["type"] == x)
    iy = np.flatnonzero(B["messages"]["type"] == y)
    ida = [int(_payload(A, int(i))[echo[0]]) if echo else None for i in ia]
    idy = [int(_payload(B, int(j))[echo[1]]) if echo else None for j in iy]
    taken = np.zeros(len(iy), dtype=bool)
    lat: List[float] = []
    at: List[float] = []
    unanswered: List[float] = []
    retries: List[float] = []
    waiting: Dict = {}                                   # id -> time of the last request still unanswered
    retried: List[float] = []
    for n, i in enumerate(ia):
        t = float(ta[i])
        key = ida[n] if echo else None
        if echo and key in waiting and t - waiting[key] <= 2 * timeout:
            retries.append(t)
            retried.append(waiting.pop(key))
        # the same request sent again before an answer came: the answer is the later copy's
        again = echo and any(ida[m] == key and float(ta[ia[m]]) - t <= timeout for m in range(n + 1, min(n + 4, len(ia))))
        k0 = int(np.searchsorted(tb[iy], t, "right"))
        hit = None
        for k in range(k0, len(iy)):
            if tb[iy[k]] - t > timeout:
                break
            if not taken[k] and (not echo or idy[k] == key):
                hit = k
                break
        if hit is not None and again:
            nxt = min(float(ta[ia[m]]) for m in range(n + 1, min(n + 4, len(ia))) if ida[m] == key)
            if tb[iy[hit]] > nxt:
                hit = None
        if hit is None:
            unanswered.append(t)
            if echo:
                waiting[key] = t
            continue
        taken[hit] = True
        waiting.pop(key, None)
        lat.append(float(tb[iy[hit]]) - t)
        at.append(t)
    la = np.asarray(lat)
    return {"from": na, "to": nb, "request": x, "reply": y, "requests": int(len(ia)), "replies": int(len(la)),
            "how": ("id" if echo else "next"), "echo": None if not echo else {"request": echo[0], "reply": echo[1]},
            "unanswered": [u for u in unanswered if u not in retried], "retried": retried, "retries": retries,
            "orphans": [float(tb[iy[k]]) for k in range(len(iy)) if not taken[k]],
            "latency": None if not len(la) else {"mean": float(la.mean()), "p95": float(np.percentile(la, 95)),
                                                 "max": float(la.max()), "tmax": at[int(np.argmax(la))], "min": float(la.min())},
            "t": at, "lat": lat}


def _sessions(ra: Dict, rb: Dict, names: Tuple[str, str], pairs: List[Dict]) -> Dict:
    """The handshake: the rare messages of both directions (<= 10 each, not the steady traffic) in time order,
    grouped where they come close together; the first group opens the link, a later one is a reconnect."""
    ev = []
    for r, nm in ((ra, names[0]), (rb, names[1])):
        if r["typeOffset"] is None:
            continue
        for x in r["types"]:
            if x["count"] <= 10:
                m = r["messages"]["type"] == x["type"]
                ev += [(float(t), nm, int(x["type"])) for t in r["messages"]["t"][m]]
    ev.sort()
    groups: List[List] = []
    for e in ev:
        if groups and e[0] - groups[-1][-1][0] <= 1.0:
            groups[-1].append(e)
        else:
            groups.append([e])
    groups = [g for g in groups if len(g) >= 2]
    return {"handshake": [{"t": g[0][0], "steps": [{"dir": d, "type": ty, "t": t} for t, d, ty in g]} for g in groups]}

