"""
What every picture and page of a map outside the app shares (app/scene3d.py draws them, in 3D): the tiles - the offline
basemap (app/basemap.py, no network) or, when the user has an online layer on, that layer's tiles ALREADY in the app's
tile cache (never fetched from here; a missing tile falls back to the offline one) - with their credits, the places, the
trail, the look set in the app, and the page's words.
"""
import io
import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np

from app import basemap, tiles
from svcore.decimate import path_thin

TILE = 256
LAT_MAX = 85.05112878
ATTRIB = {
    "offline": basemap.ATTRIBUTION,
    "land": "Drawn landscape, not a photo · " + basemap.ATTRIBUTION,       # WA-11 (app/natural.py)
    "osm": "© OpenStreetMap contributors",
    "esri": "Esri, HERE, Garmin, © OpenStreetMap contributors, GIS User Community",
    "light": "Esri, HERE, Garmin, © OpenStreetMap contributors, GIS User Community",
    "dark": "Esri, HERE, Garmin, © OpenStreetMap contributors, GIS User Community",
    "satellite": "Tiles © Esri — Esri, Maxar, Earthstar Geographics, GIS User Community",
    "satroads": "Tiles © Esri — Esri, Maxar, Earthstar Geographics, HERE, Garmin, © OpenStreetMap contributors, GIS User Community",
    "topo": "© OpenStreetMap contributors, SRTM | © OpenTopoMap (CC-BY-SA)",
}


# N10: the mark of a point aimed at in a picture - target ⊕ (P), impact ✕ (X), waypoint ◆ (D), command ◎ (o)
AIM_MARK = {"target": "P", "impact": "X", "waypoint": "D", "command": "s"}      # shapes: a ring is what is chosen (as the app's map, Globe3D)


def mx(lon):
    return (np.asarray(lon, dtype=np.float64) + 180.0) / 360.0


def my(lat):
    s = np.sin(np.radians(np.clip(np.asarray(lat, dtype=np.float64), -LAT_MAX, LAT_MAX)))
    return 0.5 - np.log((1 + s) / (1 - s)) / (4 * np.pi)


def _decimate(t: np.ndarray, *cols: np.ndarray, n: int = 3000):
    """About n samples of a track (t, lat, lon[, alt, ...]) to draw. PERF-1: thinned along the path by its
    position (lat, lon, alt), keeping every excursion (CLAUDE.md: no point left out of a picture) - a plain
    stride dropped a one-sample jump; other columns (attitude) are taken at the same samples."""
    if len(t) <= n:
        return (t, *cols)
    idx = path_thin(list(cols[:3]), n)
    return (t[idx], *(c[idx] for c in cols))


def page_places(geo: Dict) -> List[Dict]:
    """P7: the places a page or picture draws (the app sends its shown ones): cleaned (svcore/places.py), a
    point keeping the icon the app drew (an SVG data URL, small) for the offline pages."""
    from svcore.places import clean_all
    raw = [p for p in (geo.get("places") or []) if isinstance(p, dict)]
    imgs, nums = ({str(p.get("id")): p.get(k) for p in raw} for k in ("img", "num"))
    out = [p for p in clean_all(raw) if p["kind"] != "view" and not p.get("hidden")]
    for p in out:
        im = imgs.get(p["id"])
        if isinstance(im, str) and im.startswith("data:image/svg+xml") and len(im) < 8000:
            p["img"] = im
        n = nums.get(p["id"])
        if isinstance(n, int):                           # a report's departure: its number stands in its mark
            p["num"] = n
    return out


def page_look(geo: Dict) -> Dict:
    """P8: how the app's settings draw a map outside it - names shown, the track's width (px), units."""
    tw = geo.get("trackWidth")
    return {"names": geo.get("names") is not False, "trackWidth": float(tw) if isinstance(tw, (int, float)) and 0.5 <= tw <= 8 else 2.5,
            "units": "imperial" if geo.get("units") == "imperial" else "metric"}


def page_trail(geo: Dict) -> Dict:
    """The map's trail as the app's timeline row has it: absent = the whole track, 0 = from the start up to the time,
    seconds = the last ones, -1 = the object alone; `tailGhost` = the rest of the track faint."""
    tail = geo.get("tail")
    if not isinstance(tail, (int, float)) or isinstance(tail, bool) or not math.isfinite(tail):
        return {"tail": None, "tailGhost": False}
    return {"tail": -1.0 if tail < 0 else float(tail), "tailGhost": bool(geo.get("tailGhost"))}


def trail_slice(t: np.ndarray, at: int, tail: Optional[float]) -> slice:
    """The points of a track its trail holds, ending where the object is (`at`); the whole track with no trail set."""
    if tail is None:
        return slice(0, len(t))
    if tail < 0:
        return slice(at, at)
    k0 = 0 if tail == 0 else int(np.searchsorted(t, float(t[at]) - tail))
    return slice(min(k0, at), at + 1)


def _mine(base: str) -> bool:
    """M4: a layer of My maps that is still in the list."""
    from app import mymaps
    return mymaps.is_mine(base) and mymaps.get(base) is not None


def attribution_in(text: str, lang: str) -> str:
    """A3: the sources' credits in the page's language - their names as they are, the words around them translated."""
    if lang != "he":
        return text
    return text.replace("© OpenStreetMap contributors", "© התורמים של OpenStreetMap").replace("Tiles ©", "אריחים ©").replace("Drawn landscape, not a photo", "נוף מצויר, לא תצלום")


def attribution(src: str) -> str:
    src = src.replace("+photo", "")
    if src.startswith("my:"):
        from app import mymaps
        return mymaps.attribution(src)
    return ATTRIB.get(src, "")


def max_zoom(base: str) -> int:
    base = base.replace("+photo", "")
    if base in ("offline", "land"):
        return basemap.DEEP_ZOOM                  # A4: drawn sharp past its data's last level (tile_bytes)
    if base.startswith("my:"):
        from app import mymaps
        return mymaps.max_zoom(base)
    return tiles.SOURCES.get(base, {"max": 19})["max"]


# ---- tiles ---------------------------------------------------------------------------------------

def _cached_online(src: str, z: int, x: int, y: int) -> Optional[bytes]:
    """An online layer's tile only if it is already in the app's tile cache - never fetched here (Q9)."""
    if src.startswith("my:"):                                          # M4: an MBTiles file / the user's server's cache
        from app import mymaps
        return mymaps.cached_tile(src, z, x, y)
    if src in tiles.COMPOSITES:                                        # M2: the picture with its roads over it
        under_src, over_src = tiles.COMPOSITES[src]
        under = _cached_online(under_src, z, x, y)
        return tiles.compose(under, _cached_online(over_src, z, x, y)) if under else None
    s = tiles.SOURCES.get(src)
    if not s:
        return None
    path = os.path.join(tiles.CACHE, src, str(z), str(x), f"{y}.{s['ext']}")
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def tile_bytes(base: str, dark: bool, z: int, x: int, y: int) -> Tuple[Optional[bytes], str]:
    """(image bytes, the layer it came from): the chosen online layer from the cache, else the offline map. "land+photo": the
    drawn ground with the real photo that is on this computer over it (app/photo.py) - both said: "land+satellite"."""
    if base.endswith("+photo"):
        from app import photo
        data, src = tile_bytes(base[:-6], dark, z, x, y)
        if data:
            data, own = photo.over(data, z, x, y, dark)
            src += f"+{own}" if own else ""
        return data, src
    if base == "land":
        got = tiles.tile("offline_land_dark" if dark else "offline_land", z, x, y, deep=True)
        return (got[0] if got else None), "land"
    if base != "offline":
        data = _cached_online(base, z, x, y)
        if data:
            return data, base
    style = "offline_topo_dark" if dark else "offline_topo"
    got = tiles.tile(style, z, x, y, deep=True)                       # past zoom 14: drawn from the same data, sharp
    return (got[0] if got else None), "offline"


def _padded(bounds, frac=0.08, min_m=200.0):
    """The bounds with a margin, and at least a few hundred metres across (a point is still a map)."""
    s_, w_, n_, e_ = bounds
    dlat = max(n_ - s_, min_m / 111_320)
    dlon = max(e_ - w_, min_m / (111_320 * max(0.1, math.cos(math.radians((s_ + n_) / 2)))))
    cl, cn = (s_ + n_) / 2, (w_ + e_) / 2
    return (cl - dlat * (0.5 + frac), cn - dlon * (0.5 + frac), cl + dlat * (0.5 + frac), cn + dlon * (0.5 + frac))


def _image(data: bytes):
    from PIL import Image
    return np.asarray(Image.open(io.BytesIO(data)).convert("RGB"))


def _scale_len(m: float) -> float:
    """A round length (1, 2, 5 x 10^k metres) about a fifth of the view."""
    k = 10 ** math.floor(math.log10(max(m, 1e-6)))
    for f in (5, 2, 1):
        if f * k <= m:
            return f * k
    return k


# ---- standalone HTML ----------------------------------------------------------------------------

# The words of the offline map page (report_assets/scene3d.html, relation.js, mappage.css); the relation's words are the
# app's (i18n/mapsAnd3d.ts rel*).
PAGE_STRINGS = {
    "en": {"camera": "Camera", "camFree": "Free", "camCentre": "On the object",
           "trail": "Trail", "trailAll": "Whole track", "trailNone": "no trail", "trailStart": "from the start",
           "trailHint": "How much of each track is drawn behind its object: left - none, right - from the start; Whole track - all of it, what is still ahead too", "tcaGo": "Go to the closest moment",
           "camFreeHint": "Move the view yourself", "camCentreHint": "The camera stays on the chosen object: drag to turn around it, the wheel nearer or further - all the way to sitting on it",
           "object": "Object", "zin": "Zoom in", "zout": "Zoom out", "fit": "Fit all tracks", "moreCtl": "More", "zoomTo": "Zoom to: {what}", "above": "From above", "side": "From the side", "sideHint": "The whole track seen from its side, nearly level: its heights and the ground under it", "aboveHint": "The whole track from straight above, north up - again: at an angle", "theme": "Light / dark",
           "relation": "Relation", "relationHint": "Show / hide the relation box (reference and compared object)",
           "legendHint": "Click: hide / show on the map · Alt+click: only this one (again: all)",
           "ref": "Reference", "cmp": "Compared with", "swap": "Swap reference and compared", "hide": "Hide the box",
           "fold": "Fold the box", "unfold": "Unfold the box", "noTime": "— not both at this time —",
           "range": "Range", "horiz": "Horizontal", "dalt": "Δalt", "bearing": "Bearing", "relBearing": "Rel. bearing",
           "closure": "Closure", "tca": "Closest in", "hdgDiff": "Heading Δ", "time": "Time",
           "help3d": "Drag: turn · right-drag or Shift: move · wheel: zoom", "ex": "Heights",
           "noGl": "This browser cannot draw 3D (WebGL is off) - the picture shows the moment the page was made.",
           "coarse": "Only coarse heights here (one every {grid}) – allow the network or add elevation files in Settings for real relief.",
           "flat": "flat here – try ×2 or ×5", "nowhere": "Its place is not known: a plain ground, a square is {d}",
           "terrain": "terrain heights: one every {grid}",
           "agl": "above ground", "over": {"msl": "above the sea", "home": "above the start", "agl": "above the ground"},
           "guess": "Heights read as above the start (a guess)", "underSaid": "{p} % of {name} is under the ground we know (a grid of {d}), by up to {by}", "underMore": "and {n} more", "peakOver": "Highest: {h} above the ground", "peakPlain": "Highest: {h} above level 0", "crossMore": "+{n} more crossings", "overPlain": "above level 0", "aglCoarse": "above coarse terrain ({grid}), approximate", "groundCoarse": "coarse ground ({grid}), approximate",
           "notToScale": "Vehicles not to scale",
           "drawnGround": "Illustrated ground: houses, bridges, streets, fields, trees are not real",
           "display": "Display", "displayHint": "The flight display of the object the camera is on: attitude, speed, altitude, heading",
           "errs": "Error surface", "errsHint": "Between the two tracks of one vehicle (truth and a solution): coloured by their distance",
           "gs": "GS", "alt": "ALT",
           "profile": "Height profile", "profileHint": "The height of {name} and the ground under it along the track; the line is the time",
           "ground": "ground", "endAir": "The recording ends here, {h} up", "endAirOver": "The recording ends here, {h} above the ground", "endImpact": "Hit the ground at {v} m/s", "endCrash": "The log says: {x}", "events": "Events", "eventsHint": "The log's events on the tracks: mode changes, warnings, errors",
           "arrows": "Arrows", "arrowsHint": "{n}: the two signals (north, east) as arrows along its track",
           "notHere": "Not in this page: the video and the cockpit view - open the session in Signal Viewer for them.",
           # A3: the time's unit and the footer's line in the page's language
           "sec": "s", "none": "none", "gridOf": " (read from a height every {w})", "light": "light", "dark": "dark",
           "kinds": {"aircraft": "aircraft", "drone": "drone", "uav": "UAV", "ship": "ship", "vehicle": "vehicle", "missile": "missile", "target": "target"}, "ownModel": "from a file",
           "embedded3d": "Embedded: three.js r159 (MIT), the ground picture ({tex}), terrain {grid} x {grid}{step}, {n} tracks of at most {pts} points, models: {kinds}."},
    "he": {"camera": "מצלמה", "camFree": "חופשית", "camCentre": "על האובייקט",
           "trail": "שובל", "trailAll": "כל המסלול", "trailNone": "בלי שובל", "trailStart": "מההתחלה",
           "trailHint": "כמה מכל מסלול מצויר מאחורי האובייקט: שמאלה - כלום, ימינה - מההתחלה; כל המסלול - כולו, גם מה שעוד לפניו", "tcaGo": "לעבור לרגע הכי קרוב",
           "camFreeHint": "להזיז את התצוגה בעצמכם", "camCentreHint": "המצלמה נשארת על האובייקט שנבחר: גרירה מסובבת סביבו, הגלגלת מקרבת ומרחיקה - עד ישיבה עליו",
           "object": "אובייקט", "zin": "התקרבות", "zout": "התרחקות", "fit": "כל המסלולים", "moreCtl": "עוד", "zoomTo": "התקרבות אל: {what}", "above": "מלמעלה", "side": "מהצד", "sideHint": "כל המסלול מהצד שלו, כמעט בגובה העיניים: הגבהים שלו והקרקע שמתחתיו", "aboveHint": "כל המסלול ישר מלמעלה, הצפון למעלה - שוב: בזווית", "theme": "בהיר / כהה",
           "relation": "יחס", "relationHint": "הצגה / הסתרה של תיבת היחס (בסיס ומושווה)",
           "legendHint": "לחיצה: הסתרה / הצגה במפה · Alt+לחיצה: רק את זה (שוב: את כולם)",
           "ref": "בסיס", "cmp": "מושווה", "swap": "החלפת הבסיס והמושווה", "hide": "הסתרת התיבה",
           "fold": "קיפול התיבה", "unfold": "פתיחת התיבה", "noTime": "— לא שניהם בזמן הזה —",
           "range": "טווח", "horiz": "אופקי", "dalt": "Δגובה", "bearing": "כיוון", "relBearing": "כיוון יחסי",
           "closure": "קצב התקרבות", "tca": "הכי קרוב בעוד", "hdgDiff": "Δכיוון", "time": "זמן",
           "help3d": "גרירה: סיבוב · גרירה ימנית או Shift: הזזה · גלגלת: זום", "ex": "גבהים",
           "noGl": "הדפדפן הזה לא יכול לצייר תלת-ממד (WebGL כבוי) - התמונה מראה את הרגע שבו הדף נוצר.",
           "coarse": "כאן יש רק גבהים גסים (אחד כל {grid}) – אפשר רשת או הוסף קובצי גובה בהגדרות לתבליט אמיתי.",
           "flat": "שטוח כאן – נסה ×2 או ×5", "nowhere": "המקום לא ידוע: קרקע ריקה, צלע של משבצת היא {d}",
           "terrain": "גובהי קרקע: אחד כל {grid}",
           "agl": "מעל הקרקע", "over": {"msl": "מעל פני הים", "home": "מעל נקודת ההתחלה", "agl": "מעל הקרקע"},
           "guess": "הגבהים נקראים מעל נקודת ההתחלה (ניחוש)", "underSaid": "{p}% מ־{name} מתחת לקרקע שידועה לנו (רשת של {d}), עד {by}", "underMore": "ועוד {n}", "peakOver": "הכי גבוה: {h} מעל הקרקע", "peakPlain": "הכי גבוה: {h} מעל רמה 0", "crossMore": "ועוד {n} חציות", "overPlain": "מעל רמה 0", "aglCoarse": "מעל קרקע גסה ({grid}), בקירוב", "groundCoarse": "קרקע גסה ({grid}), בקירוב",
           "notToScale": "הכלים לא בקנה מידה",
           "drawnGround": "קרקע מאוירת: הבתים, הגשרים, הרחובות, השדות והעצים אינם אמיתיים",
           "display": "תצוגה", "displayHint": "תצוגת הטיסה של האובייקט שהמצלמה עליו: מצב, מהירות, גובה, כיוון",
           "errs": "משטח שגיאה", "errsHint": "בין שני המסלולים של כלי אחד (אמת ופתרון): צבוע לפי המרחק ביניהם",
           "gs": "מה\"ק", "alt": "גובה",
           "profile": "פרופיל גובה", "profileHint": "הגובה של {name} והקרקע מתחתיו לאורך המסלול; הקו הוא הזמן",
           "ground": "קרקע", "endAir": "ההקלטה נגמרת כאן, בגובה {h}", "endAirOver": "ההקלטה נגמרת כאן, {h} מעל הקרקע", "endImpact": "פגיעה בקרקע במהירות {v} מ׳/שנ׳", "endCrash": "הלוג אומר: {x}", "events": "אירועים", "eventsHint": "האירועים של היומן על המסלולים: החלפות מצב, אזהרות, שגיאות",
           "arrows": "חצים", "arrowsHint": "{n}: שני הסיגנלים (צפון, מזרח) כחצים לאורך המסלול שלו",
           "notHere": "לא בדף הזה: הווידאו ותצוגת תא הטייס - פתחו את הסשן ב-Signal Viewer כדי לראות אותם.",
           "sec": "ש'", "none": "אין", "gridOf": " (נקראה מגובה אחד כל {w})", "light": "בהירה", "dark": "כהה",
           "kinds": {"aircraft": "מטוס", "drone": "רחפן", "uav": "כטב\"ם", "ship": "ספינה", "vehicle": "רכב", "missile": "טיל", "target": "מטרה"}, "ownModel": "מקובץ",
           "embedded3d": "מוטמעים: three.js r159 (MIT), תמונת הקרקע ({tex}), קרקע {grid} x {grid}{step}, {n} מסלולים של עד {pts} נקודות, מודלים: {kinds}."},
}


def page_parts(page: str) -> str:
    """The shared parts of an offline map page: its stylesheet and the toolbar / relation box script."""
    def read(n):
        with open(os.path.join(os.path.dirname(__file__), "report_assets", n), encoding="utf-8") as f:
            return f.read()
    return page.replace("/*__PAGE_CSS__*/", read("mappage.css")).replace("/*__RELATION__*/", read("relation.js"))

def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
