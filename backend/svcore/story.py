"""P10 (2026-11-12): Story mode - the moments of a flight that matter, each as one plain sentence with its number.

``moments(objects, events, pair, places, units, lang)`` -> ``[{t, kind, title, text, object, level}]``:

- the marks the page already has (the log's errors and warnings, health findings, the user's notes) ->
  ``kind: "event"``;
- from the reference object's track: ``takeoff`` / ``landing`` (the height above the ground crossing 5 m and
  staying on that side for 3 s), ``highest``, ``fastest`` (ground speed over 1 s), ``steepest`` (the largest
  bank, when over 30°), passing within 200 m of a place (``place``);
- for the pair: ``largest_error`` when it is one vehicle (median distance under 20 m - truth and a navigation
  solution), else ``closest`` and ``farthest``.

Rules: a moment within 3 s of a stronger one is dropped (error > warning > finding > note > largest
error > closest > takeoff / landing > the rest); at most 12, the strongest kept; sorted by time. Every sentence
states only what was computed. English and Hebrew in the table below. Pure numpy."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import reference as rf
from svcore.holes import holes, inside

MAX_MOMENTS = 12
GAP_S = 3.0

# strength: lower is stronger
RANK = {"error": 0, "warning": 1, "finding": 2, "note": 3, "largest_error": 4, "closest": 5, "takeoff": 6, "landing": 6,
        "farthest": 7, "highest": 7, "fastest": 7, "steepest": 7, "place": 7}

WORDS: Dict[str, Dict[str, Any]] = {
    "en": {
        "takeoff": ("Takeoff", "{a} leaves the ground at {t}."),
        "landing": ("Landing", "{a} is back on the ground at {t}."),
        "highest": ("Highest", "{a} reaches {alt} above sea level ({agl} above the ground)."),
        "highest_coarse": ("Highest", "{a} reaches {alt} above sea level (above coarse terrain, a height every {step}: about {agl})."),
        "highest_noagl": ("Highest", "{a} reaches {alt} above sea level."),
        "highest_plain": ("Highest", "{a} reaches {alt} above the level its heights are counted from."),
        "fastest": ("Fastest", "{a} at {v} over the ground."),
        "steepest": ("Steepest bank", "{a} banks {roll}° to the {side}."),
        "largest_error": ("Largest error", "{b} is {d} {dir} of {a}, over the ground{late}."),
        "closest": ("Closest", "{a} and {b} are {d} apart."),
        "farthest": ("Farthest apart", "{a} and {b} are {d} apart."),
        "place": ("Over {p}", "{a} passes {d} from {p}."),
        "left": "left", "right": "right",
        "dirs": ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"],
    },
    "he": {
        "takeoff": ("המראה", "{a} עוזב את הקרקע ב־{t}."),
        "landing": ("נחיתה", "{a} חוזר לקרקע ב־{t}."),
        "highest": ("הכי גבוה", "{a} מגיע ל־{alt} מעל פני הים ({agl} מעל הקרקע)."),
        "highest_coarse": ("הכי גבוה", "{a} מגיע ל־{alt} מעל פני הים (מעל קרקע גסה, גובה כל {step}: בערך {agl})."),
        "highest_noagl": ("הכי גבוה", "{a} מגיע ל־{alt} מעל פני הים."),
        "highest_plain": ("הכי גבוה", "{a} מגיע ל־{alt} מעל הרמה שממנה נספרים הגבהים שלו."),
        "fastest": ("הכי מהיר", "{a} במהירות {v} מעל הקרקע."),
        "steepest": ("הטיה הכי חדה", "{a} מוטה {roll}° {side}."),
        "largest_error": ("השגיאה הכי גדולה", "{b} נמצא {d} {dir} ל־{a}, במרחק אופקי{late}."),
        "closest": ("הכי קרוב", "{a} ו־{b} במרחק {d} זה מזה."),
        "farthest": ("הכי רחוק", "{a} ו־{b} במרחק {d} זה מזה."),
        "place": ("מעל {p}", "{a} עובר במרחק {d} מ־{p}."),
        "left": "שמאלה", "right": "ימינה",
        "dirs": ["צפונית", "צפון-מזרחית", "מזרחית", "דרום-מזרחית", "דרומית", "דרום-מערבית", "מערבית", "צפון-מערבית"],
    },
}


UNITS_HE = {"m": "מ׳", "km": "ק״מ", "ft": "רגל", "NM": "מייל ימי", "kt": "קשר", "m/s": "מ׳/שנ׳"}        # (as the app's: frontend/src/i18n/held.ts)


def fmt_dist(m: float, units: str = "metric", lang: str = "en") -> str:
    """The pages' and the app's formatter, in Python (relation.js svDist / mapDefaults.fmtDistance)."""
    return _said(_dist(m, units), lang)


def _said(s: str, lang: str) -> str:
    num, u = s.split(" ", 1)
    return "\u2067\u2066%s\u2069 %s\u2069" % (num, UNITS_HE[u]) if lang == "he" else s


def _dist(m: float, units: str) -> str:
    a = abs(m)
    if units == "imperial":
        return f"{m / 1852:.2f} NM" if a >= 1852 else f"{m / 0.3048:.0f} ft"
    return f"{m / 1000:.{1 if a >= 10000 else 2}f} km" if a >= 1000 else f"{m:.{0 if a >= 100 else 1}f} m"


def fmt_speed(v: float, units: str = "metric", lang: str = "en") -> str:
    return _said(f"{v * 1.943844:.0f} kt" if units == "imperial" else f"{v:.1f} m/s", lang)


def fmt_clock(t: float, t0: float) -> str:
    s = max(0.0, t - t0)
    return f"{int(s // 60):02d}:{int(s % 60):02d}"


def _local(lat: np.ndarray, lon: np.ndarray, lat0: float, lon0: float):
    k = math.pi / 180 * 6371008.8
    return (lon - lon0) * k * math.cos(math.radians(lat0)), (lat - lat0) * k


LATE = {"en": " (its delay of {s} s taken out)", "he": " (אחרי הורדת האיחור שלו, {s} שניות)"}      # (app/run_nav.py "less")
ALONE = {"en": (" One sample of {of} stands alone, {d} off.", " {n} samples of {of} stand alone, up to {d} off."), "he": (" דגימה אחת של {of} עומדת לבדה, {d} משם.", " {n} דגימות של {of} עומדות לבדן, עד {d} משם.")}      # (... "alone")


def _gap(P: Dict, S: Dict, t: np.ndarray, lat: np.ndarray, lon: np.ndarray) -> Optional[Tuple[float, float, float, float, float, List[Dict[str, Any]]]]:
    """Where the solution went farthest from the reference: (when, m, m east, m north, its delay taken out, s, the samples that stand alone beside it). None: too few samples to say."""
    ts, sla, slo = (np.asarray(S[k], dtype=float) for k in ("t", "lat", "lon"))
    ok = np.isfinite(ts) & np.isfinite(sla) & np.isfinite(slo)
    if ok.sum() <= 2:
        return None
    a, b = [t, lat, lon], [ts[ok], sla[ok], slo[ok]]
    got = rf.compare({"obj": {"name": "reference"}, "track": a, "kind": rf.kind_of(P.get("cls") or "truth")}, [({"name": "solution"}, b)])["nav"]
    if not got:
        return None
    at, late = got[0]["t"], got[0].get("lag") or 0.0
    (ea, na), (eb, nb) = (_local(np.array([np.interp(x, q[0], q[1])]), np.array([np.interp(x, q[0], q[2])]), float(a[1][0]), float(a[2][0])) for q, x in ((a, at - late), (b, at)))
    return at, got[0]["max"], float(eb[0] - ea[0]), float(nb[0] - na[0]), late, got[0]["far"]


def _at(t: np.ndarray, v: np.ndarray, tq: np.ndarray) -> np.ndarray:
    ok = np.isfinite(v)
    if ok.sum() < 2:
        return np.full(len(tq), np.nan)
    out = np.interp(tq, t[ok], v[ok])
    out[(tq < t[ok][0]) | (tq > t[ok][-1]) | inside(holes(t, v), tq)] = np.nan      # (nothing is known of it inside a hole)
    return out


def _speed(t: np.ndarray, e: np.ndarray, n: np.ndarray, window: float = 1.0) -> np.ndarray:
    """Ground speed over about `window` seconds around each sample."""
    if len(t) < 2:
        return np.full(len(t), np.nan)
    lo = np.searchsorted(t, t - window / 2)
    hi = np.minimum(len(t) - 1, np.searchsorted(t, t + window / 2, side="right") - 1)
    dt = t[hi] - t[lo]
    with np.errstate(invalid="ignore", divide="ignore"):
        v = np.hypot(e[hi] - e[lo], n[hi] - n[lo]) / dt
    v[~(dt > 0)] = np.nan
    return v


COARSE_M = 1_000.0                   # ground heights further apart than this (m) say nothing of a runway


def _left_and_back(t: np.ndarray, alt: np.ndarray, e: np.ndarray, n: np.ndarray) -> List[tuple]:
    """Takeoff and landing without a ground to measure from (its known heights are kilometres apart): from the height it stood at
    before it left, and to the one it stands at in the end. One that is moving where the recording begins (ends) has none."""
    ok = np.isfinite(alt) & np.isfinite(e) & np.isfinite(n)
    if ok.sum() < 10:
        return []
    out: List[tuple] = []
    for kind, near in (("takeoff", t <= t[0] + 3.0), ("landing", t >= t[-1] - 3.0)):
        q = near & ok
        if q.sum() < 2 or max(float(np.ptp(x[q])) for x in (alt, e, n)) > 3.0:
            continue
        cr = [c for c in _crossings(t, alt - float(np.median(alt[q]))) if c[1] == kind]
        out += cr[:1] if kind == "takeoff" else cr[-1:]
    return out


def _crossings(t: np.ndarray, agl: np.ndarray, level: float = 5.0, hold: float = 3.0) -> List[tuple]:
    """(t, "takeoff" | "landing") where the height above the ground crosses `level` and stays on its new
    side for `hold` seconds (a bounce on the runway is not a takeoff)."""
    out: List[tuple] = []
    ok = np.isfinite(agl)
    if ok.sum() < 3:
        return out
    above = agl > level
    state = None
    i = 0
    n = len(t)
    while i < n:
        if not ok[i]:
            i += 1
            continue
        if state is None:
            state = bool(above[i])
            i += 1
            continue
        if bool(above[i]) != state:
            j = i
            while j < n and (not ok[j] or bool(above[j]) != state) and t[j] - t[i] < hold:
                j += 1
            if j >= n or t[j] - t[i] >= hold:
                state = bool(above[i])
                out.append((float(t[i]), "takeoff" if state else "landing"))
                i = j
                continue
        i += 1
    return out


def moments(objects: Sequence[Dict], events: Sequence[Dict] = (), pair: Optional[Dict] = None, places: Sequence[Dict] = (),
            units: str = "metric", lang: str = "en") -> List[Dict]:
    """`objects`: [{name, t, lat, lon, alt (m above sea level, or None), ground (or None), step (how far
    apart the heights behind `ground` are, m), roll (deg, or None)}];
    `events`: [{t, text, level}]; `pair`: {primary, secondary} by name (default: the first two objects);
    `places`: point places [{name, lat, lon}]."""
    W = WORDS["he" if lang == "he" else "en"]
    objs = [o for o in objects if o.get("t") is not None and len(o["t"]) > 1]
    out: List[Dict] = []
    t0 = min((float(np.nanmin(np.asarray(o["t"], dtype=float))) for o in objs), default=0.0)
    for e in events:
        try:
            te = float(e["t"])
        except (KeyError, TypeError, ValueError):
            continue
        if not math.isfinite(te):
            continue
        lvl = str(e.get("level")) if e.get("level") in ("error", "warning", "finding", "note") else "note"
        text = str(e.get("text") or "")[:160]
        out.append({"t": te, "kind": "event", "title": text, "text": text, "object": (pair or {}).get("primary"), "level": lvl, "_rank": RANK[lvl]})

    names = [o["name"] for o in objs]
    pname = (pair or {}).get("primary") if (pair or {}).get("primary") in names else (names[0] if names else None)
    sname = (pair or {}).get("secondary") if (pair or {}).get("secondary") in names and (pair or {}).get("secondary") != pname else \
        next((n for n in names if n != pname), None)
    P = next((o for o in objs if o["name"] == pname), None)

    def make(at: float, kind: str, words: str, obj: Optional[str], **kw: Any) -> Dict:
        title, text = W[words]
        if lang == "he":                                 # a name keeps its own direction
            kw = {q: "\u2068%s\u2069" % x if q in ("a", "b", "p") else x for q, x in kw.items()}
        return {"t": float(at), "kind": kind, "title": title.format(**kw), "text": text.format(**kw), "object": obj,
                "level": "info", "_rank": RANK[kind]}

    def add(at: float, kind: str, words: str, obj: Optional[str], **kw: Any) -> None:
        out.append(make(at, kind, words, obj, **kw))

    def add_peak(v: np.ndarray, kind: str, words: str, obj: Optional[str], fmt) -> None:
        """An extreme, with its near-equal rivals (within 2 %, 5 s apart) as stand-ins when a stronger moment is
        within 3 s of it (a figure-eight is as fast at each crossing)."""
        ok = np.isfinite(v)
        if not ok.any():
            return
        order = np.argsort(-np.where(ok, v, -np.inf))
        top = float(v[order[0]])
        picks: List[int] = []
        for k in order[:2000]:
            if not ok[k] or v[k] < top - 0.02 * abs(top):
                break
            if all(abs(t[k] - t[j]) > 5 for j in picks):
                picks.append(int(k))
            if len(picks) >= 4:
                break
        ms = [make(t[k], kind, words, obj, **fmt(k)) for k in picks]
        ms[0]["_alts"] = ms[1:]
        out.append(ms[0])

    if P is not None:
        t = np.asarray(P["t"], dtype=float)
        lat, lon = np.asarray(P["lat"], dtype=float), np.asarray(P["lon"], dtype=float)
        good = np.isfinite(lat) & np.isfinite(lon)
        if good.sum() > 2:
            lat0, lon0 = float(np.nanmean(lat[good])), float(np.nanmean(lon[good]))
            e, n = _local(lat, lon, lat0, lon0)
            alt = np.asarray(P["alt"], dtype=float) if P.get("alt") is not None else None
            g = np.asarray(P["ground"], dtype=float) if P.get("ground") is not None else None
            agl = alt - g if alt is not None and g is not None else None
            coarse = float(P.get("step") or 0) > COARSE_M
            if alt is not None and agl is not None:
                for tc, kind in (_left_and_back(t, alt, e, n) if coarse else _crossings(t, agl)):
                    add(tc, kind, kind, pname, a=pname, t=fmt_clock(tc, t0))
            if alt is not None and np.isfinite(alt).any():
                with_agl = agl is not None and bool(np.isfinite(agl).any())
                add_peak(alt, "highest", ("highest_coarse" if coarse else "highest") if with_agl else "highest_plain" if P.get("plain") else "highest_noagl", pname,
                         lambda k: {"a": pname, "alt": fmt_dist(float(alt[k]), units, lang), "agl": fmt_dist(float(agl[k]), units, lang) if agl is not None else "",
                                    "step": fmt_dist(float(P.get("step") or 0), units, lang)})
            v = _speed(t, e, n)
            add_peak(v, "fastest", "fastest", pname, lambda k: {"a": pname, "v": fmt_speed(float(v[k]), units, lang)})
            if P.get("roll") is not None:
                roll = np.asarray(P["roll"], dtype=float)
                if np.isfinite(roll).any():
                    k = int(np.nanargmax(np.abs(np.where(np.isfinite(roll), roll, 0))))
                    if abs(roll[k]) > 30:
                        add(t[k], "steepest", "steepest", pname, a=pname, roll=f"{abs(roll[k]):.0f}", side=W["right"] if roll[k] > 0 else W["left"])
            for pl in places:
                try:
                    plat, plon = float(pl["lat"]), float(pl["lon"])
                except (KeyError, TypeError, ValueError):
                    continue
                pe, pn = _local(np.array([plat]), np.array([plon]), lat0, lon0)
                d = np.hypot(e - pe[0], n - pn[0])
                near = d < 200
                if near.any():
                    k = int(np.nanargmin(np.where(near, d, np.inf)))
                    add(t[k], "place", "place", pname, a=pname, p=str(pl.get("name") or ""), d=fmt_dist(float(d[k]), units, lang))
            S = next((o for o in objs if o["name"] == sname), None)
            if S is not None:
                ts = np.asarray(S["t"], dtype=float)
                slat, slon = _at(ts, np.asarray(S["lat"], dtype=float), t), _at(ts, np.asarray(S["lon"], dtype=float), t)
                se, sn = _local(slat, slon, lat0, lon0)
                dz = np.zeros(len(t))
                if alt is not None and S.get("alt") is not None:
                    dz = _at(ts, np.asarray(S["alt"], dtype=float), t) - alt
                    dz = np.where(np.isfinite(dz), dz, 0.0)
                d = np.sqrt((se - e) ** 2 + (sn - n) ** 2 + dz ** 2)
                if np.isfinite(d).sum() > 2:
                    if float(np.nanmedian(d)) < 20:                 # one vehicle: the solution against the truth
                        # over the ground, and the one number of the app (reference.compare): the line over the map, the map and the film say the same
                        its = _gap(P, S, t[good], lat[good], lon[good])
                        at, far, de, dn, late, lone = its if its else (0.0, 0.0, 0.0, 0.0, 0.0, [])
                        # (under a metre on a flight of kilometres is no moment of it: 0.4 m was told of a shot that missed by 87)
                        if far and far >= min(1.0, 1e-4 * float(np.nansum(np.hypot(np.diff(e), np.diff(n))))):
                            b = (math.degrees(math.atan2(de, dn)) + 360) % 360
                            add(at, "largest_error", "largest_error", sname, a=pname, b=sname, d=fmt_dist(far, units, lang),
                                dir=W["dirs"][int((b + 22.5) // 45) % 8], late=LATE["he" if lang == "he" else "en"].format(s=f"{late:.2g}") if late else "")
                            for who in dict.fromkeys(q["of"] for q in lone):              # (samples that stand alone are not in the number: said, as the line over the map says them)
                                mine = [q for q in lone if q["of"] == who]
                                k = sum(q["n"] for q in mine)
                                out[-1]["text"] += ALONE["he" if lang == "he" else "en"][k > 1].format(n=k, of=("\u2068%s\u2069" if lang == "he" else "%s") % (pname if who == "reference" else sname), d=fmt_dist(mine[0]["d"], units, lang))
                    else:
                        k = int(np.nanargmin(d))
                        add(t[k], "closest", "closest", sname, a=pname, b=sname, d=fmt_dist(float(d[k]), units, lang))
                        k = int(np.nanargmax(d))
                        add(t[k], "farthest", "farthest", sname, a=pname, b=sname, d=fmt_dist(float(d[k]), units, lang))

    # the strongest first: a weaker moment within GAP_S of a kept one is dropped; at most MAX_MOMENTS
    out.sort(key=lambda m: (m["_rank"], m["t"]))
    kept: List[Dict] = []
    for m in out:
        for c in [m] + m.pop("_alts", []):
            if not any(abs(c["t"] - k["t"]) < GAP_S for k in kept):    # kept ones are as strong or stronger
                kept.append(c)
                break
        if len(kept) >= MAX_MOMENTS:
            break
    kept.sort(key=lambda m: m["t"])
    for m in kept:
        m.pop("_rank", None)
        m.pop("_alts", None)
        m["t"] = round(m["t"], 3)
    return kept
