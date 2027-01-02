"""What a map says of the largest gap between its tracks (MAP M4): which of them are one vehicle, what each is compared with, and svcore/track_gap.py's
facts of it. The same reference and the same number as app/run_nav.py, where the recording's own are on the map."""
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from app import run_nav
from app.objecttrack import altitude
from app.scene_geometry import _whole, one_vehicle
from svcore import chain_answer, reference as rf, track_gap
from svcore.time_axis import CLOCK, say_moment

MEASURED = ("truth", "receiver", "navigation")
Objects = List[Dict[str, Any]]


def _read(store, o: Dict[str, Any], own: Optional[Objects] = None) -> Optional[Dict[str, Any]]:
    """An object of the map as svcore reads one, with its track; None where it has no place. `own`: what its recording is found to have - the same one goes by its name there."""
    c = {"name": o["id"], "called": o.get("name"), "cls": o.get("cls") if o.get("cls") in MEASURED else "other", "pos": "lla", "picks": {k: {"id": o[k]} for k in ("lat", "lon")}}
    same = next((d for d in own or [] if d.get("cls") == c["cls"] and all((d["picks"].get(k) or {}).get("id") == o[k] for k in ("lat", "lon"))), None)
    if same:
        c.update(name=same["name"], called=None)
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


class _Run:
    """One recording of the map: those of its objects that are on it, and what the recording itself has (app/run_nav.py placed) - its receivers say when there was no fix and how
    much is much, on the map or not."""

    def __init__(self, store, rid: str, objects: Objects) -> None:
        self.rid, self.there = rid, rid in store.runs
        placed: Tuple[Objects, Callable[[str], Any]] = run_nav.placed(store, rid) if self.there else ([], store.signal)
        self.own, self._read = placed
        self.mine = [q for q in (_read(store, o, self.own) for o in objects) if q]
        if len({q["c"]["name"] for q in self.mine}) < len(self.mine):        # (one twice on the map: by what the map calls them)
            for q in self.mine:
                q["c"]["name"] = q["id"]
        self.ids = [f"{rid}/{n}" for n in store.get(rid).run.signals] if self.there else []
        self.made = {q["c"]["picks"][k]["id"]: (q["tr"][0], q["tr"][1 if k == "lat" else 2]) for q in self.mine for k in ("lat", "lon")}
        self.by = {q["c"]["name"]: q for q in self.mine}
        self.store = store

    def read(self, i: str) -> Any:
        return self.made[i] if i in self.made else self._read(i)

    def all_of(self, cls: str) -> Objects:
        """Of a class: the map's, then those the recording has beside them."""
        on = [q["c"] for q in self.mine if q["c"]["cls"] == cls]
        ids = {c["picks"]["lat"]["id"] for c in on}
        return on + [o for o in self.own if o.get("cls") == cls and o["picks"]["lat"]["id"] not in ids and o["name"] not in self.by]


def _runs(store, objects: Objects) -> Dict[str, _Run]:
    shown = [o for o in objects if not o.get("aim")]
    return {rid: _Run(store, rid, [o for o in shown if o["run"] == rid]) for rid in dict.fromkeys(o["run"] for o in shown)}


def asked(store, objects: Objects, reference: Optional[str] = None, compared: Optional[str] = None, limits: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """{gaps: `seen`, lost: `lost`}, the recordings read once."""
    runs = _runs(store, objects)
    return {"gaps": seen(store, objects, reference, compared, runs, limits) if len(objects) > 1 else [], "lost": lost(store, objects, runs)}


def seen(store, objects: Objects, reference: Optional[str] = None, compared: Optional[str] = None, runs: Optional[Dict[str, _Run]] = None, limits: Optional[Dict[str, float]] = None) -> List[Dict[str, Any]]:
    """`objects`: {id, run, lat, lon, alt, altRef, cls, aim}; `reference`, `compared`: the map's pair; `limits`: the page's Settings (run_nav.own_limit). The largest first:
    [{id, of, d, t, lat, lon, h, lag, scatter, far, often, then, go, shift, shared, sparse, upright, height}]; `of`: what it is compared with, None: the other solutions.
    Inside one recording it is the run's own answer (chain_answer.navigation: the reference, its kind, the judgement and the number are asked there)."""
    runs = runs if runs is not None else _runs(store, objects)
    have = [q for r in runs.values() for q in r.mine]
    rows: List[Dict[str, Any]] = []
    main = next((q for q in have if q["id"] == reference), None)
    said = set()

    def add(r: Dict[str, Any], kind: str, of: Objects, names: Dict[str, str], got: Optional[List[Dict[str, Any]]] = None, found: Any = None, own: Optional[float] = None) -> None:
        heights = {}
        for q in [r] + [q for q in of if _zero(r, q)]:
            if q.get("alt"):
                t, v, known = altitude(store, q["alt"])
                if known:
                    heights[q["c"]["name"]] = (np.asarray(t, dtype=np.float64), np.asarray(v, dtype=np.float64))
        for n in track_gap.gaps({"obj": r["c"], "track": r["tr"], "kind": kind, "why": None}, [(q["c"], q["tr"]) for q in of], heights, got, found, own):
            rows.append(_named({**n, "of": r["c"]["name"]}, names))
            said.add(frozenset((rows[-1]["id"], rows[-1]["of"])))
    for rid, run in runs.items():
        mine, by = run.mine, run.by
        names = {k: q["id"] for k, q in by.items()}
        want = run_nav.reference_of(store, rid) if run.there else None
        ref = rf.choose([q["c"] for q in mine], run.read, run.ids, next((q["c"]["name"] for q in mine if want in (q.get("name"), q["c"]["name"])), None) if want else None)
        navs = [q for q in mine if q["c"]["cls"] == "navigation" and q["c"] is not ref["obj"]]
        limit = run_nav.own_limit(store, rid, limits) if run.there else None
        if ref["obj"]:
            navs = navs or [q for q in mine if q["c"]["cls"] == "receiver" and ref["kind"] == "truth"]
            alone = bool(navs) and navs[0]["c"]["cls"] == "receiver"         # (a receiver against a truth, and no solution: itself what is looked at)
            found: Dict[str, Any] = {}
            a = chain_answer.navigation({"truths": [q["c"] for q in mine if q["c"]["cls"] == "truth"], "receivers": [] if alone else run.all_of("receiver"), "navigation": [q["c"] for q in navs],
                                         "reference": ref, "labels": store.labels, "own": limit, "found": found}, run.read, run.ids)
            for head in dict.fromkeys(n.get("of") or a["ref"] for n in a["nav"]):
                got = [n for n in a["nav"] if (n.get("of") or a["ref"]) == head]
                if head in by:                           # (what it goes with is not on the map: nothing is said of it)
                    add(by[head], a["kind"], [by[n["name"]] for n in got], names, got, found)
            continue
        other = main if main and main["run"] != rid and main["c"]["cls"] in MEASURED else next((q for q in have if q["c"]["cls"] == "truth" and q["run"] != rid), None)
        pairs = [q for q in navs if other and _pair(other, q)]
        if other and pairs:
            each = [other, *pairs]
            add({**other, "c": {**other["c"], "name": other["id"]}}, rf.kind_of(other["c"]["cls"], other is main), [{**q, "c": {**q["c"], "name": q["id"]}} for q in pairs], {q["id"]: q["id"] for q in each}, own=limit)
        navs = [q for q in navs if q not in pairs]
        g = rf.together([(q["c"], q["tr"]) for q in navs]) if len(navs) > 1 else None
        if g:
            at = g["odd"] or g["pair"][1]
            rows.append(_named({"name": at, "of": None if g["odd"] else g["pair"][0], "d": g["max"], "t": g["t"], "lag": 0.0, "scatter": None, "far": g["far"], "often": g["often"], "then": None, "go": next((f["t"] for f in g["far"] if f["of"] == g["often"]), g["t"]),
                                "shift": None, "shared": None, "sparse": False, "upright": False, "height": None}, names))
    two = next((q for q in have if q["id"] == compared), None)
    if main and two and frozenset((main["id"], two["id"])) not in said and "other" in (main["c"]["cls"], two["c"]["cls"]) and _pair(main, two):
        add({**main, "c": {**main["c"], "name": main["id"]}}, rf.kind_of(main["c"]["cls"], True), [{**two, "c": {**two["c"], "name": two["id"]}}], {q["id"]: q["id"] for q in (main, two)})      # (a person's own two, of no known kind, that go together)
    places = {q["id"]: q["tr"] for q in have}
    for n in rows:                                       # where the press leads: the gap that is named first
        t, lat, lon = places[n["id"]]
        n.update(lat=float(np.interp(n["go"], t, lat)), lon=float(np.interp(n["go"], t, lon)))
    return sorted(rows, key=track_gap.leads)


def _named(n: Dict[str, Any], names: Dict[str, str]) -> Dict[str, Any]:
    """A row by the map's ids instead of the recording's names."""
    return {**{k: v for k, v in n.items() if k != "name"}, "id": names[n["name"]], "of": n["of"] and names[n["of"]], "often": n["often"] and names[n["often"]], "far": [{**f, "of": names[f["of"]]} for f in n["far"]]}


def lost(store, objects: Objects, runs: Optional[Dict[str, _Run]] = None) -> Dict[str, List[List[float]]]:
    """When the vehicle of each solution had no receiver, as its recording says it (reference.losses): {id: [[from, to]]}."""
    out: Dict[str, List[List[float]]] = {}
    for run in (runs if runs is not None else _runs(store, objects)).values():
        navs = [q for q in run.mine if q["c"]["cls"] == "navigation"]
        if not run.there or not navs:
            continue
        truths = [(o, tr) for o, tr in ((o, rf.track(o, run.read)) for o in run.all_of("truth")) if tr]
        by = rf.losses([(q["c"], q["tr"]) for q in navs], run.all_of("receiver"), truths, run.read, run.ids, store.labels)
        for q in navs:
            t = q["tr"][0]
            mine = [[max(a, float(t[0])), min(b, float(t[-1]))] for a, b in by[q["c"]["name"]] if b > t[0] and a < t[-1]]
            if mine:
                out[q["id"]] = mine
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
           "largest": "Largest gap: {x}", "between": "between them {x}", "first": "after it {d}, at {t}", "last": "before it {d}, at {t}", "more": "{n} more", "late": "{d} if its clock is {s} s late", "early": "{d} if its clock is {s} s early", "shared": "in the {p} % of its time the two share",
           "sparse": "where {ref} has samples close enough: {p} % of the time", "scatter": "±{d} of it is {ref} itself", "lag": "its delay of {s} s taken out", "m": "{v} m", "s": "{v} s", "lost": "no GNSS, {s} s"},
    "he": {"said": "{name} {d} מ־{ref}, ב־{t}", "sideways": "{name} {d} הצידה מ־{ref}, ב־{t}", "height": "{name} {d} {way}{ref}, ב־{t} (הצידה {side})",
           "all": "{name} {d} {way}{ref} לאורך כל הדרך; הפער הגדול ביותר הצידה {side}, ב־{t}", "odd": "{name} {d} הצידה משאר הפתרונות, ב־{t}", "higher": "מעל ", "lower": "מתחת ל־",
           "largest": "הפער הגדול ביותר: {x}", "between": "ביניהן {x}", "first": "אחריו {d}, ב־{t}", "last": "לפניו {d}, ב־{t}", "more": "ועוד {n}", "late": "{d} אם השעון שלו מאחר ב־{s} שנ׳", "early": "{d} אם השעון שלו מקדים ב־{s} שנ׳", "shared": "ב־{p}% מהזמן שלו שבו יש את שניהם",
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
    far = run_nav.alone([{**f, "of": name_of(f["of"])} for f in sorted(g["far"], key=lambda f: f["of"] != g["often"])], lang, size, lambda t: ("\u05be" if lang == "he" else "") + at(t))
    if g["then"]:                                        # (the first or the last sample holds the number alone: what lasts is said beside it)
        far = [w[g["then"]["side"]].format(d=size(g["then"]["d"]), t=at(g["then"]["t"])), *far]
    if g["often"] and g["then"]:
        far = [far[1], far[0], *far[2:]]
    out = [far[0], w["between"].format(x=out[0]), *far[1:]] if g["often"] else out + far                  # (what comes again and again is said first)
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
    if not (g["often"] or g["height"] and g["height"]["all"] is not None):     # (what stands all along is not where it was largest)
        of[0] = w["largest"].format(x=of[0])
    return " · ".join(of) + ("; " + w["more"].format(n=len(gaps) - 1) if len(gaps) > 2 else "")
