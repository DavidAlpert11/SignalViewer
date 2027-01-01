"""What a map says of the largest gap between its tracks (MAP M4): which of them are one vehicle, what each is compared with, and svcore/track_gap.py's
facts of it. The same reference and the same number as app/run_nav.py, where the recording's own are on the map."""
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.objecttrack import altitude
from app.run_nav import alone, reference_of
from app.scene_geometry import _whole, one_vehicle
from svcore import reference as rf, track_gap
from svcore.time_axis import CLOCK, say_moment

MEASURED = ("truth", "receiver", "navigation")


def _read(store, o: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """An object of the map as svcore reads one, with its track; None where it has no place."""
    c = {"name": o["id"], "called": o.get("name"), "cls": o.get("cls") if o.get("cls") in MEASURED else "other", "pos": "lla", "picks": {k: {"id": o[k]} for k in ("lat", "lon")}}
    try:
        tr = rf.track(c, store.signal)
    except KeyError:                                     # (its file was closed)
        return None
    if tr is None:
        return None
    if np.abs(tr[1]).max() > 90 or np.abs(tr[2]).max() > 180:        # MAVLink's whole numbers
        tr = [tr[0], tr[1] / 1e7, tr[2] / 1e7]
    return {**o, "c": c, "tr": tr}


def _pair(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """One vehicle: two sources of one recording, or two that go together (the map's own rule)."""
    both = [{"t": o["tr"][0], "lat": o["tr"][1], "lon": o["tr"][2], "alt": np.zeros(len(o["tr"][0])), "one_of": o["c"]["cls"] in MEASURED, "paper": o.get("paper")} for o in (a, b)]
    return (a["run"] == b["run"] and both[0]["one_of"] and both[1]["one_of"]) or one_vehicle(*both)


def _zero(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """Are the two heights above one zero that is known: the sea, or the start of one recording?"""
    ra, rb = a.get("altRef") or "msl", b.get("altRef") or "msl"
    return bool(a.get("alt") and b.get("alt")) and ra == rb and (ra == "msl" or (ra == "home" and a["run"] == b["run"]))


def seen(store, objects: List[Dict[str, Any]], reference: Optional[str] = None, compared: Optional[str] = None) -> List[Dict[str, Any]]:
    """`objects`: {id, run, lat, lon, alt, altRef, cls, aim}; `reference`, `compared`: the map's pair. The farthest first:
    [{id, of, d, t, lat, lon, h, lag, scatter, far, shift, shared, sparse, upright, height}]; `of`: what it is compared with, None: the other solutions."""
    have = [q for q in (_read(store, o) for o in objects if not o.get("aim")) if q]
    by: Dict[str, List[Dict[str, Any]]] = {}
    for q in have:
        by.setdefault(q["run"], []).append(q)
    asked: List[Tuple[Dict[str, Any], str, Dict[str, Any]]] = []         # (what it is compared with, as what, the solution)
    rows: List[Dict[str, Any]] = []
    main = next((q for q in have if q["id"] == reference), None)
    for run, mine in by.items():
        ids = [f"{run}/{n}" for n in store.get(run).run.signals] if run in store.runs else []
        want = reference_of(store, run) if run in store.runs else None
        got = rf.choose([q["c"] for q in mine], store.signal, ids, next((q["id"] for q in mine if q.get("name") == want), None) if want else None)
        ref = next((q for q in mine if q["c"] is got["obj"]), None)
        navs = [q for q in mine if q["c"]["cls"] == "navigation" and q is not ref]
        if ref:
            own = {} if got["asked"] else rf.own_reference(ref["c"], [(q["c"], q["tr"]) for q in mine])
            by_id = {q["id"]: q for q in mine}
            for q in navs or [x for x in mine if x["c"]["cls"] == "receiver" and ref["c"]["cls"] == "truth"]:
                asked.append((by_id[own.get(q["id"], ref["c"])["name"]], got["kind"], q))
            continue
        other = main if main and main["run"] != run and main["c"]["cls"] in MEASURED else next((q for q in have if q["c"]["cls"] == "truth" and q["run"] != run), None)
        for q in list(navs):
            if other and _pair(other, q):
                asked.append((other, "truth" if other["c"]["cls"] == "truth" else "gnss" if other["c"]["cls"] == "receiver" else "chosen", q))
                navs.remove(q)
        g = rf.together([(q["c"], q["tr"]) for q in navs]) if len(navs) > 1 else None
        if g:
            at = next(q for q in navs if q["id"] == (g["odd"] or g["pair"][1]))
            rows.append({"id": at["id"], "of": None if g["odd"] else g["pair"][0], "d": g["max"], "t": g["t"], "lag": 0.0, "scatter": None, "far": g["far"], "shift": None, "shared": None, "sparse": False, "upright": False, "height": None})
    two = next((q for q in have if q["id"] == compared), None)
    if main and two and not any({r["id"], q["id"]} == {main["id"], two["id"]} for r, _k, q in asked) and "other" in (main["c"]["cls"], two["c"]["cls"]) and _pair(main, two):
        asked.append((main, "chosen", two))                                # (a person's own two, of no known kind, that go together)
    for ref_id in dict.fromkeys(r["id"] for r, _k, _q in asked):
        of = [(r, k, q) for r, k, q in asked if r["id"] == ref_id]
        r, kind = of[0][0], of[0][1]
        heights = {}
        for q in [r] + [q for _r, _k, q in of if _zero(r, q)]:
            if q.get("alt"):
                t, v, known = altitude(store, q["alt"])
                if known:
                    heights[q["id"]] = (np.asarray(t, dtype=np.float64), np.asarray(v, dtype=np.float64))
        kind = "gnss" if kind == "precise" else kind
        rows += [{**n, "id": n.pop("name"), "of": ref_id} for n in track_gap.gaps({"obj": r["c"], "track": r["tr"], "kind": "truth" if kind == "chosen" else kind, "why": None}, [(q["c"], q["tr"]) for _r, _k, q in of], heights)]
    places = {q["id"]: q for q in have}
    for n in rows:
        q, h = places[n["id"]], n["height"]
        at = h["t"] if h and h["all"] is None else n["t"]            # where the press leads: the gap that is named first
        n.update(lat=float(np.interp(at, q["tr"][0], q["tr"][1])), lon=float(np.interp(at, q["tr"][0], q["tr"][2])))
    return sorted(rows, key=lambda n: -n["d"])


def lost(store, objects: List[Dict[str, Any]]) -> Dict[str, List[List[float]]]:
    """When each solution went on with no receiver, as its recording says it (reference.lost_fixes): {id: [[from, to]]}."""
    out: Dict[str, List[List[float]]] = {}
    for run in dict.fromkeys(o["run"] for o in objects if o.get("cls") == "navigation" and not o.get("aim")):
        if run not in store.runs:
            continue
        from app.reportparts import detect_objects
        rcv = [c for c in detect_objects(store, [run]) if c.get("cls") == "receiver" and c.get("pos") == "lla" and not c.get("aim")]
        spans = rf.lost_fixes([f"{run}/{n}" for n in store.get(run).run.signals], store.signal, rcv, store.labels)
        for o in objects if spans else []:
            if o["run"] != run or o.get("cls") != "navigation" or o.get("aim"):
                continue
            q = _read(store, o)
            mine = [[max(a, float(q["tr"][0][0])), min(b, float(q["tr"][0][-1]))] for a, b in spans if b > q["tr"][0][0] and a < q["tr"][0][-1]] if q else []
            if mine:
                out[o["id"]] = mine
    return out


def lost_words(objs: List[Dict[str, Any]], lang: str) -> List[Dict[str, Any]]:
    """How long the longest stretch with no receiver was, written once on the report's map (globe/lost.ts): scene_data's objects, as its `said` is."""
    out: List[Dict[str, Any]] = []
    for o in objs:
        long = max(o.get("lost") or [], key=lambda q: q[1] - q[0], default=None)
        if long and not o.get("hidden") and not any(abs(q["from"] - long[0]) < 1 for q in out):
            at = {k: round(float(np.interp(sum(long) / 2, o["t"], o[k])), 1) for k in ("e", "n", "u")}
            out.append({"kind": "lost", "from": long[0], **at, "text": [W["he" if lang == "he" else "en"]["lost"].format(s=round(long[1] - long[0]))], "color": o["color"]})
    return out


# ---- the words: the page's own are frontend/src/components/globe/gap.ts; tests/gap_words.json holds the two to one wording

W: Dict[str, Dict[str, str]] = {
    "en": {"said": "{name} {d} from {ref}, at {t}", "sideways": "{name} {d} sideways from {ref}, at {t}", "height": "{name} {d} {way} {ref}, at {t} (sideways {side})",
           "all": "{name} {d} {way} {ref} all along; the largest gap sideways {side}, at {t}", "odd": "{name} {d} sideways from the other solutions, at {t}", "higher": "higher than", "lower": "lower than",
           "largest": "Largest gap: {x}", "more": "{n} more", "late": "{d} if its clock is {s} s late", "early": "{d} if its clock is {s} s early", "shared": "in the {p} % of its time the two share",
           "sparse": "where {ref} has samples close enough: {p} % of the time", "scatter": "±{d} of it is {ref} itself", "lag": "its delay of {s} s taken out", "m": "{v} m", "s": "{v} s", "lost": "no GNSS, {s} s"},
    "he": {"said": "{name} {d} מ־{ref}, ב־{t}", "sideways": "{name} {d} הצידה מ־{ref}, ב־{t}", "height": "{name} {d} {way}{ref}, ב־{t} (הצידה {side})",
           "all": "{name} {d} {way}{ref} לאורך כל הדרך; הפער הגדול ביותר הצידה {side}, ב־{t}", "odd": "{name} {d} הצידה משאר הפתרונות, ב־{t}", "higher": "מעל ", "lower": "מתחת ל־",
           "largest": "הפער הגדול ביותר: {x}", "more": "ועוד {n}", "late": "{d} אם השעון שלו מאחר ב־{s} שנ׳", "early": "{d} אם השעון שלו מקדים ב־{s} שנ׳", "shared": "ב־{p}% מהזמן שלו שבו יש את שניהם",
           "sparse": "היכן שהדגימות של {ref} צפופות מספיק: {p}% מהזמן", "scatter": "±{d} מזה הם של {ref} עצמו", "lag": "אחרי הורדת האיחור שלו, {s} שנ׳", "m": "{v} מ׳", "s": "{v} שנ׳", "lost": "בלי GNSS, {s} שנ׳"}}


def _size(v: float, units: str, lang: str) -> str:
    from app.departures import num
    return _whole(abs(v), units, lang) if units == "imperial" or abs(v) >= 1000 else W["he" if lang == "he" else "en"]["m"].format(v=num(abs(v)))


def parts(g: Dict[str, Any], name_of: Any, units: str = "metric", lang: str = "en") -> List[str]:
    """One solution's words: the lasting gap, then each fact it must not be read without (gap.ts gapParts)."""
    lang = "he" if lang == "he" else "en"
    w, h = W[lang], g.get("height")
    iso = lambda s: "\u2068%s\u2069" % s                                                                 # noqa: E731
    size = lambda v: _size(v, units, lang)                                                               # noqa: E731
    at = lambda t: say_moment(t) if CLOCK[0] <= t < CLOCK[1] else w["s"].format(v=f"{t:.6g}")                # noqa: E731
    secs = lambda s: f"{abs(s):.2g}"                                                                     # noqa: E731
    k = {"name": iso(name_of(g["id"])), "ref": iso(name_of(g["of"])) if g["of"] else "", "d": size(g["d"]), "t": at(g["t"]), "side": size(g["d"])}
    if not g["of"]:
        out = [w["odd"].format(**k)]
    elif h:
        k.update(way=w["higher" if h["max"] > 0 else "lower"])
        out = [w["all"].format(**{**k, "d": size(h["all"])}) if h["all"] is not None else w["height"].format(**{**k, "d": size(h["max"]), "t": at(h["t"])})]
    else:
        out = [w["said" if g["upright"] else "sideways"].format(**k)]
    out += alone([{**f, "of": name_of(f["of"])} for f in g["far"]], lang, size, lambda t: ("\u05be" if lang == "he" else "") + at(t))
    if g["shift"]:
        out.append(w["late" if g["shift"]["s"] > 0 else "early"].format(d=size(g["shift"]["left"]), s=secs(g["shift"]["s"])))
    if g["shared"] is not None:
        out.append(w["sparse" if g["sparse"] else "shared"].format(p=round(100 * g["shared"]), **k))
    if g["scatter"] and g["scatter"] >= 0.1 * g["d"]:
        out.append(w["scatter"].format(ref=k["ref"], d=size(g["scatter"])))
    if g["lag"]:
        out.append(w["lag"].format(s=secs(g["lag"])))
    return out


def line(gaps: List[Dict[str, Any]], name_of: Any, units: str = "metric", lang: str = "en") -> str:
    """The whole line: the largest with its facts, the second where there are two, else how many more (gap.ts gapLine)."""
    if not gaps:
        return ""
    w, g = W["he" if lang == "he" else "en"], gaps[0]
    said = [parts(q, name_of, units, lang) for q in gaps[:2 if len(gaps) == 2 else 1]]
    if len(said) == 2 and len(said[1]) == 1 and not gaps[1]["height"] and (gaps[1]["of"], gaps[1]["upright"]) == (g["of"], g["upright"]):      # nothing more has to be said of the second: its size alone
        said[1] = [said[1][0].split("\u2069", 1)[0] + "\u2069 " + _size(gaps[1]["d"], units, lang)]
    of = ["; ".join(x) for x in said]
    if not (g["height"] and g["height"]["all"] is not None):     # (what stands all along is not where it was largest)
        of[0] = w["largest"].format(x=of[0])
    return " · ".join(of) + ("; " + w["more"].format(n=len(gaps) - 1) if len(gaps) > 2 else "")
