"""
Templates: which open file goes into each slot, how well files fit, and a template's tabs with
real signal ids (T11b). The ONE implementation: the UI calls it through /api/templates/* and the
command line (batch reports) uses it directly.

A template is a set of tabs whose signals are stored by NAME together with the file SLOT they
come from ("File", or "Autopilot log" + "Telemetry"). It may include other templates (a
collection; slots with the same id are the same file). `runs` here are the run descriptions of
Store.list() / the UI: {id, path, format, signals: [{name, labels?}]}.

Built-in templates are data (builtin_templates.json). Some of them are "generators" (Quick look, Command and response,
Actuator effort, Frequency content, Compare open files, Many runs as an envelope, Position on the map): their tabs are
made from the files by the UI and handed to resolve() as extra tabs.
"""

import json
import os
import re
from typing import Dict, List, Optional, Set

from svcore.palette import TRACE_COLORS

ALL = "*all"                     # slot binding: every open file that has the signal
PALETTE = list(TRACE_COLORS)     # MR1: the app's palette (svcore/palette.py)

_BUILTIN = None


def builtin_templates() -> List[dict]:
    global _BUILTIN
    if _BUILTIN is None:
        with open(os.path.join(os.path.dirname(__file__), "builtin_templates.json"), encoding="utf-8") as f:
            _BUILTIN = json.load(f)
    return _BUILTIN


# ----------------------------------------------------------------------------- names
_UNIT = re.compile(r" \[[^\]]*\]$")
_INST = re.compile(r"^([^.[]+)\[\d+\]\.")


def bare(n: str) -> str:
    """Name without the unit and the instance number: "IMU[0].AccX [m/s/s]" -> "IMU.AccX"."""
    return _INST.sub(r"\1.", _UNIT.sub("", n))


class NameIndex:
    """A file's names: exact set + bare name -> first name in sorted order."""

    def __init__(self, names):
        self.exact = set(names)
        self.bare: Dict[str, str] = {}
        for n in names:
            k = bare(n)
            cur = self.bare.get(k)
            if cur is None or n < cur:
                self.bare[k] = n

    def match(self, wanted: str) -> Optional[str]:
        """Exact first, then loosely (no unit / instance); "A|B" tries A then B."""
        for alt in wanted.split("|"):
            if alt in self.exact:
                return alt
            hit = self.bare.get(bare(alt))
            if hit is not None:
                return hit
        return None


_ix_cache: Dict[tuple, NameIndex] = {}


def index_of(run: dict) -> NameIndex:
    names = tuple(s["name"] for s in run.get("signals", []))
    key = (run.get("id"), len(names), hash(names))
    ix = _ix_cache.get(key)
    if ix is None:
        if len(_ix_cache) > 64:
            _ix_cache.clear()
        ix = _ix_cache[key] = NameIndex(names)
    return ix


def match_signal(names: List[str], wanted: str) -> Optional[str]:
    return NameIndex(names).match(wanted)


def match_count(run: dict, names: List[str]) -> int:
    ix = index_of(run)
    return sum(1 for n in names if ix.match(n))


# ----------------------------------------------------------------------------- structure
def expand(t: dict, all_: List[dict], seen: Optional[Set[Optional[str]]] = None) -> dict:
    """A template with its included templates (recursively, each once; a loop is cut)."""
    seen = set() if seen is None else seen
    out = {"slots": list(t.get("slots") or []), "tabs": [{**x, "from": t.get("name", "")} for x in t.get("tabs") or []],
           "missing": [], "generators": [t] if t.get("generator") else []}
    seen.add(t.get("id"))
    for inc_id in t.get("includes") or []:
        inc = next((x for x in all_ if x.get("id") == inc_id), None)
        if inc is None:
            out["missing"].append(inc_id)
            continue
        if inc_id in seen:
            continue
        e = expand(inc, all_, seen)
        for s in e["slots"]:
            if not any(x["id"] == s["id"] for x in out["slots"]):
                out["slots"].append(s)
        out["tabs"] += e["tabs"]
        out["missing"] += e["missing"]
        out["generators"] += e["generators"]
    return out


def slot_of(slot: Optional[str], slots: List[dict]) -> str:
    return slot or (slots[0]["id"] if slots else "main")


def slot_names(slot_id: str, slots: List[dict], tabs: List[dict]) -> List[str]:
    """The signal names a slot asks for, over the given tabs (each once, in order)."""
    out: List[str] = []
    for tab in tabs:
        for p in tab.get("plots", []):
            out += [s["name"] for s in p.get("signals", []) if slot_of(s.get("slot"), slots) == slot_id]
            if p.get("xSignal") and slot_of(p.get("xSlot"), slots) == slot_id:
                out.append(p["xSignal"])
            for o in p.get("objects") or []:
                out += [r["name"] for r in (o.get("roles") or {}).values() if r and slot_of(r.get("slot"), slots) == slot_id]
    return list(dict.fromkeys(out))


def data_runs(runs: List[dict]) -> List[dict]:
    return [r for r in runs if r.get("format") != "derived"]


def base_name(p: str) -> str:
    return re.split(r"[\\/]", p or "")[-1] or p


def same_name_run(slot: dict, names: List[str], runs: List[dict], taken: Set[str]) -> Optional[dict]:
    """The open file with the same name as the one the slot was saved from (and some of its signals)."""
    if not slot.get("file"):
        return None
    want = slot["file"].lower()
    return next((r for r in data_runs(runs) if r["id"] not in taken and base_name(r.get("path", "")).lower() == want
                 and (not names or match_count(r, names) > 0)), None)


def auto_bind(e: dict, runs: List[dict], prefer: Optional[str] = None) -> Dict[str, str]:
    """A file for every slot: the same file as when saved, else the one with most of the slot's
    signals (a preferred format and `prefer` break ties), each file used once while others are left."""
    data = data_runs(runs)
    bind: Dict[str, str] = {}
    taken: Set[str] = set()
    for g in e["generators"]:
        if g.get("generator") in ("compare", "envelope"):           # every open file that has the signal
            bind[g["slots"][0]["id"]] = ALL
    names_of = {s["id"]: slot_names(s["id"], e["slots"], e["tabs"]) for s in e["slots"]}
    order = sorted(e["slots"], key=lambda s: -len(names_of[s["id"]]))         # stable, like the UI's sort
    for s in order:
        if s["id"] in bind:
            continue
        same = same_name_run(s, names_of[s["id"]], runs, taken)
        if same:
            bind[s["id"]] = same["id"]
            taken.add(same["id"])
    for s in order:
        if s["id"] in bind:
            continue
        names = names_of[s["id"]]
        best, best_score = None, -1.0
        for r in data:
            share = match_count(r, names) / len(names) if names else 0.5
            score = share + (0.25 if r.get("format") in (s.get("formats") or []) else 0) \
                + (0.3 if r["id"] == prefer else 0) - (1 if r["id"] in taken else 0)
            if score > best_score:
                best_score, best = score, r
        if best is not None and (best_score > 0 or not names):
            bind[s["id"]] = best["id"]
            taken.add(best["id"])
        else:
            bind[s["id"]] = ""
    return bind


def fit(t: dict, all_: List[dict], runs: List[dict]) -> Optional[float]:
    """0..1: how well the open files fit a template. None for a template made only of generators
    that look at the files' contents (the UI decides those: it knows the position roles)."""
    data = data_runs(runs)
    if not data:
        return 0.0
    e = expand(t, all_)
    if e["generators"] and not e["tabs"]:
        # objects / pairs / effort / envelope (CC15): the UI decides - it knows the position roles, the commanded /
        # measured pairs, the actuators' names and how many files share a signal
        return None if all(g.get("generator") in ("objects", "pairs", "effort", "envelope") for g in e["generators"]) else 1.0
    found = total = 0
    bind = auto_bind(e, runs)
    for s in e["slots"]:
        names = slot_names(s["id"], e["slots"], e["tabs"])
        b = bind.get(s["id"])
        runs_for = data if b == ALL else [r for r in data if r["id"] == b]
        total += len(names)
        found += max((match_count(r, _usable(r, s["id"], e, names)) for r in runs_for), default=0)
    return found / total if total else 0.0


def _usable(run: dict, slot_id: str, e: dict, names: List[str]) -> List[str]:
    """The slot's names that would be drawn from this file: an object without its position (lat and
    lon) is left out when the template opens (resolve), so its attitude roles must not make the
    template look fitting - "Flight on the map" was offered for a log with ATT and no GPS, and
    opening it said there was nothing to open."""
    dead: Set[str] = set()
    plain: Set[str] = set()
    for tab in e["tabs"]:
        for p in tab.get("plots", []):
            plain.update(x["name"] for x in p.get("signals", []) if slot_of(x.get("slot"), e["slots"]) == slot_id)
            if p.get("xSignal") and slot_of(p.get("xSlot"), e["slots"]) == slot_id:
                plain.add(p["xSignal"])
            for o in p.get("objects") or []:
                roles = o.get("roles") or {}
                mine = [r["name"] for r in roles.values() if r and slot_of(r.get("slot"), e["slots"]) == slot_id]
                pos = [roles.get(k) for k in ("lat", "lon")]
                if all(r and slot_of(r.get("slot"), e["slots"]) == slot_id for r in pos) \
                        and not all(match_count(run, [r["name"]]) for r in pos if r):
                    dead.update(mine)
    return [n for n in names if n not in dead or n in plain]


# what a map's Tools draw on it (and a plain 3D plot's own switches): kept as saved - frontend templates.ts OWN
MAP_LOOK = ("relief", "curtain", "attitudeTrack", "comesDown", "partsStill", "relLines", "relHidden", "relFolded", "errorSurface",
            "showProfile", "showReadout", "showEvents", "display", "mapUp", "xyzEqual", "xyzFlipZ", "ownBand", "clean", "showNames", "showRings")


def slot_report(e: dict, runs: List[dict]) -> List[dict]:
    """Per slot: the names it asks for and how many each open file has (the binding dialog)."""
    out = []
    for s in e["slots"]:
        names = slot_names(s["id"], e["slots"], e["tabs"])
        out.append({"id": s["id"], "names": len(names), "counts": {r["id"]: match_count(r, names) for r in data_runs(runs)}})
    return out


# ----------------------------------------------------------------------------- resolve
def changes(t: dict, all_: List[dict]) -> Dict[str, dict]:
    """NC2-A: the changes made in place on the files' signals when the template was saved (rad/s shown as rpm), by name -
    {name: transform}. The app makes them again (templateInputs.ts); the command line reads its lines and limits by them."""
    parts = [t] + [x for i in t.get("includes") or [] for x in all_ if x.get("id") == i]
    return {x["name"]: x["transform"] for p in parts for x in p.get("inputs") or [] if x.get("transform") and x.get("name")}


def resolve(t: dict, all_: List[dict], bind: Dict[str, str], runs: List[dict], chosen: Optional[List[int]] = None,
            extra_tabs: Optional[List[dict]] = None, made: Optional[Dict[str, str]] = None) -> dict:
    """A template's tabs with real signal ids for these files: what the UI turns into workspace
    tabs and the batch report draws. Plots with nothing found are dropped (named in `dropped`);
    `missing` lists names no bound file has. A signal colour is None when the template has none
    (or the name was found in several files): the caller picks one. `made` (US-1): the template's made signals that
    were made again for these files (recipe name -> signal id) - a plot's `made` lines are drawn for those, each where
    it stood among the plot's lines; the others are simply not there (the caller says which)."""
    e = expand(t, all_)
    tabs = [x for i, x in enumerate(e["tabs"]) if chosen is None or i in chosen] + list(extra_tabs or [])
    data = data_runs(runs)
    missing: Dict[str, None] = {}

    def ids(name: str, slot: Optional[str]) -> List[str]:
        b = bind.get(slot_of(slot, e["slots"]))
        files = data if b == ALL else [r for r in data if r["id"] == b]
        out = [f"{r['id']}/{hit}" for r in files for hit in [index_of(r).match(name)] if hit]
        if not out:
            missing[name.split("|")[0]] = None
        return out

    res: Dict[str, list] = {"tabs": [], "dropped": [], "missing": []}
    for tt in tabs:
        plots: List[dict] = []
        dropped_here = False
        blank, closed = 0, False
        for tp in tt.get("plots", []):
            if tp.get("cover"):                  # LY4: a cell under another plot's span - kept empty, so the cells stay put
                plots.append({"title": "", "mode": "time", "signals": [], "ylim": None, "cover": True})
                continue
            p = {"title": tp.get("title", ""), "mode": tp.get("mode") or "time", "signals": [], "ylim": tp.get("ylim"),
                 **{k: tp[k] for k in ("xyAlign", "fftWindow", "fftMethod", "fftLog", "fftFilters", "specN", "caption",
                                       # MT1 / N5: the map's own trail; N11: the attitude view's camera
                                       "tail", "tailGhost", "attAz", "attEl", "attRelative",
                                       # FI 3: a histogram's bins, a contour's bands, a spectrogram's range, the axes'
                                       # limits, where the names go - a prepared layout shows them as saved
                                       "histBins", "histNorm", "contourLevels", "specFmax", "xlim", "legend", "legendW", "byRecording",
                                       "rowSpan", "colSpan",                # LY4: a plot over several cells
                                       *MAP_LOOK)
                    if tp.get(k) is not None}}
            fo = tp.get("fftOrders")
            if isinstance(fo, dict) and fo.get("name"):     # FI 3: the order marks' speed signal, by name like any other
                rpm = ids(fo["name"], fo.get("slot"))
                if rpm:
                    p["fftOrders"] = {"sig": rpm[0], "unit": fo.get("unit") or "rpm",
                                      **({"blades": fo["blades"]} if fo.get("blades") else {})}
            if tp.get("xSignal"):
                xs = ids(tp["xSignal"], tp.get("xSlot"))
                p["xSignal"] = xs[0] if xs else None
            elif tp.get("xMade"):                      # NC2-A: the X of an X-Y plot is a made signal
                p["xSignal"] = (made or {}).get(tp["xMade"])
            for s in tp.get("signals", []):
                got = ids(s["name"], s.get("slot"))
                for sid in got:
                    one = len(got) == 1
                    p["signals"].append({"sig": sid, "color": s.get("color") if one else None, "width": s.get("width", 1.5),
                                         "scale": s.get("scale", 1), "offset": s.get("offset", 0), "state": s.get("state"),
                                         "tOffset": s.get("tOffset"), "label": s.get("label") if one else None,
                                         **({"limits": s["limits"]} if s.get("limits") else {}),
                                         **({"axis": "right"} if s.get("axis") == "right" else {}),
                                         **({"lineStyle": s["lineStyle"]} if s.get("lineStyle") else {})})
            for m in sorted(tp.get("made") or [], key=lambda x: x.get("at") if isinstance(x.get("at"), int) else 1 << 30):
                mid = (made or {}).get(m.get("name", ""))
                if not mid:
                    continue
                at = m.get("at") if isinstance(m.get("at"), int) else len(p["signals"])
                p["signals"].insert(min(max(at, 0), len(p["signals"])), {
                    "sig": mid, "color": m.get("color"), "width": m.get("width", 1.5), "scale": m.get("scale", 1),
                    "offset": m.get("offset", 0), "state": m.get("state"), "tOffset": m.get("tOffset"), "label": m.get("label"),
                    **({"limits": m["limits"]} if m.get("limits") else {}),
                    **({"axis": "right"} if m.get("axis") == "right" else {}),
                    **({"lineStyle": m["lineStyle"]} if m.get("lineStyle") else {})})
            for to in tp.get("objects") or []:
                roles = to.get("roles") or {}

                def role_of(r):
                    return (ids(r["name"], r.get("slot")) or [None])[0] if r else None

                def role(k):
                    return role_of(roles.get(k))
                lat, lon = role("lat"), role("lon")
                if not lat or not lon:                       # an object without its position is left out
                    continue
                p.setdefault("objects", []).append({
                    "name": to.get("name", ""), "kind": to.get("kind") or "aircraft", "color": to.get("color"), "lat": lat, "lon": lon,
                    **{k: role(k) for k in ("alt", "yaw", "pitch", "roll", "qw", "qx", "qy", "qz")},
                    **{k: to.get(k) for k in ("angleUnit", "altRef", "trail", "size")},
                    # N5: the class, the track's look and a motion attitude, when the template has them
                    **{k: to[k] for k in ("cls", "track", "attitudeSource", "altGuess", "minSpeed", "aim", "kindSet", "hidden", "model",
                                          "key", "aimFrom", "attitudeFrom") if to.get(k) is not None},   # N10: aim
                    # its velocity and the two signals drawn as arrows, by name as its position (one not here: without it)
                    **((lambda v: {"vel": v} if v[0] and v[1] else {})([role_of(r) for r in [*to["vel"], None][:3]]) if isinstance(to.get("vel"), list) and len(to["vel"]) >= 2 else {}),
                    **((lambda n, e: {"vecN": n, "vecE": e} if n and e else {})(role_of(to["vecN"]), role_of(to["vecE"])) if to.get("vecN") and to.get("vecE") else {}),
                    # UR2: the track coloured by a signal (a flight mode, a speed): {"trackColor": "state", "colorSig": {"name": ...}}
                    **({"trackColor": to["trackColor"], "colorSig": role_of(to["colorSig"])}
                       if to.get("trackColor") in ("state", "value") and isinstance(to.get("colorSig"), dict) and role_of(to["colorSig"]) else {})})
            # which of the objects the map compares, follows, aims from: by the objects' keys in this plot - only those that are here
            here = {o.get("key") for o in p.get("objects") or [] if o.get("key")}
            for o in p.get("objects") or []:
                for k in ("aimFrom", "attitudeFrom"):
                    if k in o and o[k] not in here:
                        del o[k]
            refs = tp.get("refs") if isinstance(tp.get("refs"), dict) else {}
            got_refs = {**{k: refs[k] for k in ("primary", "follow") if refs.get(k) in here},
                        **({"related": rel} if (rel := [k for k in refs.get("related") or [] if k in here]) else {}),
                        **{k: refs[k] for k in ("camera", "place") if refs.get(k)}}
            if got_refs and here:
                p["refs"] = got_refs
            keep = any(not x.get("state") for x in p["signals"]) or (p["mode"] == "geo" and p.get("xSignal") and p["signals"]) \
                or p.get("objects")
            # NC2-A: a cell left empty when it was saved has nothing to leave out - never named as such. It stays an empty
            # cell where the template says so (`empty`); one of an older version closes up, as it did
            empty = not any(tp.get(k) for k in ("signals", "made", "objects", "xSignal", "xMade"))
            if keep or (empty and tp.get("empty")):
                plots.append(p)
                blank += empty
            elif empty:
                closed = True
            else:
                dropped_here = True
                res["dropped"].append(f"{tt.get('name', '')} › {tp.get('title', '')}")
        if dropped_here or closed:               # LY4: the plots close up - the spans and their empty cells go
            plots = [{k: v for k, v in p.items() if k not in ("rowSpan", "colSpan")} for p in plots if not p.get("cover") and (p["signals"] or p.get("objects"))]
        if sum(not p.get("cover") for p in plots) <= (0 if dropped_here or closed else blank):
            continue
        lanes = [i for ln in tt.get("lanes") or [] for i in ids(ln["name"], ln.get("slot"))[:2]]
        rows = max(1, -(-len(plots) // tt.get("cols", 1))) if len(plots) < len(tt.get("plots", [])) else tt.get("rows", 1)
        res["tabs"].append({"name": tt.get("name", ""), "rows": rows, "cols": tt.get("cols", 1),
                            "rowSizes": tt.get("rowSizes") if rows == tt.get("rows") else None, "colSizes": tt.get("colSizes"),
                            "linkX": tt.get("linkX", True), "linkY": tt.get("linkY"), **({"runLine": tt["runLine"]} if tt.get("runLine") else {}), "sharedStates": lanes or None, "plots": plots})
    res["missing"] = list(missing)
    return res


def fill_colors(resolved: dict) -> dict:
    """Give every signal without a colour one from the palette, per plot (batch reports; the UI
    uses its own next-colour rule)."""
    for tab in resolved["tabs"]:
        for p in tab["plots"]:
            used = {s["color"] for s in p["signals"] if s["color"]}
            free = [c for c in PALETTE if c not in used] or PALETTE
            k = 0
            for s in p["signals"]:
                if not s["color"]:
                    s["color"] = free[k % len(free)]
                    k += 1
    return resolved
