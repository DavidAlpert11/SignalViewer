"""MSG3: messages and links in one place - a byte stream's structure proposed, parsed into a recording (MSG2), the
byte streams of the open files listed for the Messages panel, and the structure library: the structures folder
(~/.signalviewer/structures, `.svmsg.json`), the ICD layouts of the readers folder (T61) and NMEA built in."""
import json
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from fastapi import APIRouter
from pydantic import BaseModel

from app import prefs, userreaders
from app.common import fail, heavy, reveal_folder
from app.store import store
from svcore.atomic import atomic_write

router = APIRouter()

STRUCT_SUFFIX = ".svmsg.json"
DECODE_SUFFIX = ".svdecode.json"          # 1.40: a decoding template - a whole stream's set-up, by signal names


def structures_dir() -> str:
    """The structure library's folder (Settings key structuresDir, else ~/.signalviewer/structures)."""
    chosen = prefs._read("settings.json", {}).get("structuresDir")
    return chosen if isinstance(chosen, str) and chosen.strip() else os.path.join(prefs.APP_DIR, "structures")


class StructureRequest(BaseModel):
    sources: List[str]
    params: Optional[dict] = None            # dir (a direction column's value), header / checksum forced
    structure: Optional[dict] = None
    name: Optional[str] = None
    id: Optional[str] = None                 # a session reopened: the recording gets the id its plots refer to


def _stream_sources(req: StructureRequest):
    try:
        return [store.signal(s) for s in req.sources]
    except KeyError as e:
        fail(404, f"Signal not found: {e} - is its file still open?")


class DirectionValuesRequest(BaseModel):
    id: str                                  # the direction column


@router.post("/api/messages/direction-values")
def messages_direction_values(req: DirectionValuesRequest):
    """MSG5: a direction column's values (2..32), each with its count and its text when it has one - the user says
    which value is TX and which RX."""
    from svcore.bytestream import DIRECTION_MOST, direction_values
    try:
        _t, y = store.signal(req.id)
    except KeyError:
        fail(404, f"Signal not found: {req.id} - is its file still open?")
    vals, counts, distinct = direction_values(y)
    lab = store.labels(req.id) or {}
    return {"values": [{"v": v, "n": n, "label": lab.get(int(v)) if float(v).is_integer() else None} for v, n in zip(vals, counts)],
            "distinct": distinct, "most": DIRECTION_MOST}


@router.post("/api/messages/suggest")
async def messages_suggest(req: StructureRequest):
    """A structure proposed from a byte stream: NMEA-like text, or the framing found with each message's fields
    guessed (16-bit values LSB / MSB first, floats, counters, flags, bytes) - for the user to correct."""
    from svcore.bytestream import StreamError
    from svcore.protocol import suggest
    sigs = _stream_sources(req)
    try:
        return {"structure": await heavy(suggest, sigs, req.params or {})}
    except StreamError as e:
        fail(400, str(e))


@router.post("/api/messages/parse")
async def messages_parse(req: StructureRequest):
    """The stream's messages by the structure, as a new recording (the same name again: replaced, its plots kept)."""
    from svcore.bytestream import StreamError
    from svcore.protocol import ProtocolError, parse, to_run
    sigs = _stream_sources(req)
    name = (req.name or "Messages").strip()[:120] or "Messages"
    try:
        out = await heavy(parse, sigs, req.structure or {}, req.params or {})
        run = to_run(name, "python:messages/" + name, out)     # "python:": no file behind it (as pushed data)
    except (StreamError, ProtocolError) as e:
        fail(400, str(e))
    lr, new = store.add_pushed(name, run, True)
    if req.id and req.id != lr.id and req.id not in store.runs and new:
        with store._lock:                            # the id the session's plots use
            store.runs[req.id] = store.runs.pop(lr.id)
            store.order[store.order.index(lr.id)] = req.id
            lr.id = req.id
    return {"run": lr.id, "new": new, "report": out["report"], "signals": [f"{lr.id}/{k}" for k in lr.run.signals],
            "runs": store.list()}


class ChannelSide(BaseModel):
    label: str                                    # TX / RX (a direction's name)
    sources: List[str]
    params: Optional[dict] = None                 # dir (a direction column's value), header / checksum forced
    known: Optional[List[int]] = None             # the type ids its structure describes (else: a rare type is unknown)


class ChannelRequest(BaseModel):
    sides: List[ChannelSide]                      # one direction, or the two of a link (TX first)


def _channel(req: ChannelRequest) -> Dict[str, Any]:
    from svcore.bytestream import decode, reply_within
    from svcore.channel import anomalies
    sides: List[Tuple[str, Dict[str, Any]]] = []
    known: Dict[str, Sequence[int]] = {}
    for s in req.sides[:2]:
        sides.append((s.label, decode([store.signal(x) for x in s.sources], s.params or {})))
        if s.known is not None:
            known[s.label] = s.known
    return anomalies(sides, known, reply_within(*[s.params for s in req.sides[:2]]))


@router.post("/api/messages/channel")
async def messages_channel(req: ChannelRequest):
    """CH2: a channel's patterns beyond the content (framing, requests -> replies, the handshake) and its anomalies,
    each with its time, counted per kind - on every message."""
    from svcore.bytestream import StreamError
    if not req.sides:
        fail(400, "Give the stream: one direction or the two of a link.")
    try:
        return await heavy(_channel, req)
    except KeyError as e:
        fail(404, f"Signal not found: {e} - is its file still open?")
    except StreamError as e:
        fail(400, str(e))


class CompareFile(BaseModel):
    name: str
    sides: List[ChannelSide]


class ChannelCompareRequest(BaseModel):
    files: List[CompareFile]                      # the same channel in each file, this file first


def _channel_compare(req: ChannelCompareRequest) -> Dict[str, Any]:
    from svcore.bytestream import StreamError
    from svcore.channel import compare_files
    rows: List[Dict[str, Any]] = []
    done = []
    for f in req.files[:20]:
        try:
            r = _channel(ChannelRequest(sides=f.sides))
        except KeyError as e:
            rows.append({"name": f.name, "error": f"Signal not found: {e} - is its file still open?"})
            continue
        except StreamError as e:
            rows.append({"name": f.name, "error": str(e)})
            continue
        done.append((f.name, r))
        ev = r["events"]
        rows.append({"name": f.name, "total": r["total"], "counts": r["counts"], "byCause": r["byCause"], "span": r["span"],
                     "events": {"t": ev["t"], "kind": ev["kind"], "cause": ev["cause"]}, "clock": r["clock"]})
    return {"files": rows, **compare_files(done)}


@router.post("/api/messages/channel-compare")
async def messages_channel_compare(req: ChannelCompareRequest):
    """CH10: the same channel in several open files - each file's anomalies (counts, causes, when) and what differs
    between them (a file that stands out, the patterns that changed)."""
    return await heavy(_channel_compare, req)


class InspectRequest(StructureRequest):
    n: int = 10                                   # how many of the first messages to show


@router.post("/api/messages/inspect")
async def messages_inspect(req: InspectRequest):
    """MSG4: the guided view of a byte stream - the recurring patterns (header / footer candidates), the structure
    (the user's, else proposed), the first messages byte by byte with each byte's role and each field's value, and
    the whole stream's counts by that structure."""
    from svcore.msginspect import inspect
    sigs = _stream_sources(req)
    try:
        return await heavy(inspect, sigs, req.params or {}, req.structure, max(1, min(int(req.n), 40)))
    except Exception as e:                       # a stream it cannot read at all (not bytes): said in the step
        fail(400, str(e))


class SearchRequest(StructureRequest):
    pattern: str                                  # hex, ?? for any byte
    n: int = 50


@router.post("/api/messages/search")
async def messages_search(req: SearchRequest):
    """MS4: where a byte pattern sits in the whole stream - every place counted, the first shown, the message each is in."""
    from svcore.msginspect import search
    sigs = _stream_sources(req)
    try:
        return await heavy(search, sigs, req.params or {}, req.pattern, req.structure, max(1, min(int(req.n), 200)))
    except ValueError as e:
        fail(400, str(e))


class FramesExportRequest(StructureRequest):
    path: str


@router.post("/api/messages/export-frames")
async def messages_export_frames(req: FramesExportRequest):
    """MS4: every message of the stream as a row of a CSV table (time, message, id, length, status, its bytes in hex)."""
    import csv
    import io
    from app.routes.export import _check_target
    from svcore.msginspect import frames_table
    from svcore.protocol import ProtocolError
    if not req.structure:
        fail(400, "Read the messages first (step 2): the table lists them by their structure.")
    path = _check_target(req.path, ".csv")
    sigs = _stream_sources(req)
    try:
        rows = await heavy(frames_table, sigs, req.params or {}, req.structure)
    except (ProtocolError, ValueError) as e:
        fail(400, str(e))
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    atomic_write(path, buf.getvalue().encode("utf-8"))
    return {"path": path, "rows": len(rows) - 1}


class StructurePath(BaseModel):
    path: str


def _read_structure(path: str) -> Dict[str, Any]:
    """A structure file (.svmsg.json), or an ICD layout (.icd.json / .icd.yaml, T61) read as the structure it is."""
    from svcore.protocol import check, from_icd
    with open(os.path.expanduser(path), encoding="utf-8") as f:
        text = f.read()
    if path.lower().endswith((".yaml", ".yml")):
        try:
            import yaml
        except ImportError:
            raise ValueError("YAML layouts need PyYAML (pip install pyyaml), or write the layout as .icd.json.") from None
        d = yaml.safe_load(text)
    else:
        d = json.loads(text)
    if isinstance(d, dict) and "packets" in d and "messages" not in d:      # an ICD layout: the same packets
        d = from_icd(d)
    return check(d)


@router.post("/api/messages/structure")
def messages_structure_load(req: StructurePath):
    """A structure file (.svmsg.json, or an ICD layout) - checked, so a mistake is said where it is."""
    from svcore.protocol import ProtocolError
    try:
        return {"structure": _read_structure(req.path)}
    except FileNotFoundError:
        fail(404, f"No such file: {req.path}")
    except json.JSONDecodeError as e:
        fail(400, f"{os.path.basename(req.path)} is not valid JSON (line {e.lineno}): {e.msg}")
    except (ProtocolError, ValueError) as e:
        fail(400, f"{os.path.basename(req.path)}: {e}")


class ImportRequest(BaseModel):
    path: str
    current: Optional[dict] = None


@router.post("/api/messages/import")
def messages_import(req: ImportRequest):
    """MS5: a structure from a definition the engineer has - a C header, an ICD table (CSV), a MAVLink XML - in the
    current structure's frame when the file has none; `notes` says what was assumed, `error` what is still missing."""
    from svcore import structimport as SI
    from svcore.protocol import ProtocolError, check
    try:
        with open(os.path.expanduser(req.path), encoding="utf-8", errors="replace") as f:
            text = f.read()
        out = SI.load(req.path, text, req.current)
    except FileNotFoundError:
        fail(404, f"No such file: {req.path}")
    except SI.ImportError_ as e:
        fail(400, f"{os.path.basename(req.path)}: {e}")
    try:
        out["structure"] = check(out["structure"])
    except ProtocolError as e:                      # kept: the form shows it and says what to set
        out["error"] = str(e)
    return out


@router.get("/api/messages/nmea")
def messages_nmea():
    """The built-in NMEA 0183 structure (GGA, RMC, VTG, GSA, GSV, GLL, ZDA), to start from."""
    from svcore.protocol import NMEA
    return {"structure": NMEA}


# ----------------------------------------------------------------------------- the structure library

def _entries(folder: str, suffixes, source: str) -> List[Dict[str, Any]]:
    try:
        names = sorted(fn for fn in os.listdir(folder) if fn.lower().endswith(suffixes) and not fn.startswith((".", "_"))
                       and not fn.lower().endswith(DECODE_SUFFIX))      # decoding templates are listed apart
    except OSError:
        return []
    out = []
    for fn in names:
        path = os.path.join(folder, fn)
        try:
            st = _read_structure(path)
            out.append({"key": path, "name": st.get("name") or fn, "kind": st.get("kind", "binary"), "source": source,
                        "path": path, "file": fn, "messages": len(st.get("messages") or [])})
        except Exception as e:                      # a broken file is listed with what is wrong, not left out silently
            out.append({"key": path, "name": fn, "source": source, "path": path, "file": fn, "error": str(e)})
    return out


@router.get("/api/messages/library")
def messages_library():
    """The structures to choose from: NMEA built in, the structures folder, the readers folder's ICD layouts."""
    from svcore.protocol import NMEA
    folder = structures_dir()
    return {"folder": folder,
            "items": [{"key": "builtin:nmea", "name": "NMEA 0183", "kind": "text", "source": "builtin", "messages": len(NMEA["messages"])}]
            + _entries(folder, (STRUCT_SUFFIX, ".json"), "folder")
            + _entries(prefs.lab_sub("structures") or "", (STRUCT_SUFFIX, ".json"), "lab")
            + _entries(userreaders.folder(), userreaders.ICD_SUFFIXES, "readers")}


class LibraryKey(BaseModel):
    key: str


@router.post("/api/messages/library/get")
def messages_library_get(req: LibraryKey):
    if req.key == "builtin:nmea":
        return messages_nmea()
    known = {e["key"] for e in messages_library()["items"]}
    if req.key not in known:
        fail(404, f"Not in the structure library: {req.key} (the file was moved or deleted?)")
    return messages_structure_load(StructurePath(path=req.key))


class LibrarySave(BaseModel):
    structure: dict
    name: Optional[str] = None
    overwrite: bool = False


@router.post("/api/messages/library/save")
def messages_library_save(req: LibrarySave):
    """A structure into the library's folder as <name>.svmsg.json (a file to copy to a colleague, too)."""
    from svcore.protocol import ProtocolError, check
    try:
        st = check(req.structure)
    except ProtocolError as e:
        fail(400, f"The structure: {e}")
    base = re.sub(r"[^\w-]+", "_", (req.name or st.get("name") or "messages").strip()).strip("_") or "messages"
    folder = structures_dir()
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, base + STRUCT_SUFFIX)
    if os.path.exists(path) and not req.overwrite:
        fail(409, f"{base + STRUCT_SUFFIX} is already in the library ({folder}). Save it again to replace it.")
    atomic_write(path, json.dumps(st, indent=1, ensure_ascii=False) + "\n")
    return {"path": path, "key": path}


# ----------------------------------------------------------------------------- decoding templates (1.40)
# The owner (2026-11-29): "allow a template for decoding messages, and for the messages' structure". A structure is
# the library above; a decoding template keeps a whole stream's set-up - which signals carry the bytes (by name), TX /
# RX or a direction column and its values, each direction's structure, the messages left out - and is offered for
# every open file that has those signal names, to decode it in one click.

def _check_decoding(d: Any) -> Dict[str, Any]:
    from svcore.protocol import ProtocolError, check
    if not isinstance(d, dict) or d.get("kind") != "signalviewer-decoding":
        raise ValueError('A decoding template has "kind": "signalviewer-decoding".')
    src = d.get("sources")
    if not isinstance(src, list) or not src or not all(isinstance(x, str) and x for x in src):
        raise ValueError('A decoding template names the signals that carry the bytes ("sources": ["tx_byte", ...]).')
    if d.get("carries") not in ("tx", "rx", "both", "pair"):
        raise ValueError('"carries" is one of tx, rx, both, pair.')
    st = d.get("structures")
    if not isinstance(st, dict) or not st:
        raise ValueError('A decoding template has a structure for each direction ("structures": {"TX": {...}}).')
    out = dict(d)
    try:
        out["structures"] = {str(k): check(v) for k, v in st.items()}
    except ProtocolError as e:
        raise ValueError(f"The structure: {e}")
    if out.get("dir") is not None and not isinstance(out["dir"], str):
        raise ValueError('"dir" is the direction column\'s name, or null.')
    return out


def _decodings(folder: Optional[str] = None) -> List[Dict[str, Any]]:
    """The decoding templates in a folder: the library's, or (FI 15) a recording's own folder."""
    folder = folder or structures_dir()
    try:
        names = sorted(fn for fn in os.listdir(folder) if fn.lower().endswith(DECODE_SUFFIX) and not fn.startswith((".", "_")))
    except OSError:
        return []
    out = []
    for fn in names:
        path = os.path.join(folder, fn)
        try:
            with open(path, encoding="utf-8") as f:
                d = _check_decoding(json.load(f))
            out.append({"key": path, "path": path, "file": fn, "name": d.get("name") or fn[:-len(DECODE_SUFFIX)], "template": d})
        except Exception as e:
            out.append({"key": path, "path": path, "file": fn, "name": fn, "error": str(e)})
    return out


@router.get("/api/messages/decodings")
def messages_decodings():
    """The decoding templates in the library's folder (<name>.svdecode.json), then the lab's (RC2, read-only)."""
    lab = prefs.lab_sub("structures")
    return {"folder": structures_dir(), "items": _decodings() + ([{**d, "lab": True} for d in _decodings(lab)] if lab else [])}


class DecodingSave(BaseModel):
    template: dict
    name: Optional[str] = None
    overwrite: bool = False


@router.post("/api/messages/decodings/save")
def messages_decodings_save(req: DecodingSave):
    """A stream's set-up as a decoding template, <name>.svdecode.json in the library's folder (a file to share too)."""
    try:
        d = _check_decoding({**req.template, "kind": "signalviewer-decoding", "version": 1,
                             **({"name": req.name.strip()} if req.name and req.name.strip() else {})})
    except ValueError as e:
        fail(400, str(e))
    base = re.sub(r"[^\w-]+", "_", str(d.get("name") or "decoding").strip()).strip("_") or "decoding"
    folder = structures_dir()
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, base + DECODE_SUFFIX)
    if os.path.exists(path) and not req.overwrite:
        fail(409, f"{base + DECODE_SUFFIX} is already in the library ({folder}). Save it again to replace it.")
    atomic_write(path, json.dumps(d, indent=1, ensure_ascii=False) + "\n")
    return {"path": path, "key": path}


class DecodingMatch(BaseModel):
    runs: Optional[List[str]] = None              # the files to look in (default: every open file)


@router.post("/api/messages/decodings/match")
def messages_decodings_match(req: DecodingMatch):
    """Which open files a decoding template fits: every signal it names (and its direction column) is in the file -
    with the ids to decode them by. A file and a template once each, the template saved last first."""
    lib = [x for x in messages_decodings()["items"] if "template" in x]       # the user's, then the lab's (RC2)
    beside: Dict[str, List[Dict[str, Any]]] = {}
    out = []
    for rid in (req.runs or list(store.order)):
        try:
            run = store.get(rid).run
        except KeyError:
            continue
        names = set(run.signals)
        # FI 15: a template beside the recording first (it came with the files), then the library's
        folder = os.path.dirname(os.path.abspath(run.file_path)) if run.file_path else ""
        if folder and folder not in beside:
            beside[folder] = [x for x in _decodings(folder) if "template" in x] if os.path.isdir(folder) else []
        seen: set = set()
        for x in beside.get(folder, []) + lib:
            same = json.dumps({k: v for k, v in x["template"].items() if k != "name"}, sort_keys=True)
            if x["key"] in seen or same in seen:            # the library's copy of the one beside the file
                continue
            seen.update((x["key"], same))
            d = x["template"]
            need = list(d["sources"]) + ([d["dir"]] if d.get("dir") else [])
            if all(n in names for n in need):
                out.append({"key": x["key"], "name": x["name"], "run": rid, "sources": [f"{rid}/{n}" for n in d["sources"]],
                            "dir": f"{rid}/{d['dir']}" if d.get("dir") else None, "template": d})
    return {"matches": out}


@router.post("/api/messages/library/reveal")
def messages_library_reveal():
    """Open the structures folder in the file manager (to copy, share or edit the files)."""
    folder = structures_dir()
    os.makedirs(folder, exist_ok=True)
    reveal_folder(folder)
    return {"folder": folder}


# ----------------------------------------------------------------------------- the byte streams of the open files

class StreamsRequest(BaseModel):
    streams: Optional[List[dict]] = None          # ws.messageStreams - the definitions the user made
    runs: Optional[List[str]] = None              # the files to look in (default: every open one)


# CH1 / CH8: a name that says which way the bytes go
_TX_NAME = re.compile(r"(^|[^a-z])(tx|send|sent|transmit|out|up|uplink|cmd|command|request|req)([^a-z]|$)", re.I)
_RX_NAME = re.compile(r"(^|[^a-z])(rx|recv|receive|received|in|down|downlink|tlm|telemetry|reply|resp|response)([^a-z]|$)", re.I)


def _direction(name: str) -> Optional[str]:
    tx, rx = bool(_TX_NAME.search(name)), bool(_RX_NAME.search(name))
    return "tx" if tx and not rx else "rx" if rx and not tx else None


def _links(free: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """CH1 / CH8: streams that look like the two directions of one link - in one file by their names (exactly one
    TX-like and one RX-like), or anywhere (two files too) when the messages of one answer the other's (a request ->
    reply pair with an echoed id, or a handshake), their times overlapping. TX: the side that asks."""
    from svcore.bytestream import exchange, reply_within
    from svcore.channel import clock_offset
    out: List[Dict[str, Any]] = []
    used: set = set()
    by: Dict[str, List[Dict[str, Any]]] = {}
    for s in free:
        by.setdefault(s["rid"], []).append(s)
    for ss in by.values():
        tx = [s for s in ss if _direction(s["ids"][0].split("/", 1)[1]) == "tx"]
        rx = [s for s in ss if _direction(s["ids"][0].split("/", 1)[1]) == "rx"]
        if len(tx) == 1 and len(rx) == 1:
            out.append({"tx": tx[0]["ids"][0], "rx": rx[0]["ids"][0], "why": "names"})
            used.update((tx[0]["ids"][0], rx[0]["ids"][0]))
    rest = [s for s in free if s["ids"][0] not in used][:12]
    for i, a in enumerate(rest):
        for b in rest[i + 1:]:
            if a["ids"][0] in used or b["ids"][0] in used:
                continue
            ra, rb = a["r"], b["r"]
            ta, tb = ra["messages"]["t"], rb["messages"]["t"]
            if not len(ta) or not len(tb):
                continue
            good = []
            if min(ta[-1], tb[-1]) > max(ta[0], tb[0]):        # their times overlap: does one answer the other?
                e = exchange(ra, rb, ("A", "B"), reply_within(a["params"], b["params"]))
                good = [q for q in e["pairs"] if q["replies"] >= 2 and (q["how"] == "id" or q["requests"] <= 10)]
            if good:
                first = max(good, key=lambda q: q["replies"])["from"] == "A"
                out.append({"tx": (a if first else b)["ids"][0], "rx": (b if first else a)["ids"][0], "why": "replies"})
                used.update((a["ids"][0], b["ids"][0]))
            elif a["rid"] != b["rid"]:
                # CH9: two loggers, two clocks - the echoed ids say who answers whom and how far apart they are
                for x, y, flip in ((a, b, False), (b, a, True)):
                    c = clock_offset(x["r"], y["r"])
                    if c:
                        out.append({"tx": x["ids"][0], "rx": y["ids"][0], "why": "clock", "shift": c["shift"]})
                        used.update((a["ids"][0], b["ids"][0]))
                        break
    return out


def _streams(defs: List[dict], only: Optional[List[str]] = None) -> Dict[str, Any]:
    from app.reportparts import find_streams
    from svcore.bytestream import reply_within
    from svcore.channel import anomalies
    rids = [i for i in store.order if i in store.runs and (only is None or i in only)]
    owner: Dict[str, str] = {}                    # a source signal -> the definition it belongs to (sources joined)
    for d in defs:
        for s in d.get("sources") or []:
            owner[str(s)] = ",".join(str(x) for x in d.get("sources") or [])
    out = []
    found = find_streams(store, rids, defs)
    # MSG-1: a defined stream's structures, by its sources and the direction (the row's name ends with it)
    structs = {",".join(str(x) for x in d.get("sources") or []): d.get("structures") or {} for d in defs}
    from svcore import msginspect, protocol
    for s in found:
        ids = s["ids"]
        # the key a definition of these bytes has: its sources (a direction column is not one of them)
        key = owner.get(ids[0]) or (",".join(ids) if s["params"].get("dir") is None else ids[0])
        row: Dict[str, Any] = {"key": key, "name": s["name"], "rid": s["rid"], "file": store.get(s["rid"]).name,
                               "ids": ids, "params": {k: v for k, v in s["params"].items()}}
        if s.get("error"):
            row["error"] = s["error"]
        else:
            r = s["r"]
            # one count for one stream (protocol.counts): by its structure once it has one - what step 2 says - else by
            # the framing found by itself
            st = structs.get(key, {}).get(s["name"].rsplit(" ", 1)[-1]) if key in structs else None
            c = (msginspect.count([store.signal(x) for x in ids], s["params"], st) if st else None) or protocol.counts(r)
            row.update(found=c["found"], good=c["good"], bad=c["bad"], broken=c["broken"])
            row.update(count=r["count"], bytes=r["bytes"], header=r["header"] or (r.get("stuffing") or "").upper(), framing=r["framing"],
                       checksum=(r["checksum"] or {}).get("scheme"), errors=r["errors"], duration=r["duration"],
                       types=[{"type": x["type"], "count": x["count"], "rate": x["rate"]} for x in r["types"][:12]],
                       typed=r["typeOffset"] is not None, **({"text": True, "names": r["names"]} if r.get("text") else {}))
        out.append(row)
    # CH7: each stream's anomalies at once - a key's two directions read together (requests and replies), else alone
    by_key: Dict[str, List[int]] = {}
    for i, row in enumerate(out):
        if "error" not in row and not row.get("text"):             # FI 15: text has no frames to find anomalies in
            by_key.setdefault(row["key"], []).append(i)
    for key, idx in by_key.items():
        idx = sorted(idx, key=lambda i: 0 if re.search(r"(^|[^a-z])tx([^a-z]|$)", out[i]["name"], re.I) else 1)
        sides = [(("TX", "RX")[k] if len(idx) == 2 else "TX", found[i]["r"]) for k, i in enumerate(idx[:2])]
        res = anomalies(sides, timeout=reply_within(*[found[i]["params"] for i in idx[:2]]))
        for k, i in enumerate(idx[:2]):
            ev = res["events"]
            out[i]["anomalies"] = {"total": sum(res["byDir"].get(sides[k][0], {}).values()), "counts": res["byDir"].get(sides[k][0], {}),
                                   "capture": sum(1 for d, c in zip(ev["dir"], ev["cause"]) if d == sides[k][0] and c == "capture")}
    free = [s for s, row in zip(found, out) if "error" not in row and not row.get("text") and len(s["ids"]) == 1 and s["params"].get("dir") is None
            and s["ids"][0] not in owner and row["key"] == s["ids"][0]]
    return {"streams": out, "links": _links(free)}


@router.post("/api/messages/streams")
async def messages_streams(req: StreamsRequest):
    """The byte streams in the open files (the defined ones and the ones found by themselves), each with its
    messages at a glance - count, header, checksum, the types and their rates - for the Messages panel."""
    return await heavy(_streams, req.streams or [], req.runs)
