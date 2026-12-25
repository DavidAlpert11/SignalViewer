"""REV-S3 (owner, 2026-12-11): one place to correct what the app guessed from the signals' names.

A names file is kept with a recording, as its thresholds file: `<name>.names.json` beside it, else `names.json` in its
folder (the command line: `--names FILE` for every recording of the call). Every guesser reads its part first and
guesses only the rest:

    {"kind": "signalviewer.names", "version": 1,
     "pairs":    [["cmd_roll_rate", "RATE.R"], ...],     # a command and what it commands - checked as a loop
     "notPairs": [["ATT.DesYaw", "ATT.Yaw"], ...],       # a guessed pair that is not one - left out
     "ignore":   ["TEST.Spare", ...],                    # left out of everything found (pairs, the chain's roles)
     "states":   ["FLT.Phase", ...],                     # a state (a mode, a phase): drawn as a band, not a loop
     "units":    {"MotorSpeed": "rpm", ...},             # a signal's unit when its name has none (or a wrong one)
     "roles":    {"SIM": "truth", "EKF2": "navigation"},  # an object found by its names: its class
     "objects":  [{"name": "Truck", "lat": "gps_lat", "lon": "gps_lon", "alt": "gps_alt", "yaw": "hdg",
                   "cls": "truth"}],                     # an object the names do not tell (Objects ▸ Advanced…)
     "origin": [47.39, 9.65, 412],                       # where a recording in local metres started (lat, lon, alt)
     "reference": "rtk",                                 # what the navigation is compared with, when not the usual choice
     "setAside": [{"code": "flatline", "signals": ["Spare"]},              # OR-N2: a finding that is never a problem
                  {"code": "gap", "signals": ["GPS.Lat"], "file": "run_013.bin"}],   # ... or not in that recording
     "note": "..."}

Signals are named as in the file (not by id): the same names file holds for every recording with those names.
Fields not known are kept as they are (a newer app's) and not used.
"""
import json
import os
import threading
from typing import Any, Dict, List, Optional, Sequence, Tuple

KIND = "signalviewer.names"
NEXT_TO = "names.json"


class NamesError(ValueError):
    """The names file itself is wrong - said to the user, its corrections are not used."""


def own_file(path: str) -> str:
    return os.path.splitext(path)[0] + ".names.json"


def file_for(path: Optional[str]) -> Optional[str]:
    """the names file of a recording: `<name>.names.json` beside it, else `names.json` in its folder"""
    if not path:
        return None
    own = own_file(path)
    if os.path.isfile(own):
        return own
    near = os.path.join(os.path.dirname(os.path.abspath(path)), NEXT_TO)
    return near if os.path.isfile(near) else None


def _pairs(v: Any, what: str, path: str) -> List[Tuple[str, str]]:
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(p, (list, tuple)) and len(p) >= 2 and all(isinstance(x, str) and x for x in p[:2])
                                          for p in v):
        raise NamesError(f"The names file {path}: \"{what}\" must be a list of [command, response] name pairs, "
                         f"e.g. [[\"cmd_roll_rate\", \"RATE.R\"]].")
    return [(p[0], p[1]) for p in v]


def _names(v: Any, what: str, path: str) -> List[str]:
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) and x for x in v):
        raise NamesError(f"The names file {path}: \"{what}\" must be a list of signal names, e.g. [\"FLT.Phase\"].")
    return list(dict.fromkeys(v))


def _units(v: Any, path: str) -> Dict[str, str]:
    if v is None:
        return {}
    if not isinstance(v, dict) or not all(isinstance(k, str) and k and isinstance(x, str) and x.strip() for k, x in v.items()):
        raise NamesError(f"The names file {path}: \"units\" must map signal names to units, e.g. {{\"MotorSpeed\": \"rpm\"}}.")
    return {k: x.strip() for k, x in v.items()}


CLASSES = ("truth", "navigation", "receiver", "other")
OBJ_ROLES = ("lat", "lon", "alt", "roll", "pitch", "yaw")


def _roles(v: Any, path: str) -> Dict[str, str]:
    if v is None:
        return {}
    if not isinstance(v, dict) or not all(isinstance(k, str) and k and x in CLASSES for k, x in v.items()):
        raise NamesError(f"The names file {path}: \"roles\" must map an object's name to one of {', '.join(CLASSES)}, "
                         f"e.g. {{\"SIM\": \"truth\"}}.")
    return dict(v)


def _objects(v: Any, path: str) -> List[Dict[str, str]]:
    if v is None:
        return []
    ok = isinstance(v, list) and all(isinstance(o, dict) and all(isinstance(o.get(k), str) and o[k] for k in ("name", "lat", "lon"))
                                     and all(o.get(k) is None or isinstance(o.get(k), str) for k in OBJ_ROLES)
                                     and (o.get("cls") is None or o.get("cls") in CLASSES) for o in v)
    if not ok:
        raise NamesError(f"The names file {path}: \"objects\" must be a list of objects by their signals' names, e.g. "
                         f"[{{\"name\": \"Truck\", \"lat\": \"gps_lat\", \"lon\": \"gps_lon\"}}].")
    return [{k: str(o[k]) for k in ("name", "cls") + OBJ_ROLES if o.get(k)} for o in v]


def set_object(path: str, obj: Dict[str, Any], remove: bool = False) -> None:
    """add (or replace, or take back) one object of a names file, by its name - everything else in it kept"""
    d: Dict[str, Any] = {"kind": KIND, "version": 1, "pairs": [], "notPairs": []}
    if os.path.isfile(path):
        load(path)                                        # a broken file is said, never overwritten
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    cur = [o for o in _objects(d.get("objects"), path) if o["name"] != obj.get("name")]
    if not remove:
        cur += _objects([obj], path)
    if cur:
        d["objects"] = cur
    else:
        d.pop("objects", None)
    from svcore.atomic import write_text
    write_text(path, json.dumps(d, indent=2, ensure_ascii=False) + "\n")


def _origin(v: Any, path: str) -> Optional[List[float]]:
    """[lat, lon, alt] of where a recording in local metres started; NamesError when it is no place on the Earth"""
    if v is None:
        return None
    ok = isinstance(v, (list, tuple)) and len(v) in (2, 3) and all(isinstance(x, (int, float)) and not isinstance(x, bool) and x == x for x in v)
    if not ok or abs(v[0]) > 90 or abs(v[1]) > 180:
        raise NamesError(f"{path}: \"origin\" must be [latitude, longitude, altitude] - degrees within ±90 and ±180, metres.")
    return [float(v[0]), float(v[1]), float(v[2]) if len(v) > 2 else 0.0]


def set_origin(path: str, origin: Optional[Sequence[float]]) -> None:
    """keep (or take back: None) where a recording in local metres started (GEN 7)"""
    _set_one(path, "origin", _origin(list(origin), path) if origin is not None else None)


def set_reference(path: str, name: Optional[str]) -> None:
    """keep (or take back: None) what the navigation of a recording is compared with"""
    _set_one(path, "reference", name)


def _set_one(path: str, key: str, value: Any) -> None:
    """one field of the names file, everything else in it kept"""
    d: Dict[str, Any] = {"kind": KIND, "version": 1, "pairs": [], "notPairs": []}
    if os.path.isfile(path):
        load(path)                                        # a broken file is said, never overwritten
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    elif not value:
        return
    if value:
        d[key] = value
    else:
        d.pop(key, None)
        if not any(v for k, v in d.items() if k not in ("kind", "version")):      # nothing else in it: no empty file is left behind
            os.remove(path)
            return
    from svcore.atomic import write_text
    write_text(path, json.dumps(d, indent=2, ensure_ascii=False) + "\n")


def _aside(v: Any, path: str) -> List[Dict[str, Any]]:
    if v is None:
        return []
    ok = isinstance(v, list) and all(isinstance(e, dict) and isinstance(e.get("code"), str) and e["code"]
                                     and isinstance(e.get("signals", []), list) for e in v)
    if not ok:
        raise NamesError(f"The names file {path}: \"setAside\" must be a list of findings, e.g. "
                         f"[{{\"code\": \"flatline\", \"signals\": [\"Spare\"]}}].")
    return [{"code": e["code"], "signals": [str(x) for x in e.get("signals") or []],
             **{k: str(e[k]) for k in ("name", "file") if isinstance(e.get(k), str) and e[k]}} for e in v]


def aside_matches(e: Dict[str, Any], f: Dict[str, Any], recording: Optional[str]) -> bool:
    """OR-N2: a set-aside entry is this finding (its kind, its signals, a rule's name) - in this recording, when it
    names one"""
    if e.get("file") and (not recording or os.path.basename(recording) != e["file"]):
        return False
    return (e["code"] == f.get("code") and sorted(e.get("signals") or []) == sorted(f.get("signals") or [])
            and (not e.get("name") or e["name"] == (f.get("vals") or {}).get("name")))


def set_aside(path: str, entry: Dict[str, Any], remove: bool = False) -> None:
    """add (or take back) one set-aside finding in a names file - everything else in it kept as it is"""
    d: Dict[str, Any] = {"kind": KIND, "version": 1, "pairs": [], "notPairs": []}
    if os.path.isfile(path):
        load(path)                                        # a broken file is said, never overwritten
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    cur = [e for e in _aside(d.get("setAside"), path)
           if not (e["code"] == entry["code"] and sorted(e["signals"]) == sorted(entry.get("signals") or [])
                   and e.get("name") == entry.get("name") and e.get("file") == entry.get("file"))]
    if not remove:
        cur.append({k: v for k, v in entry.items() if k in ("code", "signals", "name", "file") and v not in (None, "")})
    if cur:
        d["setAside"] = cur
    else:
        d.pop("setAside", None)
    from svcore.atomic import write_text
    write_text(path, json.dumps(d, indent=2, ensure_ascii=False) + "\n")


def load(path: str) -> Dict[str, Any]:
    """{"pairs": [(cmd, resp)], "notPairs": [(cmd, resp)], "ignore": [name], "states": [name], "note": str};
    NamesError when it cannot be used"""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except OSError as e:
        raise NamesError(f"Cannot read the names file {path}: {e.strerror or e}.") from None
    except ValueError as e:
        raise NamesError(f"The names file {path} is not valid JSON: {e}.") from None
    if not isinstance(d, dict):
        raise NamesError(f"The names file {path} must hold one JSON object (with \"pairs\" and / or \"notPairs\").")
    return {"pairs": _pairs(d.get("pairs"), "pairs", path), "notPairs": _pairs(d.get("notPairs"), "notPairs", path),
            "ignore": _names(d.get("ignore"), "ignore", path), "states": _names(d.get("states"), "states", path),
            "units": _units(d.get("units"), path), "setAside": _aside(d.get("setAside"), path),
            "roles": _roles(d.get("roles"), path), "objects": _objects(d.get("objects"), path),
            "origin": _origin(d.get("origin"), path),
            "reference": d["reference"] if isinstance(d.get("reference"), str) else "",
            "note": d.get("note") if isinstance(d.get("note"), str) else ""}


def save(path: str, pairs: Sequence[Sequence[str]], not_pairs: Sequence[Sequence[str]], note: str = "",
         ignore: Sequence[str] = (), states: Sequence[str] = ()) -> None:
    """write the names file - the fields of an older file this app does not know are kept"""
    keep: Dict[str, Any] = {}
    try:
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
        if isinstance(old, dict):
            keep = {k: v for k, v in old.items() if k not in ("kind", "version", "pairs", "notPairs", "ignore", "states", "note")}
    except (OSError, ValueError):
        pass
    clean = lambda ps: [[str(p[0]), str(p[1])] for p in ps if len(p) >= 2 and p[0] and p[1] and p[0] != p[1]]
    body: Dict[str, Any] = {"kind": KIND, "version": 1, "pairs": clean(pairs), "notPairs": clean(not_pairs), **keep}
    for k, v in (("ignore", ignore), ("states", states)):
        if v:
            body[k] = list(dict.fromkeys(str(x) for x in v if x))
    if note:
        body["note"] = note
    from svcore.atomic import write_text
    write_text(path, json.dumps(body, indent=2, ensure_ascii=False) + "\n")


_CACHE: Dict[str, Tuple[Tuple[int, int], Dict[str, Any]]] = {}
_LOCK = threading.Lock()


def resolve(recording: Optional[str], explicit: Optional[str] = None) -> Dict[str, Any]:
    """the corrections that hold for a recording: {"file", "pairs", "notPairs", "error"} (no file: empty lists).
    Read again only when the file changed."""
    path = explicit or file_for(recording)
    empty: Dict[str, Any] = {"file": None, "pairs": [], "notPairs": [], "ignore": [], "states": [], "units": {}, "setAside": [], "roles": {}, "objects": [], "origin": None, "reference": "", "note": "", "error": None}
    if not path:
        return empty
    try:
        st = os.stat(path)
        key = (st.st_size, st.st_mtime_ns)
    except OSError as e:
        return {**empty, "file": path, "error": f"Cannot read the names file {path}: {e.strerror or e}."}
    with _LOCK:
        hit = _CACHE.get(path)
        if hit and hit[0] == key:
            return hit[1]
    try:
        out = {**empty, "file": path, **load(path)}
    except NamesError as e:
        out = {**empty, "file": path, "error": str(e)}
    with _LOCK:
        _CACHE[path] = (key, out)
    return out


def apply(guessed: List[Dict[str, str]], ids: Sequence[str], of_file: Dict[str, Dict[str, Any]]) -> List[Dict[str, str]]:
    """The guessed setpoint / measured pairs (ids "<runId>/<name>") corrected by each file's names: a "not a pair"
    left out, a named pair added (when both signals are among `ids`); a named pair wins over a guess that used
    either of its signals. Each pair says where it came from ("by": "names" for the file's)."""
    if not of_file:
        return guessed
    out_ = {f"{rid}/{x}" for rid, n in of_file.items() for x in (n.get("ignore") or []) + (n.get("states") or [])}
    have = set(ids) - out_
    guessed = [p for p in guessed if p["setpoint"] not in out_ and p["measured"] not in out_]
    named: List[Dict[str, str]] = []
    nots = set()
    for rid, n in of_file.items():
        for c, m in n.get("pairs") or []:
            a, b = f"{rid}/{c}", f"{rid}/{m}"
            if a in have and b in have:
                named.append({"setpoint": a, "measured": b, "by": "names"})
        for c, m in n.get("notPairs") or []:
            nots.add((f"{rid}/{c}", f"{rid}/{m}"))
    used = {x for p in named for x in (p["setpoint"], p["measured"])}
    kept = [p for p in guessed if (p["setpoint"], p["measured"]) not in nots
            and p["setpoint"] not in used and p["measured"] not in used]
    return kept + [p for p in named if (p["setpoint"], p["measured"]) not in nots]
