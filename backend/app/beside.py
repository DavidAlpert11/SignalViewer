"""The files kept beside a recording that say what it is judged by - its requirements (checks.json), its site (site.json), its
model's data (model.json) - from the app: a file a person has is copied beside the recording, and what he set in the window (the
limits of the plotted signals, the places of the map) is written as one. The command line, the report and the next opening then
find it there; one judge reads them (app/checks.py, svcore/site.py, svcore/chain.py)."""
import json
import os
from typing import Any, Dict, List, Optional, Tuple

from app.checks import CHECKS_NEXT_TO, NEWER, ChecksError, checks_file_for, load_checks
from svcore import chain, site as st_
from svcore.atomic import atomic_open

KINDS = ("checks", "site", "model")
ABOUT = "The model's data - fill in the numbers you know and leave the others null. Per radian; metres; kg; kg m2; thrust in N by speed (rows) and throttle (columns)."


class BesideError(ValueError):
    """What is wrong, said to the person; nothing was written."""


def _place(run) -> str:
    path = run.beside or run.file_path or ""
    if not path or path.startswith("python:"):
        raise BesideError("This recording has no file of its own - save it first (Export the recording), then keep files beside it.")
    return os.path.splitext(os.path.abspath(path))[0]


def found(run) -> Dict[str, Optional[str]]:
    """The file in force of each kind (a recording's own, else its folder's); None: there is none."""
    path = run.beside or run.file_path or ""
    return {"checks": checks_file_for(path) if path else None, "site": st_.find_site_file(path), "model": chain.find_model_file(path)}


def state(run) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for kind, path in found(run).items():
        bad = ""
        if path:
            try:
                _read(kind, path)
            except BesideError as e:
                bad = str(e)
        out[kind] = {"file": path, **({"error": bad} if bad else {})}
    try:
        out["stem"] = os.path.basename(_place(run))
    except BesideError as e:
        out["why"] = str(e)
    return out


def _read(kind: str, path: str) -> Any:
    """The file as its judge reads it, or BesideError."""
    name = os.path.basename(path)
    try:
        if kind == "checks":
            return load_checks(path)
        if kind == "site":
            return st_.load(path)
        flat = chain.model_from_file(path)
        if not flat:
            raise BesideError(f"{name} holds no model data - \"name\": number pairs such as aero.CLa, inertia.Ixx, mass")
        return flat
    except (ChecksError, st_.SiteError) as e:
        raise BesideError(str(e) if name in str(e) else f"{name}: {e}") from e
    except OSError as e:
        raise BesideError(f"{name} could not be read: {e.strerror or e}") from e
    except (ValueError, TypeError, AttributeError) as e:
        raise e if isinstance(e, BesideError) else BesideError(f"{name} is not a model's data file: {e}") from e


def _write(path: str, doc: Any) -> None:
    try:
        with atomic_open(path) as f:
            json.dump(doc, f, indent=2, ensure_ascii=False)
            f.write("\n")
    except OSError as e:
        raise BesideError(f"{os.path.basename(path)} could not be written beside the recording: {e.strerror or e}") from e


def _raw(path: Optional[str]) -> Any:
    if not path:
        return None
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def use(run, kind: str, path: str, replace: bool = False) -> Dict[str, Any]:
    """A file from anywhere, checked and copied beside the recording under its name. {"exists": file}: the recording has one of
    its own already, and `replace` was not said."""
    src = os.path.abspath(os.path.expanduser(path or ""))
    if not os.path.isfile(src):
        raise BesideError(f"File not found: {path}")
    _read(kind, src)
    ext = os.path.splitext(src)[1].lower() if kind == "model" else ".json"
    to = f"{_place(run)}.{kind}{ext}"
    if os.path.exists(to) and os.path.samefile(src, to):
        return {"file": to}
    has = found(run)[kind]
    own = has if has and os.path.basename(has).startswith(os.path.basename(_place(run))) else None
    if own and not replace:
        return {"exists": own}
    if kind == "model" and ext != ".json":                # as it is written: a .csv or a .m
        with open(src, encoding="utf-8") as f:
            text = f.read()
        try:
            with atomic_open(to) as g:
                g.write(text)
        except OSError as e:
            raise BesideError(f"{os.path.basename(to)} could not be written beside the recording: {e.strerror or e}") from e
    else:
        doc = _raw(src)
        if kind == "site":                                # its models' files are beside it, not beside the recording
            for m in doc.get("models") or []:
                if isinstance(m, dict) and isinstance(m.get("file"), str) and not os.path.isabs(m["file"]):
                    m["file"] = os.path.normpath(os.path.join(os.path.dirname(src), m["file"]))
        _write(to, doc)
    if kind == "model" and own and own != to:             # two model files beside one recording: the first found would win
        os.replace(own, own + ".old")
    return {"file": to}


def save_checks(run, limits: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The limits set in the window as the recording's checks file. What the file in force holds stays; a plain range of the same
    signal is the one just set."""
    new = [{"signal": str(c["signal"]), **{k: c[k] for k in ("lo", "hi") if c.get(k) is not None},
            **({"scale": c["scale"]} if c.get("scale") not in (None, 1) else {}), **({"offset": c["offset"]} if c.get("offset") else {})} for c in limits]
    new = [c for c in new if "lo" in c or "hi" in c]
    if not new:
        raise BesideError("No limits are set on this recording's signals - set them in the Inspector (Limits) first.")
    has = found(run)["checks"]
    doc = _raw(has) if has and _read("checks", has) else {}
    doc = doc if isinstance(doc, dict) else {"checks": doc}
    names = {c["signal"] for c in new}
    plain = {"signal", "lo", "hi", "scale", "offset", "unit"}
    kept = [c for c in doc.get("checks") or [] if not (c.get("signal") in names and set(c) <= plain)]
    to = f"{_place(run)}.checks.json"
    _write(to, {**doc, "checks": kept + new})
    return {"file": to, "saved": len(new), "kept": len(kept)}


def _folder_file(run) -> str:
    return os.path.join(os.path.dirname(_place(run)), CHECKS_NEXT_TO)


def save_like(run, check: Dict[str, Any], shape: Dict[str, Any]) -> Dict[str, Any]:
    """"Keep as a check": places like a shape - {name, signal, at_most | at_least} - written with its shape into the folder's
    checks.json (the next recording there is judged by it) and, when this recording has a checks file of its own (which wins
    over the folder's), into that one too."""
    name = str(check.get("name") or "").strip()
    wanted = {k: int(check[k]) for k in ("at_most", "at_least") if check.get(k) is not None}
    if not name or not check.get("signal") or not wanted or not shape:
        raise BesideError("A check needs a name, a signal, a shape and how many places are allowed.")
    item = {"name": name, "signal": str(check["signal"]), "like": name, **wanted,
            "hi": 1e308, "during": {"state": NEWER, "value": 1}}             # for 1.65 and earlier (app/checks.py)
    own = f"{_place(run)}.checks.json"
    docs = []
    for path in [p for p in (own,) if os.path.isfile(p)] + [_folder_file(run)]:      # all are read before one is written
        doc = _raw(path) if os.path.isfile(path) and _read("checks", path) else {}
        doc = doc if isinstance(doc, dict) else {"checks": doc}
        if name in (doc.get("shapes") or {}):
            raise BesideError(f'{os.path.basename(path)} already has a check of a shape named "{name}" - give another name.')
        docs.append((path, {**doc, "checks": list(doc.get("checks") or []) + [item], "shapes": {**(doc.get("shapes") or {}), name: shape}}))
    for path, doc in docs:
        _write(path, doc)
    return {"file": docs[-1][0], "files": [p for p, _ in docs]}


def drop_like(run, name: str, dry: bool = False) -> Dict[str, Any]:
    """Undo of save_like, and a condition deleted: the check and its shape leave the files; a file that held nothing else
    is removed. dry: only which files have it."""
    done = []
    for path in [f"{_place(run)}.checks.json", _folder_file(run)]:
        doc = _raw(path) if os.path.isfile(path) else None
        if not isinstance(doc, dict) or name not in (doc.get("shapes") or {}):
            continue
        done.append(path)
        if dry:
            continue
        doc["checks"] = [c for c in doc.get("checks") or [] if c.get("like") != name]
        doc["shapes"] = {k: v for k, v in doc["shapes"].items() if k != name}
        if not doc["shapes"]:
            del doc["shapes"]
        if doc == {"checks": []}:
            os.remove(path)
        else:
            _write(path, doc)
    return {"files": done}


def save_site(run, places: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The places of the map as the recording's site file: an area with a top height is a structure, a 3D model one to keep away
    from (or only to look at), a point with the camera's mark a point to inspect. What the file in force says beside them - the
    sensor, the limits, the vehicle, the side a point faces - stays, and so does what is in it and not on the map."""
    has = found(run)["site"]
    old = _read("site", has) if has else None
    doc: Dict[str, Any] = dict(_raw(has)) if has else {}
    h0 = old["origin"][2] if old and old["origin"] else 0.0
    as_file = {q["id"]: q for q in st_.file_places(old, has)} if old and has else {}
    if has and old:
        for m, clean in zip(doc.get("models") or [], old["models"]):       # another folder's file: its models by their whole path
            m["file"] = clean["file"]
    lists: Dict[str, List[Dict[str, Any]]] = {k: [dict(x) for x in doc.get(k) or []] for k in ("structures", "models", "points")}
    used: List[str] = []

    def put(key: str, name: str, item: Dict[str, Any], drop: Tuple[str, ...]) -> None:
        k = next((i for i, x in enumerate(lists[key]) if str(x.get("name") or "") == name), None)
        if k is None:
            lists[key].append({"name": name, **item})
        else:
            lists[key][k] = {**{a: b for a, b in lists[key][k].items() if a not in drop}, "name": name, **item}
    for p in places:
        pid, name, was = str(p.get("id") or ""), str(p.get("name") or "").strip(), as_file.get(str(p.get("id") or ""))
        kind = "models" if p.get("model") else "structures" if p.get("kind") == "area" and p.get("top") is not None else \
            "points" if p.get("kind", "point") == "point" and p.get("icon") == "camera" and p.get("alt") is not None else ""
        if not kind or not name:
            continue
        used.append(pid)
        if was and all(p.get(k) == was.get(k) for k in ("name", "lat", "lon", "alt", "top", "points", "model")):
            continue                                       # the file's own, as it was
        if was and was["name"] != name:                   # renamed on the map: the same one
            for x in lists[kind]:
                if x.get("name") == was["name"]:
                    x["name"] = name
        colour = {"color": p["color"]} if p.get("color") else {}
        if kind == "structures":
            put(kind, name, {"points": p.get("points") or [], "top": round(float(p["top"]) - h0, 3), **({"base": round(float(p["alt"]) - h0, 3)} if p.get("alt") is not None else {}), **colour},
                ("xy", "base", "points"))
        elif kind == "models":
            m = p["model"]
            put(kind, name, {"file": str(m.get("file") or ""), "lat": p["lat"], "lon": p["lon"], "alt": float(p.get("alt") or 0.0), "heading": m.get("heading") or 0,
                             "scale": m.get("scale") or 1, "up": m.get("up") or "z", **({} if m.get("site") else {"look": True}),
                             **({"clearance": m["clearance"]} if m.get("clearance") else {}), **colour}, ("east", "north", "up", "look", "clearance"))
        else:
            put(kind, name, {"lat": p["lat"], "lon": p["lon"], "alt": float(p["alt"])}, ("east", "north", "up"))
    if not used:
        raise BesideError("Nothing on the map belongs in a site file: a structure is a 3D model or an area with a top height, a point to inspect has the camera's mark (Places).")
    folder = os.path.dirname(_place(run))
    for m in lists["models"]:
        if os.path.dirname(str(m["file"])) == folder:     # beside it: by its name, so a folder copied whole still finds it
            m["file"] = os.path.basename(m["file"])
    doc = {**doc, **{k: v for k, v in lists.items() if v}}
    to = f"{_place(run)}.site.json"
    try:
        st_.clean(json.loads(json.dumps(doc)))
    except st_.SiteError as e:
        raise BesideError(f"The places cannot be written as a site: {e}") from e
    _write(to, doc)
    return {"file": to, "saved": len(used), "left": len(places) - len(used), "used": used, "places": st_.file_places(_read("site", to), to)}


def save_model(run, store, rid: str) -> Dict[str, Any]:
    """A model's data file to fill in beside the recording, its numbers those the recording itself carries (aero.*, inertia.*,
    mass...) - never made-up ones: they would be judged as his."""
    to = f"{_place(run)}.model.json"
    if found(run)["model"]:
        raise BesideError(f"There is a model file already: {os.path.basename(found(run)['model'] or '')}")
    with open(os.path.join(os.path.dirname(chain.__file__), "chain_model_template.json"), encoding="utf-8") as f:
        form = json.load(f)
    ids = [f"{rid}/{n}" for n in run.signals if chain.rp.bare(n).split(".")[0].lower() in chain.MODEL_GROUPS]
    known = chain.model_from_signals(ids, store.signal) if ids else {}
    got = 0

    def empty(v: Any, name: str) -> Any:
        nonlocal got
        if isinstance(v, dict):
            return {k: empty(x, f"{name}.{k}" if name else k) for k, x in v.items() if not k.startswith("_")}
        if isinstance(v, list):
            return []
        got += name in known
        return known.get(name)
    _write(to, {"_about": ABOUT, **empty(form, "")})
    return {"file": to, "filled": got}
