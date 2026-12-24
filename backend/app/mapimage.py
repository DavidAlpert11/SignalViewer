"""
L11: a map plot's objects drawn by the server - a PNG / SVG (the map's ⋯ menu, PDF / Word / PNG reports)
and a standalone interactive HTML map (the ⋯ menu, HTML reports). Its own module (not report.py): the
export route and the three report builders all call it, and report.py is already the plots' module.

What is drawn: the offline basemap (app/basemap.py, no network) - or, when the user has an online layer
on, that layer's tiles ALREADY in the app's tile cache (never fetched from here; a missing tile falls back to
the offline one); each object's track in its colour; its marker and name at the cursor time (else its last
point); a legend, a scale bar, a north arrow and the attribution line (always, for every layer used).

The spec (from the UI's plotSpec): {"mode": "geo", "title", "geo": {"objects": [{"name", "color", "lat",
"lon", "alt"?}], "base": "offline" | "osm" | ..., "cursor": t | null, "bounds": [s, w, n, e] | null}}.
"""
import base64
import io
import json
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
AIM_MARK = {"target": "P", "impact": "X", "waypoint": "D", "command": "o"}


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
    imgs = {str(p.get("id")): p.get("img") for p in raw}
    out = [p for p in clean_all(raw) if p["kind"] != "view" and not p.get("hidden")]
    for p in out:
        im = imgs.get(p["id"])
        if isinstance(im, str) and im.startswith("data:image/svg+xml") and len(im) < 8000:
            p["img"] = im
    return out


def page_look(geo: Dict) -> Dict:
    """P8: how the app's settings draw a map outside it - names shown, the track's width (px), units."""
    tw = geo.get("trackWidth")
    return {"names": geo.get("names") is not False, "trackWidth": float(tw) if isinstance(tw, (int, float)) and 0.5 <= tw <= 8 else 2.5,
            "units": "imperial" if geo.get("units") == "imperial" else "metric"}


def _model_rings(p: Dict) -> List[List[List[float]]]:
    """[lat, lon] rings of a model place's outline, or [] (no model, or a file that is missing / broken: the plain point
    is drawn - a report must not fail on it)"""
    m = p.get("model")
    if not m:
        return []
    try:
        from svcore import mesh
        v, f = mesh.load_cached(m["file"])
        rings = mesh.footprint(mesh.place(v, m["heading"], m["scale"], m["up"]), f)
    except (mesh.MeshError, OSError, ValueError, KeyError):
        return []
    kn = math.degrees(1.0 / 6371008.8)
    ke = kn / max(math.cos(math.radians(p["lat"])), 1e-9)
    return [[[p["lat"] + n * kn, p["lon"] + e * ke] for e, n in r] for r in rings]


def _draw_places(ax, places: List[Dict], scale: float, ink: str, paper: str) -> None:
    """P7: the places on a flat picture - lines / areas, and points as a marker with the name."""
    for p in places:
        col = p.get("color") or "#d29922"
        if p.get("points"):
            la = [q[0] for q in p["points"]] + ([p["points"][0][0]] if p["kind"] == "area" else [])
            lo = [q[1] for q in p["points"]] + ([p["points"][0][1]] if p["kind"] == "area" else [])
            X, Y = mx(np.asarray(lo)), my(np.asarray(la))
            if p["kind"] == "area":
                ax.fill(X, Y, color=col, alpha=0.45 if p.get("top") is not None else 0.2, zorder=1.5, lw=0)   # a body reads as solid
            ax.plot(X, Y, color=col, lw=1.6 * scale, zorder=1.6)
            k = len(p["points"]) // 2
            x0, y0 = float(mx(p["points"][k][1])), float(my(p["points"][k][0]))
        elif _model_rings(p):                      # a 3D model: its outline seen from above, as strong as a body
            rings = _model_rings(p)
            for r in rings:
                X, Y = mx(np.asarray([q[1] for q in r] + [r[0][1]])), my(np.asarray([q[0] for q in r] + [r[0][0]]))
                ax.fill(X, Y, color=col, alpha=0.45, zorder=1.5, lw=0)
                ax.plot(X, Y, color=col, lw=1.6 * scale, zorder=1.6)
            x0, y0 = float(mx(p["lon"])), float(my(p["lat"]))
        else:
            x0, y0 = float(mx(p["lon"])), float(my(p["lat"]))
            ax.plot([x0], [y0], marker="v", ms=8 * scale, mfc=col, mec=paper, mew=1.2 * scale, zorder=4)
        ax.annotate(p["name"], (x0, y0), xytext=(6 * scale, 6 * scale), textcoords="offset points", fontsize=7.5 * scale,
                    color=ink, zorder=4.5, bbox=dict(boxstyle="round,pad=0.15", fc=paper, ec="none", alpha=0.7))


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


def map_data(store, spec: Dict) -> Dict:
    """The objects' tracks (decimated, finite points only), their markers at the cursor and the bounds."""
    from svcore.analysis import align_to
    geo = spec.get("geo") or {}
    objs: List[Dict] = []
    for o in geo.get("objects") or []:
        tl, la = store.signal(o["lat"])
        _, lo = store.signal(o["lon"])
        tl = np.asarray(tl, dtype=np.float64)
        la = np.asarray(la, dtype=np.float64)
        lo = np.asarray(lo, dtype=np.float64)
        n = min(len(la), len(lo), len(tl))
        tl, la, lo = tl[:n], la[:n], lo[:n]
        al = None
        if o.get("alt"):
            ta, aa = store.signal(o["alt"])
            al = align_to(tl, np.asarray(ta, dtype=np.float64), aa, "linear")
        ok = np.isfinite(la) & np.isfinite(lo) & (np.abs(la) <= 90) & (np.abs(lo) <= 180)
        if not ok.any():
            continue
        cols = [tl[ok], la[ok], lo[ok]] + ([al[ok]] if al is not None else [])
        d = _decimate(*cols)
        objs.append({"name": str(o.get("name") or ""), "color": str(o.get("color") or "#3d8bfd"), "hidden": bool(o.get("hidden")),
                     "track": o.get("track") if o.get("track") in ("dash", "points") else None,
                     "aim": o.get("aim") if o.get("aim") in AIM_MARK else None,
                     "t": d[0], "lat": d[1], "lon": d[2], "alt": d[3] if al is not None else None})
    if not objs:
        raise ValueError("The map has no object with a position to draw.")
    shown = [o for o in objs if not o["hidden"]] or objs      # P6: Fit leaves hidden objects out
    b = geo.get("bounds")
    if b and len(b) == 4 and all(isinstance(v, (int, float)) for v in b):
        s_, w_, n_, e_ = (float(v) for v in b)
    else:
        lat_all = np.concatenate([o["lat"] for o in shown])
        lon_all = np.concatenate([o["lon"] for o in shown])
        s_, n_, w_, e_ = float(lat_all.min()), float(lat_all.max()), float(lon_all.min()), float(lon_all.max())
    cur = geo.get("cursor")
    for o in objs:
        k = len(o["t"]) - 1 if cur is None else int(np.clip(np.searchsorted(o["t"], float(cur)), 0, len(o["t"]) - 1))
        o["at"] = k
    base = str(geo.get("base") or "offline")
    # IN1: a map of a site (a structure tens of metres across) may ask for a smaller least span than a flight's 200 m
    span = geo.get("minSpan")
    return {"minSpan": float(span) if isinstance(span, (int, float)) and 10 <= span <= 200 else 200.0,
            "title": spec.get("title") or "", "objects": objs, "bounds": (s_, w_, n_, e_), "cursor": cur,
            "base": base if base in ATTRIB or _mine(base) else "offline", "pair": {"primary": geo.get("primary"), "secondary": geo.get("secondary")},
            "places": page_places(geo), **page_look(geo), **page_trail(geo)}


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
    if src.startswith("my:"):
        from app import mymaps
        return mymaps.attribution(src)
    return ATTRIB.get(src, "")


def max_zoom(base: str) -> int:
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
    """(image bytes, the layer it came from): the chosen online layer from the cache, else the offline map."""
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


def _zoom_for(bounds, width_px: int, max_zoom: int = basemap.MAX_ZOOM) -> int:
    s_, w_, n_, e_ = bounds
    span = max(float(mx(e_) - mx(w_)), float(my(s_) - my(n_)), 1e-9)
    z = int(math.floor(math.log2(width_px / (span * TILE))))
    return max(1, min(max_zoom, z))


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


# ---- PNG / SVG ----------------------------------------------------------------------------------

def render(mdata: Dict, fmt: str = "png", theme: str = "light", scale: float = 1.0, size=(9.0, 6.0)) -> bytes:
    """The map as a PNG (or SVG): tiles, tracks, markers at the cursor, legend, scale bar, north arrow, attribution."""
    from app.report import _pyplot
    plt = _pyplot()
    dark = theme == "dark"
    ink, paper = ("#e6edf3", "#151b23") if dark else ("#1f2a36", "#ffffff")
    dpi = int(110 * scale)
    fig = plt.figure(figsize=size, dpi=dpi, facecolor=paper)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_axis_off()
    s_, w_, n_, e_ = _padded(mdata["bounds"], min_m=mdata.get("minSpan", 200.0))
    x0, x1, y0, y1 = float(mx(w_)), float(mx(e_)), float(my(n_)), float(my(s_))
    # keep the figure's aspect: widen the shorter side
    W, H = size[0] * dpi, size[1] * dpi
    if (x1 - x0) / (y1 - y0) < W / H:
        c = (x0 + x1) / 2; half = (y1 - y0) * W / H / 2; x0, x1 = c - half, c + half
    else:
        c = (y0 + y1) / 2; half = (x1 - x0) * H / W / 2; y0, y1 = c - half, c + half
    z = max(1, min(max_zoom(mdata["base"]),
                   int(math.floor(math.log2(W / ((x1 - x0) * TILE))))))
    used = set()
    n = 2 ** z
    for tx in range(int(math.floor(x0 * n)), int(math.floor(x1 * n)) + 1):
        for ty in range(max(0, int(math.floor(y0 * n))), min(n - 1, int(math.floor(y1 * n))) + 1):
            data, src = tile_bytes(mdata["base"], dark, z, tx % n, ty)
            if not data:
                continue
            used.add(src)
            ax.imshow(_image(data), extent=(tx / n, (tx + 1) / n, (ty + 1) / n, ty / n), interpolation="bilinear", zorder=0)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    # tracks, then the markers and names at the cursor
    for o in mdata["objects"]:
        if o.get("hidden"):
            continue                                   # P6: a hidden object is not drawn
        X, Y = mx(o["lon"]), my(o["lat"])
        if o.get("aim"):
            # N10: a point aimed at - each position it held (faint), the one in force at the cursor marked by its kind
            keep = np.r_[True, (np.diff(X) != 0) | (np.diff(Y) != 0)]
            ax.plot(X[keep], Y[keep], ls="none", marker="o", ms=5 * scale, mfc="none", mec=o["color"], alpha=0.55, zorder=3, label=o["name"])
            k = o["at"]
            ax.plot([X[k]], [Y[k]], ls="none", marker=AIM_MARK[o["aim"]], ms=11 * scale, mfc=paper, mec=o["color"], mew=2 * scale, zorder=5)
            if mdata.get("names", True):
                ax.annotate(o["name"], (X[k], Y[k]), xytext=(8 * scale, 5 * scale), textcoords="offset points", fontsize=8 * scale,
                            color=ink, zorder=6, bbox=dict(boxstyle="round,pad=0.2", fc=paper, ec="none", alpha=0.75))
            continue
        tw = mdata.get("trackWidth", 2.5) / 2.5          # P8: the track's width (2.5 px = as before)
        k = o["at"]
        tr = trail_slice(o["t"], k, mdata.get("tail"))   # the trail set in the app: only that part, the rest faint if asked
        if mdata.get("tail") is not None and mdata.get("tailGhost"):
            ax.plot(X, Y, color=o["color"], lw=1.2 * scale * tw, alpha=0.3, zorder=2, solid_capstyle="round")
        ax.plot(X[tr], Y[tr], color=paper, lw=3.2 * scale * tw, alpha=0.7, zorder=2, solid_capstyle="round")
        ax.plot(X[tr], Y[tr], color=o["color"], lw=1.8 * scale * tw, zorder=3, label=o["name"], solid_capstyle="round")
        ax.plot([X[k]], [Y[k]], marker="o", ms=7 * scale, mfc=o["color"], mec=paper, mew=1.5 * scale, zorder=5)
        if mdata.get("names", True):                       # P8: Names on the Map
            ax.annotate(o["name"], (X[k], Y[k]), xytext=(7 * scale, 5 * scale), textcoords="offset points", fontsize=8 * scale,
                        color=ink, zorder=6, bbox=dict(boxstyle="round,pad=0.2", fc=paper, ec="none", alpha=0.75))
    _draw_places(ax, mdata.get("places") or [], scale, ink, paper)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y1, y0)
    leg = ax.legend(loc="upper left", fontsize=8 * scale, framealpha=0.85, facecolor=paper, edgecolor="none")
    for txt in leg.get_texts():
        txt.set_color(ink)
    # scale bar (metres at the view's middle latitude), north arrow, attribution
    lat_mid = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y0 + y1) / 2))))
    m_per_unit = 40_075_016.686 * math.cos(math.radians(lat_mid))
    L = _scale_len((x1 - x0) * m_per_unit / 5)
    bx, by = x0 + (x1 - x0) * 0.04, y0 + (y1 - y0) * 0.93
    ax.plot([bx, bx + L / m_per_unit], [by, by], color=ink, lw=2.5 * scale, zorder=7)
    ax.text(bx, by - (y1 - y0) * 0.015, f"{L / 1000:g} km" if L >= 1000 else f"{L:g} m", color=ink, fontsize=8 * scale, zorder=7)
    nx, ny = x0 + (x1 - x0) * 0.95, y0 + (y1 - y0) * 0.08
    ax.annotate("N", xy=(nx, ny), xytext=(nx, ny + (y1 - y0) * 0.07), ha="center", color=ink, fontsize=10 * scale, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color=ink, lw=1.5 * scale), zorder=7)
    att = " · ".join(a for a in (attribution(s) for s in sorted(used or {"offline"})) if a)
    fig.text(0.995, 0.005, att, ha="right", va="bottom", fontsize=6 * scale, color=ink,
             bbox=dict(boxstyle="square,pad=0.2", fc=paper, ec="none", alpha=0.75))
    if mdata.get("title"):
        fig.text(0.5, 0.985, mdata["title"], ha="center", va="top", fontsize=11 * scale, color=ink, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.3", fc=paper, ec="none", alpha=0.75))
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, facecolor=paper)
    plt.close(fig)
    return buf.getvalue()


# ---- standalone HTML ----------------------------------------------------------------------------

# The words of the offline map pages - the 2D map and the 3D view share their toolbar and relation box
# (report_assets/relation.js, mappage.css); the relation's words are the app's (i18n/mapsAnd3d.ts rel*).
PAGE_STRINGS = {
    "en": {"camera": "Camera", "camFree": "Free", "camCentre": "On the object",
           "trail": "Trail", "trailAll": "Whole track", "trailNone": "no trail", "trailStart": "from the start",
           "trailHint": "How much of each track is drawn behind its object: left - none, right - from the start; Whole track - all of it, what is still ahead too", "tcaGo": "Go to the closest moment",
           "camFreeHint": "Move the view yourself", "camCentreHint": "The camera stays on the chosen object: drag to turn around it, the wheel nearer or further - all the way to sitting on it",
           "object": "Object", "zin": "Zoom in", "zout": "Zoom out", "fit": "Fit all tracks", "theme": "Light / dark",
           "relation": "Relation", "relationHint": "Show / hide the relation box (reference and compared object)",
           "legendHint": "Click: hide / show on the map · Alt+click: only this one (again: all)",
           "ref": "Reference", "cmp": "Compared with", "swap": "Swap reference and compared", "hide": "Hide the box",
           "fold": "Fold the box", "unfold": "Unfold the box", "noTime": "— not both at this time —",
           "range": "Range", "horiz": "Horizontal", "dalt": "Δalt", "bearing": "Bearing", "relBearing": "Rel. bearing",
           "closure": "Closure", "tca": "Closest in", "hdgDiff": "Heading Δ", "time": "Time",
           "help": "Drag: move · wheel: zoom", "help3d": "Drag: turn · right-drag or Shift: move · wheel: zoom", "ex": "Heights",
           "noGl": "This browser cannot draw 3D (WebGL is off) - the picture shows the moment the page was made.",
           "coarse": "Only coarse heights here ({grid} grid) – allow the network or add elevation files in Settings for real relief.",
           "flat": "flat here – try ×2 or ×5", "terrain": "terrain: {grid} grid",
           "agl": "above ground",
           "display": "Display", "displayHint": "The flight display of the object the camera is on: attitude, speed, altitude, heading",
           "errs": "Error surface", "errsHint": "Between the two tracks of one vehicle (truth and a solution): coloured by their distance",
           "gs": "GS", "alt": "ALT",
           "profile": "Height profile", "profileHint": "The height of {name} and the ground under it along the track; the line is the time",
           "ground": "ground", "events": "Events", "eventsHint": "The log's events on the tracks: mode changes, warnings, errors",
           "arrows": "Arrows", "arrowsHint": "{n}: the two signals (north, east) as arrows along its track",
           "notHere": "Not in this page: the video and the cockpit view - open the session in Signal Viewer for them.",
           # A3: the time's unit and the footer's line in the page's language
           "sec": "s", "none": "none", "gridOf": " (a {w} grid)", "light": "light", "dark": "dark",
           "kinds": {"aircraft": "aircraft", "drone": "drone", "uav": "UAV", "ship": "ship", "vehicle": "vehicle", "missile": "missile"},
           "embedded": "Embedded: {light} light and {dark} dark map tiles, zoom levels {lz} / {dz} (budget {mb} MB); {n} tracks of at most 3000 points.",
           "embedded3d": "Embedded: three.js r159 (MIT), the ground picture ({tex}), terrain {grid} x {grid}{step}, {n} tracks of at most {pts} points, models: {kinds}."},
    "he": {"camera": "מצלמה", "camFree": "חופשית", "camCentre": "על האובייקט",
           "trail": "שובל", "trailAll": "כל המסלול", "trailNone": "בלי שובל", "trailStart": "מההתחלה",
           "trailHint": "כמה מכל מסלול מצויר מאחורי האובייקט: שמאלה - כלום, ימינה - מההתחלה; כל המסלול - כולו, גם מה שעוד לפניו", "tcaGo": "לעבור לרגע הכי קרוב",
           "camFreeHint": "להזיז את התצוגה בעצמכם", "camCentreHint": "המצלמה נשארת על האובייקט שנבחר: גרירה מסובבת סביבו, הגלגלת מקרבת ומרחיקה - עד ישיבה עליו",
           "object": "אובייקט", "zin": "התקרבות", "zout": "התרחקות", "fit": "כל המסלולים", "theme": "בהיר / כהה",
           "relation": "יחס", "relationHint": "הצגה / הסתרה של תיבת היחס (בסיס ומושווה)",
           "legendHint": "לחיצה: הסתרה / הצגה במפה · Alt+לחיצה: רק את זה (שוב: את כולם)",
           "ref": "בסיס", "cmp": "מושווה", "swap": "החלפת הבסיס והמושווה", "hide": "הסתרת התיבה",
           "fold": "קיפול התיבה", "unfold": "פתיחת התיבה", "noTime": "— לא שניהם בזמן הזה —",
           "range": "טווח", "horiz": "אופקי", "dalt": "Δגובה", "bearing": "כיוון", "relBearing": "כיוון יחסי",
           "closure": "קצב התקרבות", "tca": "הכי קרוב בעוד", "hdgDiff": "Δכיוון", "time": "זמן",
           "help": "גרירה: הזזה · גלגלת: זום", "help3d": "גרירה: סיבוב · גרירה ימנית או Shift: הזזה · גלגלת: זום", "ex": "גבהים",
           "noGl": "הדפדפן הזה לא יכול לצייר תלת-ממד (WebGL כבוי) - התמונה מראה את הרגע שבו הדף נוצר.",
           "coarse": "כאן יש רק גבהים גסים (רשת של {grid}) – אפשר רשת או הוסף קובצי גובה בהגדרות לתבליט אמיתי.",
           "flat": "שטוח כאן – נסה ×2 או ×5", "terrain": "קרקע: רשת של {grid}",
           "agl": "מעל הקרקע",
           "display": "תצוגה", "displayHint": "תצוגת הטיסה של האובייקט שהמצלמה עליו: מצב, מהירות, גובה, כיוון",
           "errs": "משטח שגיאה", "errsHint": "בין שני המסלולים של כלי אחד (אמת ופתרון): צבוע לפי המרחק ביניהם",
           "gs": "מה\"ק", "alt": "גובה",
           "profile": "פרופיל גובה", "profileHint": "הגובה של {name} והקרקע מתחתיו לאורך המסלול; הקו הוא הזמן",
           "ground": "קרקע", "events": "אירועים", "eventsHint": "האירועים של היומן על המסלולים: החלפות מצב, אזהרות, שגיאות",
           "arrows": "חצים", "arrowsHint": "{n}: שני הסיגנלים (צפון, מזרח) כחצים לאורך המסלול שלו",
           "notHere": "לא בדף הזה: הווידאו ותצוגת תא הטייס - פתחו את הסשן ב-Signal Viewer כדי לראות אותם.",
           "sec": "ש'", "none": "אין", "gridOf": " (רשת של {w})", "light": "בהירה", "dark": "כהה",
           "kinds": {"aircraft": "מטוס", "drone": "רחפן", "uav": "כטב\"ם", "ship": "ספינה", "vehicle": "רכב", "missile": "טיל"},
           "embedded": "מוטמעים: {light} אריחי מפה בהירים ו-{dark} כהים, רמות זום {lz} / {dz} (תקציב {mb} MB); {n} מסלולים של עד 3000 נקודות.",
           "embedded3d": "מוטמעים: three.js r159 (MIT), תמונת הקרקע ({tex}), קרקע {grid} x {grid}{step}, {n} מסלולים של עד {pts} נקודות, מודלים: {kinds}."},
}


def page_parts(page: str) -> str:
    """The shared parts of an offline map page: its stylesheet and the toolbar / relation box script."""
    def read(n):
        with open(os.path.join(os.path.dirname(__file__), "report_assets", n), encoding="utf-8") as f:
            return f.read()
    return page.replace("/*__PAGE_CSS__*/", read("mappage.css")).replace("/*__RELATION__*/", read("relation.js"))

def _tiles_for(mdata: Dict, dark: bool, budget: int) -> Tuple[Dict[str, str], List[int], set]:
    """The tiles around the tracks' box at as many zoom levels as fit `budget` bytes (coarse first)."""
    s_, w_, n_, e_ = _padded(mdata["bounds"], frac=0.75, min_m=mdata.get("minSpan", 200.0))        # wide: a frame wider than the tracks shows no blank edge
    # A4: from one level coarser than the one that shows the whole box at 900 px to one finer - as before for a track
    # of kilometres (to zoom 14, the offline data's last level; an online layer's cache to 16), and for a 200 m flight
    # 16-18 instead of 13-14 stretched and blurred
    base = mdata["base"]
    fit = _zoom_for((s_, w_, n_, e_), 900, max_zoom(base))
    z0 = max(1, fit - 1)
    top = min(max_zoom(base), max(fit + 1, basemap.MAX_ZOOM if base in ("offline", "land") else basemap.MAX_ZOOM + 2))
    out: Dict[str, str] = {}
    levels: List[int] = []
    used = set()
    total = 0
    each = 0.0                                              # a tile's size at the last level: a level that cannot fit
    for z in range(z0, top + 1):                            # the budget is not drawn at all
        n = 2 ** z
        xs = range(int(math.floor(float(mx(w_)) * n)), int(math.floor(float(mx(e_)) * n)) + 1)
        ys = range(max(0, int(math.floor(float(my(n_)) * n))), min(n - 1, int(math.floor(float(my(s_)) * n))) + 1)
        if len(xs) * len(ys) > 400 or total + each * len(xs) * len(ys) > budget:
            break
        got = {}
        for x in xs:
            for y in ys:
                data, src = tile_bytes(mdata["base"], dark, z, x % n, y)
                if data:
                    got[f"{z}/{x % n}/{y}"] = (data, src)
        size = sum(len(d) * 4 // 3 for d, _ in got.values())
        if not got or total + size > budget:
            break
        each = size / len(got)
        for k, (d, src) in got.items():
            mime = "image/png" if d[:4] == b"\x89PNG" else "image/jpeg"
            out[k] = f"data:{mime};base64,{base64.b64encode(d).decode()}"
            used.add(src)
        total += size
        levels.append(z)
    return out, levels, used


def _shared_pictures(tiles: Dict[str, Dict[str, str]]) -> Dict:
    """REV B6: one picture written once - the sea or an empty field is the same tile under many keys (a lecture's map:
    366 tiles, 87 different, 258 KB more). `tiles[theme][key]` is then an index into `pics`; map.html reads both."""
    pics: List[str] = []
    at: Dict[str, int] = {}
    out: Dict[str, Dict[str, int]] = {}
    for th, kv in tiles.items():
        out[th] = {}
        for k, uri in kv.items():
            if uri not in at:
                at[uri] = len(pics)
                pics.append(uri)
            out[th][k] = at[uri]
    return {"tiles": out, "pics": pics}


def build_html(mdata: Dict, theme: str = "light", budget: int = 15 * 1024 * 1024, lang: str = "en") -> str:
    """A map that opens anywhere with no network: the tiles embedded (a few zoom levels, within `budget`),
    the decimated tracks, pan / zoom, a time slider moving the markers, hover for name / time / lat / lon /
    alt, light / dark. Says in a comment and in its footer what was embedded."""
    light_t, light_lv, used_l = _tiles_for(mdata, False, budget // 2)
    dark_t, dark_lv, used_d = _tiles_for(mdata, True, budget // 2)
    objs = [{"name": o["name"], "color": o["color"], "track": o.get("track"), "hidden": bool(o.get("hidden")), "t": np.round(o["t"], 3).tolist(), "lat": np.round(o["lat"], 7).tolist(),
             "lon": np.round(o["lon"], 7).tolist(), "alt": None if o["alt"] is None else np.round(o["alt"], 2).tolist()} for o in mdata["objects"]]
    data = {"title": mdata["title"], "objects": objs, "bounds": list(_padded(mdata["bounds"], min_m=mdata.get("minSpan", 200.0))), "cursor": mdata["cursor"],
            **_shared_pictures({"light": light_t, "dark": dark_t}), "levels": {"light": light_lv, "dark": dark_lv},
            "attribution": attribution_in(" · ".join(a for a in (attribution(s) for s in sorted((used_l | used_d) or {"offline"})) if a), lang),
            "dark": theme == "dark",
            "pair": mdata.get("pair") or {}, "S": {**PAGE_STRINGS["he" if lang == "he" else "en"], "units": mdata.get("units", "metric")},
            "places": mdata.get("places") or [], "names": mdata.get("names", True), "trackWidth": mdata.get("trackWidth", 2.5),
            "tail": mdata.get("tail"), "tailGhost": bool(mdata.get("tailGhost"))}
    note = (f"Embedded: {len(light_t)} light and {len(dark_t)} dark map tiles, zoom levels {light_lv or '-'} / {dark_lv or '-'} "
            f"(budget {budget // (1024 * 1024)} MB); {len(objs)} tracks of at most 3000 points.")
    shown = data["S"]["embedded"].format(light=len(light_t), dark=len(dark_t), lz=light_lv or "-", dz=dark_lv or "-",
                                         mb=budget // (1024 * 1024), n=len(objs))
    with open(os.path.join(os.path.dirname(__file__), "report_assets", "map.html"), encoding="utf-8") as f:
        page = f.read()
    page = page_parts(page)
    return (page.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")).replace("</", "<\\/"))
                .replace("<!--__NOTE__-->", f"<!-- {note} -->")
                .replace("__NOTE_TEXT__", _esc(shown))
                .replace("__TITLE__", _esc(mdata["title"] or "Map"))
                .replace("__LANG__", "he" if lang == "he" else "en")
                .replace("__DIR__", "rtl" if lang == "he" else "ltr"))


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
