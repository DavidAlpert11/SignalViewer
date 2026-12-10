"""MS5 (owner, 2026-12-09: "definitions imported: a C struct, an ICD as CSV, MAVLink XML"): a message structure read
from the definition an engineer already has, instead of typed again field by field.

    C header (.h / .hpp / .c)   every `struct` (typedef or not; packed: no padding) is a message - its fields in order,
                                their offsets summed; `uint8_t x : 3` bit fields share their byte; `char name[16]` is text,
                                `float q[4]` an array; the id from a `#define <NAME>_ID 0x20` / an enum constant named
                                like it, or a `// id: 0x20` comment on the struct. A struct named like a header
                                (`*header*`, `*hdr*`) is the frame's head: its `sync` / `magic`, `length` / `len`, `id` /
                                `type` fields frame the messages, and the other structs start after it.
    ICD table (.csv)            one row per field: message, id, field, offset (byte), type, scale, add (offset / bias),
                                unit, order (le / be, LSB / MSB) - the headers in any case or order; ids in hex or decimal.
    MAVLink XML (.xml)          <message id name><field type name enum> - in MAVLink's wire order (largest type first,
                                the <extensions/> after), `char[16]` text, `float[4]` arrays, <enums> as labels; the
                                frame (v1 FE, or v2 FD with its 3-byte id and the trailing zeros it drops) and its CRC with
                                each message's crc_extra, checked like any checksum.

What a definition does not say (most C headers and ICD tables say nothing of the frame) is taken from the structure the
app found or the user has (`merge`): its header, length, type and checksum, the fields moved to after its payload's
start. Nothing is guessed silently: `notes` says what was assumed."""
import csv
import io
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple


C_TYPES = {"uint8_t": "u8", "int8_t": "i8", "uint16_t": "u16", "int16_t": "i16", "uint32_t": "u32", "int32_t": "i32",
           "uint64_t": "u64", "int64_t": "i64", "float": "f32", "double": "f64", "char": "u8", "signed char": "i8",
           "unsigned char": "u8", "bool": "u8", "_Bool": "u8", "short": "i16", "unsigned short": "u16", "int": "i32",
           "unsigned int": "u32", "unsigned": "u32", "long long": "i64", "unsigned long long": "u64",
           "float32_t": "f32", "float64_t": "f64", "uint24_t": "u24", "int24_t": "i24", "u8": "u8", "s8": "i8",
           "u16": "u16", "s16": "i16", "u32": "u32", "s32": "i32", "uint8": "u8", "int8": "i8", "uint16": "u16",
           "int16": "i16", "uint32": "u32", "int32": "i32", "BYTE": "u8", "WORD": "u16", "DWORD": "u32"}
SIZES = {"u8": 1, "i8": 1, "u16": 2, "i16": 2, "u24": 3, "i24": 3, "u32": 4, "i32": 4, "u64": 8, "i64": 8, "f32": 4, "f64": 8}
MAV_TYPES = {"uint8_t": "u8", "int8_t": "i8", "char": "u8", "uint16_t": "u16", "int16_t": "i16", "uint32_t": "u32",
             "int32_t": "i32", "uint64_t": "u64", "int64_t": "i64", "float": "f32", "double": "f64", "uint8_t_mavlink_version": "u8"}


class ImportError_(ValueError):
    """A definition that cannot be read - said with where."""


# ------------------------------------------------------------------------------------------------ C

def _num(s: str) -> Optional[int]:
    s = s.strip().rstrip("uUlL")
    try:
        return int(s, 0)
    except ValueError:
        return None


def _strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def from_c(text: str) -> Dict[str, Any]:
    """Every struct of a C header as a message (see the module's text)."""
    ids: Dict[str, int] = {}
    for m in re.finditer(r"#\s*define\s+(\w+)\s+(\(?\s*0[xX][0-9a-fA-F]+|\(?\s*\d+)", text):
        v = _num(m.group(2).strip("( "))
        if v is not None:
            ids[m.group(1)] = v
    commented: Dict[int, int] = {}                        # "// id: 0x20" just before / on a struct's line -> its id
    for m in re.finditer(r"(?:message\s+)?id\s*[:=]\s*(0[xX][0-9a-fA-F]+|\d+)", text, flags=re.I):
        commented[text.count("\n", 0, m.start())] = int(m.group(1), 0)
    clean = _strip_comments(text)
    for m in re.finditer(r"enum\s*\w*\s*\{([^}]*)\}", clean):
        nxt = 0
        for item in m.group(1).split(","):
            if not item.strip():
                continue
            k, _eq, vtxt = item.partition("=")
            val = _num(vtxt) if vtxt.strip() else nxt
            if val is not None:
                ids[k.strip()] = val
                nxt = val + 1
    structs: List[Tuple[str, str, int]] = []
    pat = re.compile(r"(typedef\s+)?struct\s*(?:__attribute__\s*\(\(.*?\)\)\s*)?(\w*)\s*\{([^{}]*)\}\s*(?:__attribute__\s*\(\(.*?\)\)\s*)?(\w*)\s*;", re.S)
    for m in pat.finditer(clean):
        name = m.group(4) or m.group(2)
        if name:
            structs.append((name, m.group(3), clean.count("\n", 0, m.start())))
    if not structs:
        raise ImportError_("No struct in this file: a message is written as struct NAME { uint8_t a; int16_t b; ... };")
    notes: List[str] = []
    msgs: List[Dict[str, Any]] = []
    head: Optional[Dict[str, Any]] = None
    for name, body, line in structs:
        fields, size = _c_fields(name, body, {s[0]: s for s in structs})
        if re.search(r"header|hdr", name, re.I) and head is None:
            head = {"name": name, "fields": fields, "size": size}
            continue
        mid = next((v for k, v in ids.items() if k.upper() in (name.upper() + "_ID", "MSG_" + name.upper(), "ID_" + name.upper(),
                                                                  name.upper() + "_MSG_ID", "MSG_ID_" + name.upper())), None)
        if mid is None:
            mid = next((commented[x] for x in (line, line - 1, line - 2) if x in commented), None)
        if mid is None:
            mid = len(msgs)
            notes.append("%s: no id found (#define %s_ID ...) - numbered %d" % (name, name.upper(), mid))
        msgs.append({"id": mid, "name": name, "fields": fields})
    out: Dict[str, Any] = {"kind": "binary", "name": "C header", "messages": msgs, "packed": True}
    if head:
        _frame_from_head(out, head, notes)
        sync = next(((k, v) for k, v in ids.items() if re.search(r"SYNC|MAGIC|PREAMBLE|START_?BYTE|HEADER_?(BYTES?|WORD)?$", k, re.I)), None)
        sf = next((f for f in head["fields"] if re.fullmatch(r"sync\w*|magic\w*|preamble|stx|start\w*", f["name"], re.I)), None)
        if sync and sf:                                   # the sync word's value, as written: the bytes on the wire
            n = SIZES.get(sf["type"], 1)
            out["header"] = "%0*X" % (2 * n, sync[1])
            notes.append("the header %s is %s (as written: the bytes on the wire, first byte first)" % (out["header"], sync[0]))
    out["notes"] = notes
    return out


def _c_fields(owner: str, body: str, structs: Dict[str, Tuple[str, str, int]]) -> Tuple[List[Dict[str, Any]], int]:
    fields: List[Dict[str, Any]] = []
    at = 0
    bitpos: Optional[Tuple[int, int, int]] = None          # (the byte the bit fields sit in, bits used, its size)
    for decl in body.split(";"):
        decl = " ".join(decl.replace("const ", "").replace("volatile ", "").split())
        if not decl:
            continue
        m = re.match(r"^(.+?)\s+(\w+)\s*(\[\s*(\w+)\s*\])?\s*(:\s*(\d+))?$", decl)
        if not m:
            raise ImportError_("%s: cannot read \"%s\" (a field is TYPE NAME, TYPE NAME[N] or TYPE NAME : BITS)." % (owner, decl))
        ctype, fname, n_txt, bits = m.group(1).replace("struct ", "").strip(), m.group(2), m.group(4), m.group(6)
        ty = C_TYPES.get(ctype)
        if ty is None and ctype in structs:               # a struct inside: its fields, named outer.inner, in place
            inner, isize = _c_fields(ctype, structs[ctype][1], structs)
            for g in inner:
                fields.append({**g, "name": "%s.%s" % (fname, g["name"]), "offset": g["offset"] + at})
            at += isize
            bitpos = None
            continue
        if ty is None:
            raise ImportError_("%s.%s: the type \"%s\" is not known (use uint8_t, int16_t, float... or a struct of the file)." % (owner, fname, ctype))
        size = SIZES[ty]
        if bits:                                          # a bit field: packed into the same unit while it fits
            nb = int(bits)
            if bitpos is None or bitpos[1] + nb > bitpos[2] * 8:
                bitpos = (at, 0, size)
                at += size
            fields.append({"name": fname, "offset": bitpos[0], "type": ty, "bits": [bitpos[1], nb]})
            bitpos = (bitpos[0], bitpos[1] + nb, bitpos[2])
            continue
        bitpos = None
        f: Dict[str, Any] = {"name": fname, "offset": at, "type": ty}
        if n_txt:
            n = _num(n_txt)
            if n is None:
                raise ImportError_("%s.%s: the array's length \"%s\" is not a number." % (owner, fname, n_txt))
            if ctype == "char":
                f = {"name": fname, "offset": at, "type": "ascii", "size": n}
            else:
                f["count"] = n
            at += size * n
        else:
            at += size
        fields.append(f)
    return fields, at


def _frame_from_head(out: Dict[str, Any], head: Dict[str, Any], notes: List[str]) -> None:
    """A header struct frames the messages: its sync word's constant is not in the struct - only where it sits; its
    length and id fields, the payload after it."""
    by = {f["name"].lower(): f for f in head["fields"]}
    pick = lambda *ks: next((by[k] for k in by for w in ks if re.fullmatch(w, k)), None)
    ln = pick(r"len(gth)?", r"size", r"payload_?len(gth)?", r"msg_?len")
    ty = pick(r"(msg_?)?id", r"(msg_?)?type", r"message_?id", r"cmd")
    if ln:
        out["length"] = {"offset": ln["offset"], "add": head["size"], **({"size": SIZES[ln["type"]], "endian": "le"} if SIZES[ln["type"]] > 1 else {})}
        notes.append("%s.%s counts the payload: frame = %s + it (a checksum after it: add its size)" % (head["name"], ln["name"], head["size"]))
    if ty:
        out["type"] = {"offset": ty["offset"], **({"size": SIZES[ty["type"]], "endian": "le"} if SIZES[ty["type"]] > 1 else {})}
    for m in out["messages"]:
        for f in m["fields"]:
            f["offset"] += head["size"]
    out["payload"] = head["size"]


# ------------------------------------------------------------------------------------------------ CSV

_COLS = {"message": r"message|msg|packet|name_?of_?message|message_?name",
         "id": r"id|msg_?id|message_?id|packet_?id|type|code",
         "field": r"field|signal|parameter|name|field_?name|variable",
         "offset": r"offset|byte|start_?byte|start|pos(ition)?|byte_?offset",
         "type": r"type|data_?type|format|kind",
         "scale": r"scale|factor|lsb|resolution|gain",
         "add": r"add|bias|offset_?value|value_?offset|zero",
         "unit": r"unit|units",
         "order": r"order|endian|byte_?order|endianness",
         "count": r"count|length|repeat|array"}


def from_csv(text: str) -> Dict[str, Any]:
    """An ICD table, a field a row (see the module's text)."""
    sample = text[:4096]
    try:
        dialect: Any = csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if len(rows) < 2:
        raise ImportError_("The table has no rows: a header line (message, id, field, offset, type, scale, unit) and a row per field.")
    head = [re.sub(r"[^a-z_]", "", c.strip().lower().replace(" ", "_")) for c in rows[0]]
    col: Dict[str, int] = {}
    for key, pat in _COLS.items():                        # the first header that matches each, never one column twice
        for i, h in enumerate(head):
            if i not in col.values() and re.fullmatch(pat, h):
                col[key] = i
                break
    if "message" in col and "field" not in col:           # "name" went to the message: a field column is needed
        raise ImportError_("The table needs a field (or signal / name) column beside the message's.")
    for need in ("field", "offset", "type"):
        if need not in col:
            raise ImportError_("The table has no %s column (its first line: %s)." % (need, ", ".join(rows[0])))
    msgs: Dict[str, Dict[str, Any]] = {}
    for k, r in enumerate(rows[1:], start=2):
        cell = lambda key: r[col[key]].strip() if key in col and col[key] < len(r) else ""
        mname = cell("message") or "MSG"
        mid_txt = cell("id")
        m = msgs.setdefault(mname, {"id": _num(mid_txt) if mid_txt else len(msgs), "name": mname, "fields": []})
        ty_txt = cell("type").lower().replace(" ", "")
        ty = C_TYPES.get(ty_txt) or (ty_txt if ty_txt in SIZES or ty_txt == "ascii" else None) \
            or {"uint8": "u8", "byte": "u8", "char": "u8", "float": "f32", "single": "f32", "double": "f64", "real32": "f32",
                "real64": "f64", "ushort": "u16", "short": "i16", "uint": "u32", "int": "i32", "ulong": "u32", "long": "i32"}.get(ty_txt)
        if ty is None and re.fullmatch(r"(u|i|s|uint|int)\d+", ty_txt):
            bits_ = int(re.sub(r"\D", "", ty_txt))
            ty = ("u" if ty_txt.startswith("u") else "i") + str(bits_ if bits_ > 8 or ty_txt.startswith(("uint", "int")) else bits_)
            ty = {"u1": "u8", "i1": "i8", "u2": "u16", "i2": "i16", "u4": "u32", "i4": "i32"}.get(ty, ty)
        if ty not in SIZES and ty != "ascii":
            raise ImportError_("Line %d: the type \"%s\" is not known (u8, i16, u32, f32, uint16, float, double...)." % (k, cell("type")))
        off = _num(cell("offset"))
        if off is None:
            raise ImportError_("Line %d: the offset \"%s\" is not a number." % (k, cell("offset")))
        f: Dict[str, Any] = {"name": cell("field") or "f%d" % len(m["fields"]), "offset": off, "type": ty}
        for key in ("scale", "add"):
            v = cell(key)
            if v:
                try:
                    f[key] = float(v)
                except ValueError:
                    raise ImportError_("Line %d: the %s \"%s\" is not a number." % (k, key, v)) from None
        if cell("unit"):
            f["unit"] = cell("unit")
        o = cell("order").lower()
        if o:
            f["endian"] = "be" if o.startswith(("b", "msb", "motorola", "network")) else "le"
        n = _num(cell("count")) if cell("count") else None
        if n and n > 1:
            if ty == "ascii":
                f["size"] = n
            else:
                f["count"] = n
        elif ty == "ascii":
            f["size"] = 8
        m["fields"].append(f)
    return {"kind": "binary", "name": "ICD table", "messages": list(msgs.values()), "notes": []}


# ------------------------------------------------------------------------------------------------ MAVLink

def _x25(s: bytes, crc: int = 0xFFFF) -> int:
    for b in s:
        t = b ^ (crc & 0xFF)
        t = (t ^ (t << 4)) & 0xFF
        crc = ((crc >> 8) ^ (t << 8) ^ (t << 3) ^ (t >> 4)) & 0xFFFF
    return crc


def from_mavlink(text: str, version: int = 2) -> Dict[str, Any]:
    """A MAVLink message definition (common.xml and the like) - see the module's text. `version` 1: FE frames, a 1-byte
    id; 2: FD frames, a 3-byte id, the payload's trailing zeros dropped on the wire."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ImportError_("Not valid XML: %s." % e) from None
    enums: Dict[str, Dict[str, str]] = {}
    for en in root.iter("enum"):
        vals: Dict[str, str] = {}
        nxt = 0
        for ent in en.findall("entry"):
            ev = _num(ent.get("value", "")) if ent.get("value") is not None else nxt
            if ev is not None:
                vals[str(ev)] = str(ent.get("name"))
                nxt = ev + 1
        enums[str(en.get("name"))] = vals
    msgs: List[Dict[str, Any]] = []
    extra: Dict[str, int] = {}
    for m in root.iter("message"):
        mid, name = _num(m.get("id", "")), str(m.get("name"))
        if mid is None or (version == 1 and mid > 255):
            continue
        base: List[ET.Element] = []
        ext: List[ET.Element] = []
        into = base
        for el in m:
            if el.tag == "extensions":
                into = ext
            elif el.tag == "field":
                into.append(el)
        parsed = []
        for el in base + ext:
            t = str(el.get("type"))
            mm = re.match(r"^(\w+?)(?:_mavlink_version)?(?:\[(\d+)\])?$", t)
            if not mm or mm.group(1) not in MAV_TYPES:
                raise ImportError_("%s.%s: the type \"%s\" is not a MAVLink type." % (name, el.get("name"), t))
            parsed.append((el, mm.group(1), int(mm.group(2)) if mm.group(2) else None))
        n_base = len(base)
        # the wire order: the base fields by type size, largest first (a stable sort); the extensions after, as written
        order = sorted(parsed[:n_base], key=lambda x: -SIZES[MAV_TYPES[x[1]]]) + parsed[n_base:]
        sig = name + " "
        for el, ct, n in sorted(parsed[:n_base], key=lambda x: -SIZES[MAV_TYPES[x[1]]]):
            sig += "%s %s " % (ct, el.get("name"))
            if n:
                sig += chr(n)
        c = _x25(sig.encode("latin-1"))
        extra[str(mid)] = (c & 0xFF) ^ (c >> 8)
        at = 6 if version == 1 else 10
        fields = []
        for el, ct, n in order:
            ty = MAV_TYPES[ct]
            f: Dict[str, Any] = {"name": str(el.get("name")), "offset": at, "type": ty}
            if ct == "char" and n:
                f = {"name": f["name"], "offset": at, "type": "ascii", "size": n}
            elif n:
                f["count"] = n
            if el.get("units"):
                f["unit"] = str(el.get("units"))
            if el.get("enum") in enums and ty != "ascii" and not n:
                f["labels"] = enums[str(el.get("enum"))]
            fields.append(f)
            at += SIZES[ty] * (n or 1)
        msgs.append({"id": mid, "name": name, "fields": fields})
    if not msgs:
        raise ImportError_("No <message id=\"..\" name=\"..\"> in this file: is it a MAVLink definition (common.xml)?")
    out: Dict[str, Any] = {"kind": "binary", "name": "MAVLink %d" % version, "messages": msgs, "notes": []}
    if version == 1:
        out.update(header="FE", length={"offset": 1, "add": 8}, type={"offset": 5},
                   checksum={"scheme": "mavlink", "from": 1, "extra": extra, "idAt": 4, "idSize": 1})
    else:
        out.update(header="FD", length={"offset": 1, "add": 12}, type={"offset": 7, "size": 3, "endian": "le"}, zeroTail=True,
                   checksum={"scheme": "mavlink", "from": 1, "extra": extra, "idAt": 6, "idSize": 3})
        out["notes"].append("signed MAVLink 2 frames (13 more bytes) are not checked")
    return out


# ------------------------------------------------------------------------------------------------ the frame

def payload_start(st: Dict[str, Any]) -> int:
    """Where a structure's payload starts: after its header, length and type bytes (and a mode byte is a field)."""
    hl = len(re.sub(r"[^0-9a-fA-F]", "", str(st.get("header") or ""))) // 2
    ends = [hl]
    for key in ("length", "type"):
        spec = st.get(key) or {}
        if spec.get("offset") is not None:
            ends.append(int(spec["offset"]) + int(spec.get("size") or 1))
    return max(ends)


def merge(imp: Dict[str, Any], cur: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The imported messages in a frame: their own (a header struct, MAVLink), else the current structure's - its
    header, length, type, checksum, stuffing, footer kept, the fields moved after its payload's start."""
    notes = list(imp.get("notes") or [])
    out = {k: v for k, v in imp.items() if k not in ("notes", "packed", "payload")}
    if imp.get("length") or imp.get("type") or imp.get("header") or not cur:   # the file's own frame
        if not out.get("header") and cur and cur.get("header"):
            out["header"] = cur["header"]                # its sync word's value from the one found
        if not out.get("header"):
            notes.append("no header in the file and none found yet: set it in step 2")
        return {"structure": out, "notes": notes}
    base = payload_start(cur)
    for k in ("header", "length", "type", "checksum", "stuffing", "footer", "size"):
        if cur.get(k) is not None:
            out[k] = cur[k]
    for m in out["messages"]:
        for f in m["fields"]:
            f["offset"] = int(f["offset"]) + base
    if len(out["messages"]) > 1 and not out.get("type"):
        notes.append("several messages and no type byte found: set it in step 2")
    notes.append("the frame is the one found (header %s); the fields start at byte %d" % (out.get("header") or "-", base))
    return {"structure": out, "notes": notes}


def load(path: str, text: str, current: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """A definition file by its kind: {"structure", "notes"}. MAVLink: version 1 when the current frame starts with FE."""
    low = path.lower()
    if low.endswith((".h", ".hpp", ".hh", ".c", ".cpp")):
        imp = from_c(text)
        imp["name"] = re.sub(r"\.\w+$", "", re.split(r"[\\/]", path)[-1])
    elif low.endswith((".csv", ".tsv", ".txt")):
        imp = from_csv(text)
        imp["name"] = re.sub(r"\.\w+$", "", re.split(r"[\\/]", path)[-1])
    elif low.endswith(".xml"):
        v1 = str((current or {}).get("header") or "").upper().startswith("FE")
        return merge(from_mavlink(text, 1 if v1 else 2), None)
    else:
        raise ImportError_("Import reads a C header (.h), an ICD table (.csv) or a MAVLink definition (.xml).")
    return merge(imp, current)
