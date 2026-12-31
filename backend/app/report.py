"""
Reports (phase 4): interactive standalone HTML, PDF, Word, PNG/SVG images.

All statistics are computed on full-resolution data. The HTML report embeds the
data as min/max resolution levels so zooming in shows more detail with no server.
"""

import logging
import base64
import html
import io
import json
import os
import re
from datetime import datetime
from typing import Dict, List, Optional

import numpy as np

from svcore.limits import check_limits
from svcore.envelope import envelope
from svcore.analysis import fft_display, fft_for, transitions, xy_pair
from svcore.decimate import decimate_for_view, minmax_decimate
from svcore.holes import broken
from svcore.ops import compute_signal_stats
from svcore.extras import missing
from svcore.palette import TRACE_COLORS
from svcore.time_axis import clock_splits, clock_ticks, is_clock, say_moment

log = logging.getLogger("signalviewer").getChild(__name__)

ASSETS = os.path.join(os.path.dirname(__file__), "report_assets")
LEVELS = (4000, 40000, 150000)         # min/max points per level for long time signals
RAW_LIMIT = 150000                     # signals up to this length are embedded raw

STRINGS = {
    "en": {"generated": "Generated", "summary": "Summary", "notes": "Notes", "sec": "s", "toggle": "Click to show or hide", "openAll": "Open all", "closeAll": "Close all", "theme": "Light / dark",
           "link": "Zoom and cursor together in every time plot of the tab - click to zoom each plot on its own",
           "unlink": "Each time plot zooms on its own - click to zoom them all together",
           "min": "Min", "max": "Max", "mean": "Mean", "rms": "RMS", "std": "Std", "samples": "Samples",
           "signal": "Signal", "hint": "Drag to zoom · Ctrl+wheel to zoom · double-click to reset · click to place the cursor · 🔗 one zoom for every plot of the tab",
           "page": "Page", "plot": "Plot", "notOpen": "its signals are not open", "peak": "Peak",
           "limits": "Limits", "pass": "Pass", "fail": "Fail", "figure": "Figure",
           "envNote": "{n} runs · median, {p}–{q} % band, min–max", "envFar": "Far from the rest:",
           "rpHint": "Click a plot or drag the timeline - every plot, the map and the 3D view follow · Space: play · drag on a plot: zoom them all",
           "lvHint": "Click a plot or drag the timeline at the bottom - every plot, the map and the 3D view follow · Space: play · drag on a plot: zoom it",
           "rpStory": "Story", "rpStoryHint": "The recording tells itself: the time runs and stops at each moment that matters (Esc ends it)",
           "rpStoryPrev": "Previous moment", "rpStoryNext": "Next moment", "rpStoryStay": "Stop here and look around",
           "rpPlay": "Play", "rpPause": "Pause", "rpSpeed": "Speed", "rpStart": "To the start", "rpTimeline": "Timeline",
           "rpMade": "Made with Signal Viewer", "rpTag": "offline flight log & test data analysis", "rpGet": "Get it free"},
    "he": {"generated": "נוצר", "summary": "סיכום", "notes": "הערות", "sec": "ש'", "toggle": "לחיצה להצגה או הסתרה", "openAll": "לפתוח הכול", "closeAll": "לסגור הכול", "theme": "בהיר / כהה",
           "link": "זום וסמן יחד בכל גרפי הזמן בלשונית - לחיצה לזום נפרד לכל גרף",
           "unlink": "כל גרף זמן בזום משלו - לחיצה לזום משותף לכולם",
           "min": "מינ׳", "max": "מקס׳", "mean": "ממוצע", "rms": "RMS", "std": "סטיית תקן", "samples": "דגימות",
           "signal": "סיגנל", "hint": "גרירה לזום · Ctrl+גלגלת לזום · לחיצה כפולה לאיפוס · לחיצה למיקום הסמן · 🔗 זום אחד לכל גרפי הלשונית",
           "page": "עמוד", "plot": "גרף", "notOpen": "הסיגנלים שלו אינם פתוחים", "peak": "שיא",
           "limits": "גבולות", "pass": "עבר", "fail": "נכשל", "figure": "איור",
           "envNote": "{n} ריצות · חציון, רצועת {p}–{q} %, מינ׳–מקס׳", "envFar": "רחוקות מהשאר:",
           "rpHint": "לחיצה על גרף או גרירה בציר הזמן - כל הגרפים, המפה והתלת-ממד זזים יחד · רווח: ניגון · גרירה על גרף: זום לכולם",
           "lvHint": "לחיצה על גרף או גרירה בציר הזמן למטה - כל הגרפים, המפה והתלת-ממד זזים יחד · רווח: ניגון · גרירה על גרף: זום שלו",
           "rpStory": "סיפור", "rpStoryHint": "ההקלטה מספרת את עצמה: הזמן רץ ועוצר בכל רגע שחשוב (Esc מסיים)",
           "rpStoryPrev": "הרגע הקודם", "rpStoryNext": "הרגע הבא", "rpStoryStay": "לעצור כאן ולהסתכל",
           "rpPlay": "ניגון", "rpPause": "השהיה", "rpSpeed": "מהירות", "rpStart": "להתחלה", "rpTimeline": "ציר זמן",
           "rpMade": "נוצר ב-Signal Viewer", "rpTag": "ניתוח לוגי טיסה ונתוני ניסוי, אופליין", "rpGet": "להורדה חינם"},
}


def _b64(a, dtype) -> str:
    return base64.b64encode(np.ascontiguousarray(a, dtype=dtype).tobytes()).decode("ascii")


def _f(v):
    return None if v is None or not np.isfinite(v) else float(v)


# =============================================================================
# DATA FOR ONE PLOT (shared by every format)
# =============================================================================

# the app's state colours (frontend/src/values.ts) - a state's code picks its colour
STATE_LIGHT = ["#4C78A8", "#F58518", "#54A24B", "#B279A2", "#E45756", "#72B7B2", "#9D755D", "#EECA3B", "#FF9DA6", "#79706E", "#3189AE", "#A0CBE8"]
STATE_DARK = ["#5B8FD0", "#F59A3D", "#62B85A", "#C08CC0", "#EA6B6A", "#7FCAC4", "#B08A70", "#E6C547", "#FFA8B2", "#9A918E", "#3E9CC4", "#A9D1EE"]
LINE_STYLES = {"solid": "-", "dash": "--", "dot": ":", "dashdot": "-.", "longdash": (0, (8, 2.5))}   # N3 / MR2: the app's line styles in matplotlib


def y_label(signals: List[Dict]) -> str:
    """M5: the value axis of a time plot - "pitch [deg]" for one signal, "roll, pitch [deg]" for a few of one unit,
    "[deg]" for many of one unit, the names for a few without one; "" when nothing honest can be said."""
    from svcore.derived_units import unit_of
    from svcore.naming import without_unit
    lines = [x for x in signals if not x.get("state") and x.get("name")]
    # a limit / reference line drawn dashed or dotted (a report part's) names nothing on the axis - the legend says it
    # (MR2: not a signal's style by name in a plot of several recordings - "styleAuto")
    lines = [x for x in lines if x.get("styleAuto") or x.get("style") not in ("dash", "dot")] or lines
    if not lines:
        return ""
    units = {unit_of(x["name"]) or x.get("unit") or None for x in lines}
    names = list(dict.fromkeys(without_unit(x["name"]) for x in lines))
    unit = next(iter(units)) if len(units) == 1 else None
    if unit:
        return f"{', '.join(names)} [{unit}]" if len(names) <= 3 else f"[{unit}]"
    if None in units and len(units) == 1 and len(names) <= 3:
        return ", ".join(names)
    return ""


# the map is one thing, drawn in 3D (app/scene3d.py): "geo" is what plots and reports of older versions call it
MAP_MODES = ("3d", "geo")
# FINB: why a frequency response is missing from its plot (the app's ancFrfShort / ancFrfNoOverlap)
FRF_WORDS = {"en": {"short": "Too few samples together for a frequency response - widen the span.",
                    "nooverlap": "The two signals do not overlap in time in this span."},
             "he": {"short": "מעט מדי דגימות משותפות לתגובת תדר - יש להרחיב את הטווח.",
                    "nooverlap": "שני הסיגנלים לא חופפים בזמן בטווח הזה."}}


def _unit_beside(store, sid: str) -> str:
    """The unit the recording gives a signal outside its name; "" when its name has one, or nothing says."""
    from svcore.derived_units import unit_of
    rid, _, name = sid.partition("/")
    try:
        sg = store.get(rid).run.signals.get(name)
    except (KeyError, AttributeError):
        return ""
    return str(getattr(sg, "unit", "") or "") if sg is not None and not unit_of(name) else ""


def with_unit(s: Dict) -> str:
    """A line's words on its axis: its label, with the unit the file gives beside the name."""
    return "%s [%s]" % (s["label"], s["unit"]) if s.get("unit") else str(s["label"])


def plot_data(store, spec: Dict, for_html: bool, points: int = 3000, full: bool = False) -> Dict:
    """Resolve a plot spec from the UI into display data + full-resolution statistics. `full` (CP1, the page for
    Confluence): a long line keeps every sample as its finest level (the zoom levels draw it until zoomed in)."""
    mode = spec.get("mode") or "time"
    if mode in MAP_MODES:                                         # the map, drawn by app/scene3d.py
        return _scene_data(store, spec, for_html)
    rng = spec.get("range")
    out: dict = {"title": spec.get("title") or "", "caption": spec.get("caption") or "", "mode": mode,
           "range": rng, "log": bool(spec.get("fftLog", True)), "signals": [], "notes": spec.get("notes") or [],
           "lang": "he" if spec.get("lang") == "he" else "en"}
    if mode == "time" and spec.get("conds"):         # RP: the conditions the app shades on the plot ({name, color, iv})
        out["conds"] = [{"name": str(c.get("name") or ""), "color": str(c.get("color") or "#E5534B"),
                         "iv": [[float(a), float(b)] for a, b in (c.get("iv") or [])]} for c in spec["conds"] if isinstance(c, dict)]
    if mode == "time" and isinstance(spec.get("cursors"), list):   # FINB: the screen's cursors (a dual pair: two, the span shaded)
        try:
            out["cursors"] = [float(c) for c in spec["cursors"][:2]]
        except (TypeError, ValueError):
            pass
    if mode == "time" and isinstance(spec.get("answer"), dict):     # LEAP C: the answer drawn on the signal (app/on_the_line.py)
        out["answer"] = spec["answer"]
    if mode == "spec":
        return _spec_data(store, spec, out)
    if mode == "env":
        return _env_data(store, spec, out, for_html)
    if mode == "xyz":
        return _xyz_data(store, spec, out)
    if mode == "step":
        return _step_data(store, spec, out, for_html)
    if mode == "hist":
        return _hist_data(store, spec, out)
    if mode == "contour":
        return _contour_data(store, spec, out)
    if spec.get("yLabel"):
        out["yLabel"] = str(spec["yLabel"])
    if mode == "xy":
        xs = spec.get("xSignal")
        if not xs:
            return out
        tx, x = store.signal(xs)
        out["xLabel"] = spec.get("xLabel") or xs.split("/", 1)[-1]
    for s in spec.get("signals", []):
        sid = s["id"]
        try:
            t, y = store.signal(sid)
        except KeyError:
            continue
        scale, offset = float(s.get("scale", 1) or 1), float(s.get("offset", 0) or 0)
        t_off = float(s.get("tOffset", 0) or 0)
        if t_off:
            t = np.asarray(t, dtype=np.float64) + t_off
        ys = np.asarray(y, dtype=np.float64) * scale + offset if (scale != 1 or offset != 0) else y
        # a part's computed series is "auto/<n>/<label>": its name is the label, never the counter (an axis said "0/Speed")
        name = sid.split("/", 2)[-1] if sid.startswith("auto/") else sid.split("/", 1)[-1]
        sig = {"label": s.get("label") or name, "name": name, "color": s.get("color", TRACE_COLORS[0]),
               "width": s.get("width", 1.5), "state": bool(s.get("state")), "style": s.get("style"),
               **({"styleAuto": True} if s.get("styleAuto") else {})}
        unit = "" if sid.startswith("auto/") or scale != 1 else _unit_beside(store, sid)
        if unit:                                     # a unit the file gives beside the name (a row of units): said on the axis too
            sig["unit"] = unit
        if s.get("axis") == "right" and mode == "time" and not s.get("state"):
            sig["axis"] = "right"                    # T47: the plot's second value axis
        labels = store.labels(sid) if hasattr(store, "labels") and not sid.startswith("derived/") else None
        if labels and scale == 1 and offset == 0:
            st = None                                # text values: no numeric statistics
        else:
            st = compute_signal_stats(t, ys, rng[0] if rng else None, rng[1] if rng else None) if mode == "time" else \
                compute_signal_stats(t, ys)
        sig["stats"] = {k: _f(st.get(k)) for k in ("min", "max", "mean", "rms", "std", "samples")} if st else {}
        lim = s.get("limits") or {}
        if mode == "time" and (lim.get("lo") is not None or lim.get("hi") is not None):
            sig["limits"] = check_limits(t, ys, lim.get("lo"), lim.get("hi"),
                                         rng[0] if rng else None, rng[1] if rng else None)
        if mode == "time":
            held = bool(sig["state"] or labels)              # in force until the next one: its long steps are no holes
            if for_html:
                if len(t) <= RAW_LIMIT:
                    levels = [(t, ys)]
                else:
                    levels = [minmax_decimate(t, ys, n) for n in LEVELS if n < len(t)] + ([(t, ys)] if full else [])
                if not held:
                    levels = [broken(a, b, t, ys) for a, b in levels]
                sig["levels"] = [{"x": _b64(a, np.float64), "y": _b64(b, np.float32), "n": int(len(a))} for a, b in levels]
            else:
                xd, yd, _ = decimate_for_view(t, ys, rng, points, held)
                sig["x"], sig["y"] = np.asarray(xd, dtype=np.float64), np.asarray(yd, dtype=np.float64)
            if sig["state"]:
                pts, many, _end = transitions(t, ys, cap=200)
                def txt(v):
                    if labels and float(v).is_integer() and int(v) in labels:
                        return labels[int(v)]
                    return int(v) if float(v).is_integer() else v
                sig["states"] = [] if many else [[p[0], txt(p[1]), float(p[1])] for p in pts if p[1] is not None]
                sig["statesEnd"] = float(t[-1]) if len(t) else None
        elif mode == "fft" and isinstance(spec.get("frf"), dict):
            # ANC C5: the frequency response from the plot's input signal to this one (gain dB / phase deg / coherence)
            from svcore.chain_freq import frequency_response
            fr = spec["frf"]
            try:
                ta, xa = store.signal(str(fr.get("a")))
            except KeyError:
                continue
            r = frequency_response(ta, xa, t, y, fr.get("t0"), fr.get("t1"))
            part = fr.get("part") if fr.get("part") in ("gain", "phase", "coh") else "gain"
            if r.get("status") != "ok":
                # FINB: not drawn - said under the plot in the report's language, as the app says it (FrfChart)
                why = FRF_WORDS[out["lang"]]["short" if r.get("status") == "short" else "nooverlap"]
                if why not in out["caption"]:
                    out["caption"] = (out["caption"].rstrip() + " " + why).strip()
                continue
            sig["x"], sig["y"] = np.asarray(r["f"], dtype=np.float64), np.asarray(r[part], dtype=np.float64)
            # RP: no table of B's time statistics under a gain / phase / coherence (every page leaves out a line
            # without statistics; the HTML table by noStats)
            sig["stats"], sig["noStats"] = {}, True
            out["log"], out["logx"] = False, True
            out["yLabel"] = {"gain": "dB", "phase": "deg", "coh": "γ²"}[part]
        elif mode == "fft":
            welch = spec.get("fftMethod") == "welch"
            f, m = fft_for(sid, store.version(sid), t, y, spec.get("fftWindow") or "hanning", None, None,
                           "welch" if welch else "fft")
            fx, fy, peak, amp = fft_display(f, m * (scale * scale if welch else abs(scale)), 4000 if for_html else points,
                                            None if welch else spec.get("fftWindow") or "hanning")
            sig["peak"], sig["peakAmp"] = _f(peak), _f(amp)
            sig["x"], sig["y"] = np.asarray(fx, dtype=np.float64), np.asarray(fy, dtype=np.float64)
        else:
            a, b = xy_pair(tx, x, t, ys, spec.get("xyAlign") or "linear", points=(max(16000, len(t)) if full else 16000) if for_html else 6000)
            sig["x"], sig["y"] = a, b
        if for_html and "x" in sig:
            sig["x"], sig["y"] = _b64(sig["x"], np.float64), _b64(sig["y"], np.float32)
        out["signals"].append(sig)
    if for_html and mode == "time" and "yLabel" not in out:   # the page's value axis says what the PDF's says (M5)
        lab = y_label(out["signals"])
        if lab:
            out["yLabel"] = lab
    return out


def _scene_data(store, spec: Dict, for_html: bool) -> Dict:
    """1.26: a 3D view in a report - its picture (PDF / Word / PNG; also the live page's fallback without WebGL)
    and, for the HTML report, its live offline page (three.js) in a frame that follows the page's time."""
    from app import scene3d
    out: dict = {"title": spec.get("title") or "", "caption": spec.get("caption") or "", "mode": "3d", "signals": []}
    try:
        sd = scene3d.scene_data(store, spec)
    except ValueError:
        return out
    if sd["base"].startswith("land"):                  # said in the text too, at its size
        said = str(scene3d.STRINGS["he" if spec.get("lang") == "he" else "en"]["drawnGround"])
        out["caption"] = (out["caption"] + "\n" if out["caption"] else "") + said + "."
    png = scene3d.render(sd, "png", spec.get("theme") or "light", 1.6)
    out["geo_png"] = base64.b64encode(png).decode()
    if for_html:
        out["geo_html"] = scene3d.build_html(sd, spec.get("theme") or "light", spec.get("lang") or "en", fallback_png=png)
    return out


def _step_data(store, spec: Dict, out: Dict, for_html: bool) -> Dict:
    """1.21: a Step response plot - signals in pairs (setpoint, measured), the same estimate as on screen."""
    from svcore.stepresp import step_response
    sigs = spec.get("signals") or []
    rng = spec.get("cursorRange") or None
    out["log"] = False
    out["xLabel"] = "s"
    said = []
    for a, b in zip(sigs[0::2], sigs[1::2]):
        try:
            ti, x = store.signal(a["id"])
            to, y = store.signal(b["id"])
        except KeyError:
            continue
        r = step_response(ti, x, to, y, rng[0] if rng else None, rng[1] if rng else None)
        if "step" not in r:
            continue
        sig = {"id": b["id"], "label": f'{a.get("label") or a["id"]} → {b.get("label") or b["id"]}', "color": b.get("color"),
               "width": b.get("width", 1.5), "state": False,
               "x": np.asarray(r["t"], dtype=np.float64), "y": np.asarray(r["step"], dtype=np.float64)}
        if for_html:
            sig["x"], sig["y"] = _b64(sig["x"], np.float64), _b64(sig["y"], np.float32)
        out["signals"].append(sig)
        bits = [f'rise {r["rise"] * 1000:.0f} ms' if r.get("rise") else "", f'overshoot {r["overshoot"]:.0f} %' if "overshoot" in r else ""]
        said.append(f'{b.get("label") or b["id"]}: ' + ", ".join(x for x in bits if x))
    if said and not out.get("caption"):
        # (not a step of the command that was measured: the loop's response worked out from everything it was asked)
        out["caption"] = ("תגובה משוערת: " if spec.get("lang") == "he" else "Estimated response: ") + " · ".join(said)
    return out


def _env_data(store, spec: Dict, out: Dict, for_html: bool) -> Dict:
    """T14b: an Envelope plot - the same computation as on screen (svcore.envelope)."""
    series, labels = [], []
    for s in spec.get("signals") or []:
        try:
            t, y = store.signal(s["id"])
        except KeyError:
            continue
        series.append((np.asarray(t, dtype=np.float64) + float(s.get("tOffset", 0) or 0),
                       np.asarray(y, dtype=np.float64) * float(s.get("scale", 1) or 1) + float(s.get("offset", 0) or 0)))
        labels.append(s.get("label") or s["id"].split("/", 1)[-1])
    rng = spec.get("range")
    r = envelope(series, rng[0] if rng else None, rng[1] if rng else None, 2000)
    sigs = spec.get("signals") or []
    out["envColor"] = (sigs[0].get("color") if sigs else None) or TRACE_COLORS[0]
    if r is None:
        return out
    keys = ("min", "max", "lo", "hi", "median")
    if for_html:
        out["env"] = {"t": _b64(r["t"], np.float64), **{k: _b64(r[k], np.float32) for k in keys}}
    else:
        out["env"] = {"t": r["t"], **{k: r[k] for k in keys}}
    out["envRuns"] = len(series)
    out["envOutliers"] = [lab for lab, o in zip(labels, r["outlier"]) if o]
    out["envPct"] = r["pct"]
    # the summary goes with the caption: every format (HTML, PDF, Word) shows captions
    S = STRINGS.get(spec.get("lang") or "en", STRINGS["en"])
    note = S["envNote"].format(n=len(series), p=f"{r['pct']:g}", q=f"{100 - r['pct']:g}")
    if out["envOutliers"]:
        note += " · " + S["envFar"] + " " + ", ".join(out["envOutliers"][:8])
    out["caption"] = (out["caption"] + "\n" if out["caption"] else "") + note
    return out


def _spec_data(store, spec: Dict, out: Dict) -> Dict:
    """Spectrogram plot: the image of its first signal over the plot's time window."""
    from svcore.analysis import spectrogram
    sigs = spec.get("signals") or []
    if not sigs:
        return out
    s = sigs[0]
    try:
        t, y = store.signal(s["id"])
    except KeyError:
        return out
    t_off = float(s.get("tOffset", 0) or 0)
    rng = out["range"]
    try:
        r = spectrogram(t, y, (rng[0] - t_off) if rng else None, (rng[1] - t_off) if rng else None,
                        int(spec.get("specN") or 1024), 1100, 320, spec.get("specFmax"))
    except ValueError:
        return out
    step = float(r["f"][1] - r["f"][0]) if len(r["f"]) > 1 else r["df"]
    cw = float(r["t"][1] - r["t"][0]) if len(r["t"]) > 1 else r["dt"]
    out["spec"] = {"img": r["img"], "extent": [float(r["t"][0]) - cw / 2 + t_off, float(r["t"][-1]) + cw / 2 + t_off,
                                             max(0.0, float(r["f"][0]) - step / 2), float(r["f"][-1]) + step / 2],
                   "db": [r["dbLo"], r["dbHi"]]}
    out["signals"].append({"label": s.get("label") or s["id"].split("/", 1)[-1], "color": s.get("color", TRACE_COLORS[0]),
                           "width": 1.5, "state": False, "stats": {}})
    return out


def _xyz_data(store, spec: Dict, out: Dict) -> Dict:
    """T17c: a plain 3D plot - the plot's signals in threes (X, Y, Z), each three one track, with
    scale / offset as plotted. Drawn by matplotlib in every format (HTML gets it as an image)."""
    from svcore.xyz import xyz_track
    sigs = spec.get("signals") or []
    out["xyz"], out["xyzEqual"], out["xyzFlipZ"] = [], bool(spec.get("xyzEqual", True)), bool(spec.get("xyzFlipZ"))
    for k in range(0, len(sigs) - len(sigs) % 3, 3):
        trio = sigs[k:k + 3]
        try:
            sx, sy, sz = (store.signal(s["id"]) for s in trio)
            r = xyz_track(sx, sy, sz, spec.get("xyAlign") or "linear", 6000)
        except KeyError:
            continue
        if r is None:
            continue
        sc = [(float(s.get("scale", 1) or 1), float(s.get("offset", 0) or 0)) for s in trio]
        labels = [s.get("label") or s["id"].split("/", 1)[-1] for s in trio]
        out["xyz"].append({"x": r["x"] * sc[0][0] + sc[0][1], "y": r["y"] * sc[1][0] + sc[1][1], "z": r["z"] * sc[2][0] + sc[2][1],
                           "color": trio[0].get("color", TRACE_COLORS[0]), "labels": labels})
        out["signals"].append({"label": " / ".join(labels), "color": trio[0].get("color", TRACE_COLORS[0]), "width": 1.5,
                               "state": False, "stats": {}})
    return out


def _hist_data(store, spec: Dict, out: Dict) -> Dict:
    """TB3: a histogram plot - every sample of each signal (scale / offset as plotted) counted on shared bins."""
    from svcore.plotgrid import histograms
    vals, sigs = [], []
    for s in spec.get("signals") or []:
        try:
            _t, y = store.signal(s["id"])
        except KeyError:
            continue
        vals.append(np.asarray(y, dtype=np.float64) * float(s.get("scale", 1) or 1) + float(s.get("offset", 0) or 0))
        sigs.append(s)
    if not vals:
        return out
    try:
        h = histograms(vals, spec.get("histBins") or None)
    except ValueError:
        return out
    out["hist"] = {"edges": h["edges"], "pct": spec.get("histNorm") == "pct",
                   "series": [{"counts": r["counts"], "n": r["n"], "color": s.get("color", TRACE_COLORS[0]),
                               "label": s.get("label") or s["id"].split("/", 1)[-1]} for s, r in zip(sigs, h["series"])]}
    for s, r in zip(sigs, h["series"]):
        out["signals"].append({"label": s.get("label") or s["id"].split("/", 1)[-1], "color": s.get("color", TRACE_COLORS[0]),
                               "width": 1.5, "state": False, "stats": {"mean": _f(r["mean"]), "std": _f(r["std"]), "samples": r["n"]}})
    return out


def _contour_data(store, spec: Dict, out: Dict) -> Dict:
    """TB4: filled contours of Z over X and Y - the plot's first three signals (svcore.plotgrid.xyz_grid)."""
    from svcore.plotgrid import xyz_grid
    from svcore.xyz import xyz_track
    trio = (spec.get("signals") or [])[:3]
    if len(trio) < 3:
        return out
    try:
        sx, sy, sz = (store.signal(s["id"]) for s in trio)
    except KeyError:
        return out
    r = xyz_track(sx, sy, sz, spec.get("xyAlign") or "linear", 0)
    if r is None:
        return out
    sc = [(float(s.get("scale", 1) or 1), float(s.get("offset", 0) or 0)) for s in trio]
    try:
        g = xyz_grid(r["x"] * sc[0][0] + sc[0][1], r["y"] * sc[1][0] + sc[1][1], r["z"] * sc[2][0] + sc[2][1], 150)
    except ValueError:
        return out
    labels = [s.get("label") or s["id"].split("/", 1)[-1] for s in trio]
    out["contour"] = {**g, "labels": labels, "levels": int(spec.get("contourLevels") or 10)}
    out["signals"].append({"label": " / ".join(labels), "color": trio[2].get("color", TRACE_COLORS[0]), "width": 1.5,
                           "state": False, "stats": {}})
    return out


def _draw_hist(ax, pdata: Dict, th: Dict):
    h = pdata.get("hist")
    if not h:
        return
    e = h["edges"]
    for sr in h["series"]:
        c = sr["counts"] * (100.0 / max(1, sr["n"]) if h["pct"] else 1)
        ax.stairs(c, e, fill=True, color=sr["color"], alpha=0.35 if len(h["series"]) > 1 else 0.6, label=_bidi(sr["label"]))
        ax.stairs(c, e, color=sr["color"], linewidth=1)
    ax.set_ylabel("%" if h["pct"] else "n", color=th["axis"], fontsize=8)
    if len(h["series"]) > 1:
        leg = ax.legend(fontsize=7, loc="upper right", facecolor=th["bg"], edgecolor=th["grid"])
        for t in leg.get_texts():
            t.set_color(th["fg"])


def _draw_contour(ax, pdata: Dict, th: Dict):
    g = pdata.get("contour")
    if not g:
        return
    gx = np.linspace(g["x0"], g["x1"], g["nx"])
    gy = np.linspace(g["y0"], g["y1"], g["ny"])
    z = np.ma.masked_invalid(g["z"])
    lv = np.linspace(g["zlo"], g["zhi"], max(2, int(g["levels"])) + 1) if g["zhi"] > g["zlo"] else None
    cs = ax.contourf(gx, gy, z, levels=lv, cmap="viridis")
    ax.contour(gx, gy, z, levels=lv, colors=th["fg"], linewidths=0.3, alpha=0.5)
    cb = ax.figure.colorbar(cs, ax=ax, pad=0.01)
    cb.ax.tick_params(colors=th["axis"], labelsize=6.5)
    cb.set_label(_bidi(g["labels"][2]), color=th["axis"], fontsize=7)
    ax.set_xlabel(_bidi(g["labels"][0]), color=th["axis"], fontsize=8)
    ax.set_ylabel(_bidi(g["labels"][1]), color=th["axis"], fontsize=8)
    ax.grid(False)


def _alone(ax, x, y, s: Dict) -> None:
    """The samples with a gap on both sides: no line reaches them, a dot each (the app's lonePoints) - no point is left out."""
    ok = np.isfinite(np.asarray(y, dtype=np.float64))
    k = ok & ~np.r_[False, ok[:-1]] & ~np.r_[ok[1:], False]
    if k.any():
        ax.plot(np.asarray(x)[k], np.asarray(y)[k], ls="none", marker="o", ms=3.2, mew=0, color=s["color"], label="_")


def _draw_xyz(ax, pdata: Dict, th: Dict):
    """A 3D axes in place of the 2D one the caller made (same position on the page)."""
    fig, pos = ax.figure, ax.get_position()
    ax.remove()
    ax = fig.add_axes(pos, projection="3d")
    ax.set_facecolor(th["bg"])
    for a in (ax.xaxis, ax.yaxis, ax.zaxis):                # panes and grid in the report theme (dark too)
        a.set_pane_color(th["bg"])
        a._axinfo["grid"]["color"] = th["grid"]
    tracks = pdata.get("xyz") or []
    for tr in tracks:
        ax.plot(tr["x"], tr["y"], tr["z"], color=tr["color"], linewidth=1.2, label=_bidi(" / ".join(tr["labels"])))
        ok = np.isfinite(tr["x"]) & np.isfinite(tr["y"]) & np.isfinite(tr["z"])
        one = ok & ~np.r_[False, ok[:-1]] & ~np.r_[ok[1:], False]        # (a sample alone between two gaps)
        if one.any():
            ax.scatter(np.asarray(tr["x"])[one], np.asarray(tr["y"])[one], np.asarray(tr["z"])[one], s=8, color=tr["color"], depthshade=False)
        if ok.any():
            i = int(np.flatnonzero(ok)[0])
            ax.scatter([tr["x"][i]], [tr["y"][i]], [tr["z"][i]], color=tr["color"], s=12)
    if tracks:
        lab = tracks[0]["labels"]
        for setter, text in ((ax.set_xlabel, lab[0]), (ax.set_ylabel, lab[1]), (ax.set_zlabel, lab[2])):
            setter(_bidi(text), color=th["axis"], fontsize=7)
        if pdata.get("xyzEqual"):
            try:
                ax.set_box_aspect((1, 1, 1))
                allv = [np.concatenate([tr[k][np.isfinite(tr[k])] for tr in tracks]) for k in ("x", "y", "z")]
                if all(len(v) for v in allv):
                    c = [(v.min() + v.max()) / 2 for v in allv]
                    h = max(max(v.max() - v.min() for v in allv) / 2, 1e-9)
                    ax.set_xlim(c[0] - h, c[0] + h); ax.set_ylim(c[1] - h, c[1] + h); ax.set_zlim(c[2] - h, c[2] + h)
            except (AttributeError, TypeError, ValueError):     # older matplotlib: keep its own scaling
                pass
        if pdata.get("xyzFlipZ"):
            ax.invert_zaxis()
        if len(tracks) > 1:
            leg = ax.legend(fontsize=7, loc="upper right", facecolor=th["bg"], edgecolor=th["grid"])
            for t in leg.get_texts():
                t.set_color(th["fg"])
    ax.tick_params(colors=th["axis"], labelsize=6.5)
    return ax


def _spec_png(pdata: Dict, theme: str) -> str:
    fig = render_figure(pdata, theme, size=(7.0, 5.0) if pdata.get("mode") in ("xyz", "contour") else (9.0, 3.4), dpi=110)
    return base64.b64encode(figure_bytes(fig, "png")).decode()


def _note_when(n: Dict) -> str:
    """When a note is: "12.5 s", or "12.5 – 18 s" for a note over a time range (T23)."""
    if is_clock(n.get("t")):                              # a clock's time as one ("1.7937e+09 s" beside a note)
        say = lambda v: say_moment(float(v))                                                # noqa: E731
        return say(n["t"]) + (" – " + say(n["t2"]) if n.get("t2") is not None else "")
    if n.get("t2") is not None:
        return f"{_num(n.get('t'))} – {_num(n.get('t2'))} s"
    return f"{_num(n.get('t'))} s"


def _notes_html(notes: List[Dict], S: Dict) -> str:
    if not notes:
        return ""
    rows = "".join('<li><span class="nt">%s</span> %s</li>' % (html.escape(_note_when(n)), html.escape(n.get("text", "")))
                   for n in sorted(notes, key=lambda n: n.get("t") or 0))
    return '<h2>%s</h2><ul class="notes">%s</ul>' % (S["notes"], rows)


def _num(v) -> str:
    try:
        return f"{float(v):.6g}"
    except (TypeError, ValueError):
        return ""


# =============================================================================
# HTML
# =============================================================================

CSS = """
.mapframe { width: 100%; height: 440px; border: 1px solid var(--line, #d5dce4); border-radius: 6px; }
:root,[data-theme=dark]{--bg:#151b23;--panel:#1c2430;--line:#2d3a4b;--ink:#dde4ec;--ink-strong:#f4f7fa;--muted:#8e9cad;
--amber:#f2a93b;--amber-ink:#1b1305;--plot:#121820;--grid:#222c39;--axis:#8e9cad}
[data-theme=light]{--bg:#eef1f4;--panel:#fff;--line:#d5dce4;--ink:#1f2a36;--ink-strong:#0f1822;--muted:#5a6979;
--amber:#945d0b;--amber-ink:#fff;--plot:#fff;--grid:#e6ebf0;--axis:#5a6979}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 "IBM Plex Sans","IBM Plex Sans Hebrew","Segoe UI",system-ui,sans-serif}
main{max-width:1008px;margin:0 auto;padding:32px 24px 64px}
header{display:flex;align-items:flex-start;gap:16px;margin-bottom:20px}
h1{margin:0;font-size:26px;font-weight:600;color:var(--ink-strong);letter-spacing:-.01em;flex:1}
.meta{color:var(--muted);font-size:13px;margin-top:4px}
button{font:inherit;color:inherit;cursor:pointer}
#theme,#link{border:1px solid var(--line);background:var(--panel);border-radius:6px;padding:6px 10px}
#link[aria-pressed=false]{opacity:.45;filter:grayscale(1)}
.text{white-space:pre-wrap;max-width:75ch;margin:0 0 20px}
/* R48-C4: one measure for text (75ch, ~630 px) and one for figures and tables (the column, 960 px) on every report page */
nav{display:flex;gap:4px;border-bottom:1px solid var(--line);margin:24px 0 16px}
.tabbtn{border:0;background:none;padding:8px 14px;color:var(--muted);border-bottom:2px solid transparent;margin-bottom:-1px}
.tabbtn[aria-selected=true]{color:var(--ink-strong);border-bottom-color:var(--ink-strong)}
.plot{background:var(--plot);border:1px solid var(--line);border-radius:10px;padding:14px 14px 10px;margin:0 0 22px;break-inside:avoid}
.plot .ptitle{margin:0 0 6px;font-size:16px;font-weight:600;color:var(--ink-strong)}
.caption{color:var(--muted);margin:2px 0 8px;white-space:pre-wrap}
.specimg{width:100%;height:auto;border-radius:6px}.specimg.xyzimg{max-width:720px}
.notes{padding-inline-start:18px}.notes .nt{color:var(--muted);font-variant-numeric:tabular-nums;margin-inline-end:6px}
.legend{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:6px}
.chip{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);background:none;border-radius:12px;padding:1px 9px;font-size:12.5px}
.chip.off{opacity:.45}.chip .sw{width:12px;height:3px;border-radius:2px}.chip .nm{unicode-bidi:plaintext}
.chip .val{color:var(--amber);font-variant-numeric:tabular-nums;unicode-bidi:plaintext}
.canvas{direction:ltr;width:100%}
table{width:100%;border-collapse:collapse;margin-top:8px;font-size:12.5px;font-variant-numeric:tabular-nums}
th,td{padding:4px 8px;border-top:1px solid var(--line);text-align:end;white-space:nowrap}
th{color:var(--muted);font-weight:500}td:first-child,th:first-child{text-align:start;unicode-bidi:plaintext}
td:not(:first-child){direction:ltr;text-align:right}
.sw2{display:inline-block;width:9px;height:9px;border-radius:2px;margin-inline-end:6px;vertical-align:middle}
.lim-pass{color:#1f8a4c;font-weight:600}.lim-fail{color:#c0392b;font-weight:600}
.hint{color:var(--muted);font-size:12px;margin:0 0 14px}
.u-select{background:rgba(242,169,59,.15)!important}
footer{color:var(--muted);font-size:12px;margin-top:40px;border-top:1px solid var(--line);padding-top:12px}
@media print{#theme,#link,.hint,nav{display:none}.tabpane{display:block!important}body{background:#fff}}
.rsec-table th, .rsec-table td { text-align: start; }
.rsec ul { margin: 4px 0 12px; }
"""


_FONT_FILES = [
    # (family, weight, file, unicode-range) - embedded so a report looks the same on any machine, offline
    ("IBM Plex Sans", 400, "ibm-plex-sans-latin-400-normal.woff2", "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+2074,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"),
    ("IBM Plex Sans", 600, "ibm-plex-sans-latin-600-normal.woff2", "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+2074,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"),
    ("IBM Plex Sans Hebrew", 400, "ibm-plex-sans-hebrew-hebrew-400-normal.woff2", "U+0590-05FF,U+200C-2010,U+20AA,U+25CC,U+FB1D-FB4F"),
    ("IBM Plex Sans Hebrew", 600, "ibm-plex-sans-hebrew-hebrew-600-normal.woff2", "U+0590-05FF,U+200C-2010,U+20AA,U+25CC,U+FB1D-FB4F"),
]
_font_css_cache: Optional[str] = None


def _fonts_css() -> str:
    global _font_css_cache
    if _font_css_cache is None:
        parts = []
        for family, weight, name, rng in _FONT_FILES:
            path = os.path.join(ASSETS, "fonts", name)
            if not os.path.isfile(path):
                continue
            with open(path, "rb") as f:
                data = base64.b64encode(f.read()).decode("ascii")
            parts.append("@font-face{font-family:'%s';font-style:normal;font-weight:%d;font-display:swap;"
                         "src:url(data:font/woff2;base64,%s) format('woff2');unicode-range:%s}" % (family, weight, data, rng))
        _font_css_cache = "".join(parts)
    return _font_css_cache


def _limit_text(s: Dict, S: Dict) -> str:
    """T13: the Limits cell of a report table - the same words in HTML, PDF and Word."""
    r = s.get("limits")
    if not r:
        return ""
    rng = " … ".join("" if v is None else f"{v:.6g}" for v in (r["lo"], r["hi"]))
    if r["pass"]:
        return f"{S['pass']} ({rng})"
    return f"{S['fail']} ({rng}): {r['violations']}× · {r['timeOutside']:.3g} s"


def _stats_table(sigs: List[Dict], S: Dict) -> str:
    rows = []
    for s in sigs:
        if s.get("noStats"):                 # a frequency response's line: its time statistics say nothing about the gain
            continue
        st = s.get("stats") or {}
        cells = "".join(f"<td>{'' if st.get(k) is None else f'{st[k]:.6g}'}</td>" for k in ("min", "max", "mean", "rms", "std"))
        samples = "" if st.get("samples") is None else f"{int(st['samples']):,}"
        lim = ""
        if any(x.get("limits") for x in sigs):
            r = s.get("limits")
            cls = "" if not r else (' class="lim-pass"' if r["pass"] else ' class="lim-fail"')
            lim = f"<td{cls}>{html.escape(_limit_text(s, S))}</td>"
        rows.append(f'<tr><td><span class="sw2" style="background:{html.escape(s["color"])}"></span>{html.escape(s["label"])}</td>{cells}<td>{samples}</td>{lim}</tr>')
    if not rows:
        return ""
    head = "".join(f"<th>{S[k]}</th>" for k in ("min", "max", "mean", "rms", "std", "samples"))
    if any(x.get("limits") for x in sigs):
        head += f"<th>{S['limits']}</th>"
    return f'<table><thead><tr><th>{S["signal"]}</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table>'


def _sections_html(sections: List[Dict]) -> str:
    """Investigation step 6: text sections given by the app (findings, analysis steps, conditions,
    how to reproduce) - a heading, paragraphs, a list and / or a table each."""
    out = []
    for sec in sections or []:
        parts = ['<h2>%s</h2>' % html.escape(str(sec.get("title") or ""))]
        for para in str(sec.get("text") or "").split("\n"):
            if para.strip():
                parts.append('<p class="text">%s</p>' % html.escape(para))
        if sec.get("items"):
            parts.append("<ul>%s</ul>" % "".join("<li>%s</li>" % html.escape(str(x)) for x in sec["items"]))
        tb = sec.get("table")
        if tb and tb.get("rows"):
            head = "".join("<th>%s</th>" % html.escape(str(h)) for h in tb.get("head") or [])
            rows = "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % html.escape(str(c)) for c in r) for r in tb["rows"])
            parts.append('<table class="stats rsec-table"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (head, rows))
        out.append('<section class="rsec">%s</section>' % "".join(parts))
    return "".join(out)


def _process_first(sections: List[Dict]) -> List[Dict]:
    """The process in brief (kind "process", sent by the app) opens the report, before the story and the rest."""
    return [x for x in sections if x.get("kind") == "process"] + [x for x in sections if x.get("kind") != "process"]


def _section_lines(sec: Dict) -> List[str]:
    """A section as plain lines (PDF): text, bullets, then the table as aligned rows."""
    lines = [x for x in str(sec.get("text") or "").split("\n")]
    lines += ["• " + str(x) for x in sec.get("items") or []]
    tb = sec.get("table")
    if tb and tb.get("rows"):
        lines.append(" | ".join(str(h) for h in tb.get("head") or []))
        lines += [" | ".join(str(c) for c in r) for r in tb["rows"]]
    return lines


def _count_plots(req: Dict) -> int:
    return max(1, sum(len(t.get("plots", [])) for t in req.get("tabs", [])))


def build_html(store, req: Dict, progress=None, clip: bool = False) -> str:
    """The interactive page. `clip` (CP1): the page a Confluence page shows in its frame - every sample of every
    line (a finest zoom level), sized to the frame, no footer."""
    lang = req.get("lang", "en")
    S = STRINGS.get(lang, STRINGS["en"])
    tabs, done, total = [], 0, _count_plots(req)
    for tab in req.get("tabs", []):
        plots = []
        for p in tab.get("plots", []):
            plots.append(plot_data(store, {**p, "notes": req.get("notes") or [], "lang": req.get("lang", "en")}, for_html=True,
                                   full=clip))
            done += 1
            if progress:
                progress(0.05 + 0.9 * done / total, "plots")
        tabs.append({"name": tab.get("name", ""), "plots": plots})
    stats_html = {}
    for ti, tab in enumerate(tabs):
        for pi, p in enumerate(tab["plots"]):
            stats_html[(ti, pi)] = _stats_table(p["signals"], S) if p["mode"] not in ("xy", "spec", "xyz", "geo", "3d", "contour") else ""
            for s in p["signals"]:
                s.pop("stats", None)
    payload_tabs = [{"name": t["name"], "plots": [{k: v for k, v in p.items() if k not in ("spec", "xyz", "hist", "contour", "geo_png", "geo_html")} for p in t["plots"]]} for t in tabs]
    replay = _replay(req.get("replay"))
    if replay and (req.get("replay") or {}).get("story") is not False:
        # P10: Story mode - the moments of each tab (its first Map's objects; a tab with no Map: the marks)
        replay["story"] = [story_of(store, tab, replay, lang) for tab in req.get("tabs", [])]
        sl = (req.get("replay") or {}).get("storyLength")
        replay["storyLength"] = float(sl) if isinstance(sl, (int, float)) and 20 <= sl <= 600 else 90.0
    payload = {"lang": lang, "strings": {"toggle": S["toggle"], "link": S["link"], "unlink": S["unlink"], "sec": S["sec"], **({k: S[k] for k in ("rpPlay", "rpPause", "rpStory", "rpStoryHint", "rpStoryPrev", "rpStoryNext", "rpStoryStay")} if replay else {})},
               "tabs": payload_tabs, **({"replay": replay} if replay else {})}
    nav_items = []
    for i, t in enumerate(tabs):
        label = html.escape(t["name"] or str(i + 1))
        nav_items.append('<button class="tabbtn" aria-selected="%s">%s</button>' % (str(i == 0).lower(), label))
    nav = "" if len(tabs) < 2 else "<nav>" + "".join(nav_items) + "</nav>"
    panes = []
    for ti, t in enumerate(tabs):
        items: list = []
        for pi, p in enumerate(t["plots"]):
            items.append(plot_section_html(p, pi, S, req.get("theme", "light"), stats_html[(ti, pi)]))
        panes.append(f'<div class="tabpane"{"" if ti == 0 else " hidden"}>{"".join(items)}</div>')
    intro = '<p class="text">%s</p>' % html.escape(req["intro"]) if req.get("intro") else ""
    intro += _sections_html(_process_first(req.get("sections") or []))
    summary = '<h2>%s</h2><p class="text">%s</p>' % (S["summary"], html.escape(req["summary"])) if req.get("summary") else ""
    summary += _notes_html(req.get("notes") or [], S)
    return fill_page(req, S, payload, replay, intro=intro, nav=nav, panes="".join(panes), summary=summary, clip=clip)


def shared_times(payload: Dict) -> Dict:
    """REV B6: the signals of a plot (and the plots of one recording) share their time column - each level's `x` was
    written again for every signal (a lecture report: 19 columns, 5 different, 263 KB more). A column found twice is
    written once in `xs` and each place says which (`xr`); viewer.js reads both. Every sample is kept; the payload
    given is not changed (the page's other parts still read it)."""
    seen: Dict[str, int] = {}
    for t in payload.get("tabs") or []:
        for p in t.get("plots") or []:
            for s in p.get("signals") or []:
                for o in (s.get("levels") or []) + [s]:
                    x = o.get("x")
                    if isinstance(x, str) and len(x) >= 64:
                        seen[x] = seen.get(x, 0) + 1
    index = {x: i for i, x in enumerate(x for x, n in seen.items() if n > 1)}
    if not index:
        return payload

    def one(o: Dict) -> Dict:
        x = o.get("x")
        i = index.get(x) if isinstance(x, str) else None
        return o if i is None else {**{k: v for k, v in o.items() if k != "x"}, "xr": i}

    def sig(s: Dict) -> Dict:
        out = one(s)
        return {**out, "levels": [one(lv) for lv in s["levels"]]} if isinstance(s.get("levels"), list) else out

    tabs = [{**t, "plots": [{**p, "signals": [sig(s) for s in p.get("signals") or []]} for p in t.get("plots") or []]}
            for t in payload.get("tabs") or []]
    return {**payload, "tabs": tabs, "xs": list(index)}


def _asset(n: str) -> str:
    with open(os.path.join(ASSETS, n), encoding="utf-8") as fh:
        return fh.read()


def fill_page(req: Dict, S: Dict, payload: Dict, replay: Optional[Dict], intro: str, nav: str, panes: str, summary: str,
              clip: bool = False, css: str = "", hint: Optional[bool] = True) -> str:
    """The page around the plots (shared by the report of tabs and the written document, RE1): fonts, uPlot,
    viewer.js, the theme button, the replay bar when there is one. `hint` False: the page places the zoom hint
    itself, beside its first live plot (R48-C7) - or has none."""
    lang = req.get("lang", "en")
    title = html.escape(names_ltr(req.get("title") or "Signal Viewer report"))
    if lang == "he":
        intro, nav, panes, summary = page_ltr(intro), page_ltr(nav), page_ltr(panes), page_ltr(summary)
        payload = {**payload, "tabs": [{**t, "plots": [{**p, "signals": [{**g, **({"label": names_ltr(g["label"], True)} if g.get("label") else {})} for g in p.get("signals") or []]}
                                                     for p in t.get("plots") or []]} for t in payload.get("tabs") or []]}      # (the legend is written by the page itself)
    data_json = json.dumps(shared_times(payload), separators=(",", ":")).replace("</", "<\\/")
    from app import report_brand                 # TR20: the report's signature (off by default: today's header)
    b = None if clip else report_brand.brand(req)
    foot = '<p class="sv-brand-foot">%s</p>' % html.escape(b["footer"]) if b and b.get("footer") else ""
    made = "%s %s" % (S["generated"], datetime.now().strftime("%Y-%m-%d %H:%M"))
    from app.reportparts_verdicts import STAMP
    panes, once = re.subn(r"(<p\b[^>]*><em>(?:%s)</em>(?:(?!</p>).)*)</p>" % "|".join(STAMP), lambda m: "%s · %s</p>" % (m[1], made), panes, count=1, flags=re.S)
    if once:                                     # an automatic report: one line says what it is about, of when, and when it was made
        made = ""
    return TEMPLATE.format(brand=report_brand.html_header(b), author=("" if once else " · ") + html.escape(b["author"]) if b and b.get("author") else "",
        lang=lang, dir="rtl" if lang == "he" else "ltr", theme="dark" if req.get("theme") == "dark" else "light",
        title=title, uplot_css=_asset("uPlot.min.css"), css=_fonts_css() + CSS + (REPLAY_CSS if replay else "") + (CLIP_CSS if clip else "") + css + (report_brand.BRAND_CSS if b else ""), made=made, theme_label=S["theme"], intro=intro,
        # one zoom for the tab's time plots (a replay page has its own: one time for the page)
        link_btn="" if replay else '<button id="link" aria-pressed="true" title="%s" hidden>&#128279;</button>' % html.escape(S["link"]), hint=hint_html(S, replay) if hint else "",
        nav=nav, panes=panes, summary=summary, data=data_json, body_class=(' class="replay"' if replay["compact"] else ' class="live"') if replay else "",
        bar=_replay_bar(S) if replay else "", footer=foot + ("" if clip and not replay else _last_line(S, bool(replay))),
        uplot_js=_asset("uPlot.iife.min.js"), viewer_js=_asset("viewer.js"),
        answer_js="<script>%s</script>\n" % _asset("answer.js") if '"answer": {' in data_json or '"answer":{' in data_json else "")


def hint_html(S: Dict, replay: Optional[Dict]) -> str:
    """How to use the live plots: a line of small print, once on the page."""
    return '<p class="hint">%s</p>' % ((S["rpHint"] if replay["compact"] else S["lvHint"]) if replay else S["hint"])


def plot_section_html(p: Dict, pi: int, S: Dict, theme: str, stats: str) -> str:
    """One plot of the page: its heading, caption and the place viewer.js draws it (index `pi` of its tab's plots);
    a map / 3D view in its own frame, a spectrogram / XYZ as a picture."""
    heading = html.escape(p["title"] or "%s %d" % (S["plot"], pi + 1))
    caption = '<p class="caption">%s</p>' % html.escape(p["caption"]) if p["caption"] else ""
    if p["mode"] in ("geo", "3d"):                    # L11 / 1.26: the map's (or the 3D view's) own offline page, in a frame
        frame = ('<iframe class="mapframe" title="%s" sandbox="allow-scripts" srcdoc="%s"></iframe>' % (heading, html.escape(p["geo_html"], quote=True))) \
            if p.get("geo_html") else ""
        return '<section class="plot" data-p="%d"><p class="ptitle">%s</p>%s%s</section>' % (pi, heading, caption, frame)
    if p["mode"] in ("spec", "xyz", "hist", "contour"):      # TB3 / TB4: a histogram, filled contours - pictures too
        img = '<img class="specimg%s" alt="%s" src="data:image/png;base64,%s">' % (
            " xyzimg" if p["mode"] in ("xyz", "contour") else "", heading, _spec_png(p, theme)) \
            if p.get("spec") or p.get("xyz") or p.get("hist") or p.get("contour") else ""
        return '<section class="plot" data-p="%d"><p class="ptitle">%s</p>%s%s</section>' % (pi, heading, caption, img)
    return ('<section class="plot" data-p="%d"><p class="ptitle">%s</p>%s<div class="legend"></div>'
            '<div class="canvas"></div>%s</section>' % (pi, heading, caption, stats))


# ---- R1: the replay page ------------------------------------------------------------------------
# The HTML report of one tab with ONE time for the whole page: a click on any plot, the timeline under
# the plots or Play moves the cursor in every time plot and the markers on every map; a drag zooms every
# time plot. It opens on the moment the user was looking at (`t`; `#t=` in the address keeps a later one).

REPLAY_URL = "https://github.com/DavidAlpert11/SignalViewer"
_LEVELS = ("error", "warning", "note", "finding")


def _replay(r) -> Optional[Dict]:
    """The replay part of a request, checked: numbers finite, at most 500 marks with short texts."""
    if not isinstance(r, dict):
        return None
    def num(v):
        try:
            v = float(v)
        except (TypeError, ValueError):
            return None
        return v if np.isfinite(v) else None
    ext = r.get("extent")
    extent = [num(ext[0]), num(ext[1])] if isinstance(ext, (list, tuple)) and len(ext) == 2 else None
    if extent and (extent[0] is None or extent[1] is None or extent[1] <= extent[0]):
        extent = None
    events = []
    for e in (r.get("events") or [])[:500]:
        if not isinstance(e, dict) or num(e.get("t")) is None:
            continue
        lvl = e.get("level") if e.get("level") in _LEVELS else "note"
        events.append({"t": num(e["t"]), "text": str(e.get("text") or "")[:200], "level": lvl})
    # 1.26: a replay (compact, one zoom for every time plot - the default, as 1.25 sent it) or a live report
    # (the report's layout and tables, each plot zooms alone) - the same one time either way
    return {"t": num(r.get("t")), "extent": extent, "events": events,
            "compact": r.get("compact") is not False, "link": r.get("link") is not False}


def story_of(store, tab: Dict, replay: Dict, lang: str) -> List[Dict]:
    """P10: the Story's moments of one tab (svcore/story.py): the replay's marks, and from the tab's first Map
    (a 3D Map or a map with objects) its reference object's track, its pair and the places."""
    from svcore.story import moments
    events = replay.get("events") or []
    mp = next((p for p in tab.get("plots", []) if p.get("mode") in ("3d", "geo") and ((p.get("scene") or {}).get("objects") or (p.get("geo") or {}).get("objects"))), None)
    if mp is None:
        return moments([], events, lang=lang)
    geo = mp.get("geo") or {}
    want = [o for o in ((mp.get("scene") or {}).get("objects") or geo.get("objects") or []) if o.get("lat") and o.get("lon") and not o.get("hidden")]
    from app.scene3d import nowhere
    grid = nowhere(store, geo, want)                      # (no place: no ground is known under it)
    try:
        from app.routes.export import acmi_objects
        raw = acmi_objects(want, store)
    except Exception:                                 # a signal not open any more: the marks alone
        return moments([], events, lang=lang)
    objs = []
    for o in raw:
        lat, lon = np.asarray(o["lat"], dtype=float), np.asarray(o["lon"], dtype=float)
        ok = np.isfinite(lat) & np.isfinite(lon)
        g, step = np.full(len(lat), np.nan), None
        if ok.any() and not grid:
            idx = np.flatnonzero(ok)[:: max(1, int(ok.sum()) // 600)]          # the ground: ~600 points, interpolated
            from app import basemap
            got, steps = basemap.ground_and_step(lat[idx], lon[idx])
            gg = np.asarray(got, dtype=float)
            if np.isfinite(gg).any():
                step = float(np.nanmax(steps))
                g = np.interp(np.arange(len(lat)), idx, np.where(np.isfinite(gg), gg, np.nanmedian(gg)))
        objs.append({"name": o["name"], "t": o["t"], "lat": lat, "lon": lon, "alt": o["alt"], "ground": g if np.isfinite(g).any() else None, "step": step, "plain": grid,
                     "roll": o["roll"]})
    places = [p for p in (geo.get("places") or []) if isinstance(p, dict) and (p.get("kind") or "point") == "point"]
    sc = mp.get("scene") or {}
    pair = {"primary": sc.get("primary") or geo.get("primary"), "secondary": sc.get("secondary") or geo.get("secondary")}
    out = moments(objs, events, pair, places, "imperial" if geo.get("units") == "imperial" else "metric", lang)
    return _from_the_list(store, out, {str(o["name"]): str(o["lat"]).split("/", 1)[0] for o in want if o.get("name")}, lang)


def _from_the_list(store, out: List[Dict], run_of: Dict[str, str], lang: str) -> List[Dict]:
    """A solution's largest error is said with the numbers of the one list of what departed (app/departures.py): the line over the
    map, the navigation's screen and the film do not give one event three sizes."""
    from app.departures import short_of
    from app.departures import departures
    for m in out:
        rid = run_of.get(str(m.get("object")))
        if m["kind"] != "largest_error" or rid is None or rid not in store.runs:
            continue
        try:
            it = next((i for i in departures(store, rid, lang)["items"] if i["stage"] == "navigation" and i.get("object") == m["object"]), None)
        except Exception:                                # (the film is a bonus: it says what it measured itself)
            return out
        if it:
            m.update(t=round(float(it["at"]), 3), title=STORY_FAR[lang if lang in STORY_FAR else "en"], text=short_of(it, lang) + ".")
    out.sort(key=lambda m: m["t"])
    return out


STORY_FAR = {"en": "Where the navigation went farthest", "he": "כאן הניווט התרחק הכי הרבה"}


STORY_WORDS = {"en": {"title": "The flight in {n} moments", "time": "Time", "what": "Moment", "said": "What happened"},
               "he": {"title": "הטיסה ב-{n} רגעים", "time": "זמן", "what": "רגע", "said": "מה קרה"}}


def _story_parts(store, req: Dict) -> tuple:
    """P10: PDF / Word - "The flight in N moments": a table of the first Map's moments (time, title, sentence)
    and the 3D picture at the first four. Returns (sections, [(caption, png)])."""
    lang = "he" if req.get("lang") == "he" else "en"
    W = STORY_WORDS[lang]
    events = [{"t": n.get("t"), "text": n.get("text"), "level": "note"} for n in req.get("notes") or []]
    for tab in req.get("tabs") or []:
        mp = next((p for p in tab.get("plots", []) if p.get("mode") in ("3d", "geo") and ((p.get("scene") or {}).get("objects") or (p.get("geo") or {}).get("objects"))), None)
        if mp is None:
            continue
        ms = story_of(store, tab, {"events": events}, lang)
        if not ms:
            return [], []
        sec = {"title": W["title"].format(n=len(ms)), "table": {"head": [W["time"], W["what"], W["said"]],
               "rows": [[f"{m['t']:.1f} s", m["title"], m["text"]] for m in ms]}}
        pics = []
        try:
            from app import scene3d
            sd = scene3d.scene_data(store, mp)
            for m in ms[:4]:
                for o in sd["objects"]:
                    o["at"] = int(np.clip(np.searchsorted(o["t"], m["t"]), 0, len(o["t"]) - 1))
                pics.append((f"{m['t']:.1f} s · {m['title']}", scene3d.render(sd, "png", "light", 1.0, size=(6.0, 4.2))))
        except Exception:                             # the table is enough when the scene cannot be drawn
            pics = []
        return [sec], pics
    return [], []


def _replay_bar(S: Dict) -> str:
    return ('<div id="rp" role="group" aria-label="%(tl)s"><button id="rp-start" title="%(st)s" aria-label="%(st)s">&#9198;</button>'
            '<button id="rp-play" title="%(pl)s (Space)" aria-label="%(pl)s">&#9654;</button>'
            '<button id="rp-storybtn" hidden></button>'
            '<div id="rp-track" role="slider" tabindex="0" aria-label="%(tl)s" dir="ltr"><div id="rp-fill"></div><div id="rp-marks"></div><div id="rp-head"></div></div>'
            '<span id="rp-clock"></span><select id="rp-speed" title="%(sp)s" aria-label="%(sp)s">%(opts)s</select>'
            '<div id="rp-story" role="status" aria-live="polite" hidden><b id="rp-story-title"></b><span id="rp-story-text"></span>'
            '<span class="rp-story-nav"><button id="rp-story-prev">&#9664;</button><span id="rp-story-n"></span><button id="rp-story-next">&#9654;</button></span></div></div>'
            % {"tl": S["rpTimeline"], "st": S["rpStart"], "pl": S["rpPlay"], "sp": S["rpSpeed"],
               "opts": "".join('<option value="%s"%s>×%s</option>' % (v, " selected" if v == "1" else "", v) for v in ("0.5", "1", "2", "5", "10", "30"))})


def _brand_footer(S: Dict) -> str:
    """The page says where it came from: the one line a colleague who receives it needs to get the app. Its link is the only one to
    the web the application puts in a page by itself (the page asks nothing of the web: it stays one offline file)."""
    return ('<footer class="brand"><span class="brand-mark" aria-hidden="true">&#8767;</span><span><b>%s</b> · %s</span>'
            '<a href="%s" target="_blank" rel="noopener">%s &#8594;</a></footer>' % (S["rpMade"], S["rpTag"], REPLAY_URL, S["rpGet"]))


def _last_line(S: Dict, replay: bool) -> str:
    """A replay page's brand line, another report's plain one; nothing where the user left it out (Settings ▸ Reports)."""
    from app import prefs
    if prefs.ui_settings().get("reportMadeLine") is False:
        return ""
    return _brand_footer(S) if replay else "<footer>Signal Viewer</footer>"


REPLAY_CSS = """
footer.brand{display:flex;align-items:center;gap:10px;flex-wrap:wrap}footer.brand a{color:var(--amber);font-weight:600;text-decoration:none;margin-inline-start:auto}
.brand-mark{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:6px;background:var(--amber);color:var(--amber-ink);font-weight:700}
body.replay main{max-width:1680px;padding:20px 20px 88px}
body.replay header{margin-bottom:8px}body.replay h1{font-size:21px}
body.replay .tabpane:not([hidden]){display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,620px),1fr));gap:14px;align-items:start}
body.replay .plot{margin:0}body.replay .plot table{display:none}
body.replay .mapframe{height:440px}
body.live main{padding-bottom:88px}
#rp{position:fixed;inset:auto 0 0 0;display:flex;align-items:center;gap:10px;padding:10px 18px;background:var(--panel);border-top:1px solid var(--line);z-index:5;box-shadow:0 -6px 18px rgba(0,0,0,.08)}
#rp button{border:1px solid var(--line);background:var(--bg);border-radius:8px;width:34px;height:30px;line-height:1}
#rp-play{background:var(--amber)!important;color:var(--amber-ink);border-color:var(--amber)!important;font-size:13px}
#rp-track{position:relative;flex:1;height:30px;cursor:pointer;touch-action:none;outline-offset:3px}
#rp-track::before{content:"";position:absolute;inset:13px 0;border-radius:3px;background:var(--line)}
#rp-fill{position:absolute;top:13px;height:4px;left:0;border-radius:3px;background:var(--amber);opacity:.55}
#rp-head{position:absolute;top:5px;width:4px;height:20px;margin-left:-2px;border-radius:2px;background:var(--amber);box-shadow:0 0 0 3px var(--panel)}
#rp-marks i{position:absolute;top:3px;width:3px;height:9px;margin-left:-1.5px;border-radius:1px;background:var(--muted);cursor:pointer}
#rp-marks i.error{background:#d64545}#rp-marks i.warning{background:#d9912b}#rp-marks i.finding{background:#d64545;height:11px;width:7px;margin-left:-3.5px;border-radius:50%}
#rp-storybtn{width:auto!important;padding:0 10px;font-weight:600;white-space:nowrap}#rp-storybtn.on{background:var(--amber)!important;color:var(--amber-ink);border-color:var(--amber)!important}
#rp-marks i.story{top:0;width:9px;height:9px;margin-left:-4.5px;border-radius:1px;transform:rotate(45deg);background:var(--amber);border:1px solid var(--panel);z-index:1}
#rp-story{position:fixed;left:50%;bottom:64px;transform:translateX(-50%);max-width:min(560px,92vw);display:flex;flex-direction:column;gap:3px;padding:10px 14px;background:var(--panel);border:1px solid var(--line);border-inline-start:5px solid var(--amber);border-radius:10px;box-shadow:0 8px 28px rgba(0,0,0,.22);z-index:6;cursor:pointer}
#rp-story[hidden]{display:none}#rp-story.error{border-inline-start-color:#d64545}#rp-story.warning{border-inline-start-color:#d9912b}#rp-story.note{border-inline-start-color:#4f8cff}
#rp-story b{font-size:15px;color:var(--ink-strong)}#rp-story span{font-size:14px}
.rp-story-nav{display:flex;align-items:center;gap:8px;align-self:flex-end;color:var(--muted);font-size:12px!important}
#rp-story button{width:26px;height:24px}
#rp-clock{min-width:9ch;text-align:end;font-variant-numeric:tabular-nums;color:var(--ink-strong)}
#rp-speed{font:inherit;color:inherit;background:var(--bg);border:1px solid var(--line);border-radius:6px;padding:3px 4px}
@media print{#rp{display:none}}
@media (prefers-reduced-motion:reduce){#rp-fill,#rp-head{transition:none}}
"""


# the page of a Confluence copy (build_html(clip=True), app/report_clip.py): no frame of its own
CLIP_CSS = """
body{background:transparent}main{max-width:none;padding:4px 2px 6px}header{margin-bottom:6px}h1{font-size:18px}
.plot{margin:0 0 12px}.hint{margin:0 0 8px}
"""


TEMPLATE = """<!doctype html>
<html lang="{lang}" dir="{dir}" data-theme="{theme}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>{uplot_css}</style><style>{css}</style></head>
<body{body_class}><main>
<header><div style="flex:1">{brand}<h1>{title}</h1><div class="meta">{made}{author}</div></div>
{link_btn}<button id="theme" title="{theme_label}" aria-label="{theme_label}"><svg width="14" height="14" viewBox="0 0 16 16" aria-hidden="true" style="vertical-align:-2px"><circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M8 1.5a6.5 6.5 0 0 1 0 13z" fill="currentColor"/></svg></button></header>
{intro}
{hint}
{nav}{panes}
{summary}
{footer}
</main>
{bar}
<script type="application/json" id="sv-data">{data}</script>
<script>{uplot_js}</script>
{answer_js}<script>{viewer_js}</script>
</body></html>"""


# =============================================================================
# STATIC FIGURES (PDF / Word / PNG / SVG) with matplotlib
# =============================================================================

def word_ltr(doc) -> None:
    """The same in a Hebrew Word document (page_ltr): every text of it but the code's, once, when it is whole."""
    from docx.oxml.ns import qn
    for el in doc.element.body.iter(qn("w:t")):
        fonts = el.getparent().find("%s/%s" % (qn("w:rPr"), qn("w:rFonts")))
        if el.text and not (fonts is not None and fonts.get(qn("w:ascii")) == "Consolas"):
            el.text = names_ltr(el.text, True)


_NATIVE_BIDI: Optional[bool] = None


def _native_bidi() -> bool:
    """Matplotlib 3.11+ lays text out with libraqm, which orders Hebrew itself - reordering it here too would
    print it backwards (found 2026-11-18: every Hebrew line of the PDF reports read right-to-left reversed)."""
    global _NATIVE_BIDI
    if _NATIVE_BIDI is None:
        try:
            from matplotlib import ft2font
            _NATIVE_BIDI = bool(getattr(ft2font, "__libraqm_version__", None))
        except Exception:                   # no matplotlib: nothing draws text anyway
            _NATIVE_BIDI = False
    return _NATIVE_BIDI


_HEB = re.compile(r"[\u0590-\u05FF]")
_SIGNED = re.compile(r"(?<![\w.)\]])([-+\u2212])(?=\d|\.\d)")
_ISOLATES = {0x2066: None, 0x2067: None, 0x2068: None, 0x2069: None}
_ISOLATES_BUT_LTR = {0x2067: None}


_HEB_FILE = re.compile(r"(?:^|(?<=[\s,;:()\"\u2067-\u2069<>]))[^\s,;:()\"\u2066-\u2069<>]*[\u0590-\u05FF][^\s,;:()\"\u2066-\u2069<>]*\.[A-Za-z][A-Za-z0-9]{1,7}\b")


_HELD = re.compile(r"([\u2066-\u2068][^\u2066-\u2069]*(?:[\u2066-\u2068][^\u2066-\u2069]*\u2069[^\u2066-\u2069]*)*\u2069)")
_UNIT = "m/s²|m/s2|m/s|km/h|km|mm|cm|µm|m|ms|s|rad/s|rad|deg/s|deg|kHz|MHz|Hz|kg|g|kN|N|kW|W|mV|V|mA|A|bar|kPa|Pa|l/min|rpm|kB|MB|ft|kt|NM"
_WORD = r"[\w./\\@#%°²³µΩ\[\]-]"
# a run of Latin words with the numbers and signs inside it (a sentence that ends is not inside it: "RMS 1.152. 11"), a number with
# its Latin unit - the page's own rule (frontend/src/i18n/drawn.ts RUN)
_LATIN_RUN = re.compile(rf"(?<![\w.)\]])[-\u2212]?\d[\d.,]*[ \u00a0]?(?:{_UNIT})(?![\w/])|(?<![\w.)\]])-?(?:\.{{0,2}}[/\\])?(?:\d[\d_.]*)?[A-Za-z](?:(?![\u0590-\u05FF]){_WORD})*"
                        rf"(?:(?<![.:])(?:[ _×]+|:)(?![\d.,]+[ \u00a0][\u0590-\u05FF])[A-Za-z0-9](?:(?![\u0590-\u05FF]){_WORD})*)*|(?<=[\u0590-\u05FF]-)[A-Za-z](?:(?![\u0590-\u05FF]){_WORD})*")
_RUN_END = re.compile(r"[.:·,\s-]+$")
_NUM1 = r"(?:\d{4}-\d\d-\d\d )?[-\u2212]?\d(?:[\d.,:]*\d)?"
_END1 = rf"(?:[\u2066\u2068]{_NUM1}\u2069|{_NUM1})"
_RANGE = re.compile(rf"(?<![\w.\u2066–-]){_END1}[ \u00a0\u2060]*–[ \u00a0\u2060]*{_END1}(?![\w–]|\u2069)")


def ranges_ltr(text: str) -> str:
    """"from – to" is one piece, read from left to right, in every place of a Hebrew page: "50.8 – 55.8" never "55.8 – 50.8"."""
    return _RANGE.sub(lambda m: "\u2066%s\u2069" % m[0], text) if "–" in text else text


def names_ltr(text: str, page: bool = False) -> str:
    """A file's Hebrew name with its ending where it belongs ("ניסוי_3.csv" read "csv.3_ניסוי" in a line of either direction); in a
    Hebrew line (`page`: any line of a Hebrew page) also each run of Latin words, a number with its unit, and a range."""
    text = _HEB_FILE.sub(lambda m: "\u2066%s\u2069" % m[0], text)
    hebrew = bool(_HEB.search(_HELD.sub("", text)))
    if hebrew:
        def hold(m):
            tail = _RUN_END.search(m[0])
            body = m[0][:tail.start()] if tail else m[0]
            return "\u2066%s\u2069%s" % (body, m[0][len(body):])
        text = "".join(x if k % 2 else _LATIN_RUN.sub(hold, x) for k, x in enumerate(_HELD.split(text)))
    return ranges_ltr(text) if hebrew or page else text


_NOT_SAID = re.compile(r"(<(script|style|title|code|pre|textarea|svg|math)\b[\s\S]*?</\2>|<(?:\"[^\"]*\"|'[^']*'|[^'\">])*>)", re.I)


def page_ltr(body: str) -> str:
    """Every text of a Hebrew page's HTML with its names, numbers and ranges held (names_ltr) - one place for all that is written in it."""
    parts = _NOT_SAID.split(body)                       # (text, tag, the tag's name, text, ...)
    for k in range(0, len(parts), 3):
        if re.search(r"[A-Za-z\u0590-\u05FF–]", parts[k]):
            t = html.unescape(parts[k])
            held = names_ltr(t, True)
            if held != t:
                parts[k] = html.escape(held, quote=False)
    return "".join(x for k, x in enumerate(parts) if k % 3 != 2)


def plt_fonts() -> List[str]:
    """The fonts a picture's text is drawn with (they have Hebrew letters; a fixed-width one may not)."""
    import matplotlib
    return [str(x) for x in matplotlib.rcParams["font.family"]]


_HELD_LTR = re.compile(r"\u2066([^\u2066-\u2069]*)\u2069|\u2068([A-Za-z][^\u2066-\u2069]*)\u2069")
_NUM = r"\d(?:[-+.,:/]?\d)*"
_H = "\u0590-\u05FF"
_LATIN = rf"(?:{_NUM})?[A-Za-z](?:[^{_H}\ue000-\uf8ff]*[A-Za-z0-9])?"          # (\ue000 ...: a held piece's place)
_IN_RTL = re.compile(rf"[{_H}]+|{_LATIN}|{_NUM}[%°]?|.", re.S)
_IN_LTR = re.compile(rf"[{_H}](?:[^A-Za-z{_H}]*[{_H}0-9])*|{_NUM}[%°]?|.", re.S)
_SIGNED_NUM = re.compile(rf"(?<![\w.)\]])([-+\u2212])({_NUM}(?:[eE][-+]?\d+)?[%°]?)")
_MIRROR = str.maketrans("()[]{}<>", ")(][}{><")


def _said_rtl(text: str) -> str:
    """A right-to-left line that shows as its isolates and signs ask, with no mark in it: matplotlib's PDF has no glyph for the marks
    and draws the letters around one over each other. The pieces are put in the order they are seen, from left to right, and then
    given in the order from which the line's own direction makes that ("ניסוי_3.csv" as "csv.ניסוי_3", "-9.82" as "9.82-")."""
    held: List[List[str]] = []

    def hold(pieces: List[str]) -> str:
        held.append(pieces)
        return chr(0xE000 + len(held) - 1)

    def seen_ltr(t: str) -> List[str]:                   # the pieces from left to right; a Hebrew one is written as it is read
        return [q for p in _IN_LTR.findall(t) for q in (seen_rtl(p) if _HEB.match(p) else [p])]

    def seen_rtl(t: str) -> List[str]:
        out: List[str] = []
        for p in reversed(_IN_RTL.findall(t)):
            k = ord(p[0]) - 0xE000
            out += held[k] if 0 <= k < len(held) else list(p) if re.search(r"[A-Za-z]", p) else [p.translate(_MIRROR) if len(p) == 1 else p]
        return out

    text = _HELD_LTR.sub(lambda m: hold(seen_ltr(m[1] if m[1] is not None else m[2])), text.translate(_ISOLATES_BUT_LTR))
    text = _SIGNED_NUM.sub(lambda m: m[0] if re.search(rf"[A-Za-z][^{_H}\ue000-\uf8ff]*$", m.string[:m.start()]) else hold([m[1], m[2]]), text.translate(_ISOLATES))
    seen = seen_rtl(text)
    # what the line's direction will keep from left to right by itself: from a Latin letter to the last letter or digit before Hebrew
    out, k = [], 0
    while k < len(seen):
        e = k
        if re.match(r"[A-Za-z]", seen[k]) or re.match(r"\d", seen[k]) and k + 1 < len(seen) and re.match(r"[A-Za-z]", seen[k + 1]):
            j = k
            while j < len(seen) and not _HEB.search(seen[j]):
                e = j if re.search(r"[A-Za-z0-9]", seen[j]) else e
                j += 1
            out.append("".join(seen[k:e + 1]))
        else:
            out.append(seen[k].translate(_MIRROR) if len(seen[k]) == 1 else seen[k])
        k = e + 1
    return "".join(reversed(out))


def _bidi(text: str, rtl: bool = False) -> str:
    """`rtl`: the line belongs to a right-to-left paragraph even when it opens with a name in Latin letters. Unicode
    isolates (the report's names and numbers in a Hebrew sentence, IV9) are for the page and Word: a picture's text
    lays out without them (_said_rtl)."""
    if not text:
        return ""
    first = re.search(r"[A-Za-z\u0590-\u05FF]", text)
    if (rtl or first and _HEB.match(first[0])) and _HEB.search(text):
        text = _said_rtl(names_ltr(text))
        if _native_bidi():
            return "\u200f" + text if rtl else text
    text = text.translate(_ISOLATES)
    if rtl or _HEB.search(text):
        # a signed number in a Hebrew line ("-9.82 ב-35.4 ש'"): a left-to-right mark before its sign keeps the sign on
        # the number's left - else the bidi algorithm sends it to the right end ("9.82-"); the page and Word have the isolates
        text = _SIGNED.sub("\u200e\\1", text)
    if _native_bidi():
        return "\u200f" + text if rtl else text      # a right-to-left mark first: the line's base direction
    try:
        from bidi.algorithm import get_display
    except ImportError:                 # optional: Hebrew then shows in logical order
        return text
    try:
        return get_display(text, base_dir="R") if rtl else get_display(text)
    except Exception:                   # odd text: draw it as it is rather than fail the report
        log.debug("bidi failed for %r", text[:40], exc_info=True)
        return text


FIG_THEME = {
    "light": {"bg": "#ffffff", "fg": "#1f2a36", "grid": "#e6ebf0", "axis": "#5a6979"},
    "dark": {"bg": "#121820", "fg": "#dde4ec", "grid": "#222c39", "axis": "#8e9cad"},
}


def _fit_y_to_window(ax, ax2, pdata: Dict):
    """A plot of a stretch (`range`) scales its y axis to the stretch, as the page's live plot does - not to the
    whole recording, which squeezed a failure's few seconds into a line at the top."""
    r0, r1 = pdata["range"]
    for axis, right in ((ax, False), (ax2, True)):
        if axis is None:
            continue
        lo, hi = np.inf, -np.inf
        for s in pdata["signals"]:
            x, y = s.get("x"), s.get("y")
            if x is None or not len(x) or s.get("state") or (ax2 is not None and (s.get("axis") == "right") != right):
                continue
            x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
            v = y[(x >= r0) & (x <= r1) & np.isfinite(y)]
            if len(x) > 1 and x[0] <= r1 and x[-1] >= r0 and np.all(np.isfinite(y)) and np.all(np.diff(x) > 0):
                # a line with no sample inside the stretch (a limit drawn end to end) still crosses it: keep it in view
                v = np.concatenate([v, np.interp([max(r0, x[0]), min(r1, x[-1])], x, y)])
            if len(v):
                lo, hi = min(lo, float(v.min())), max(hi, float(v.max()))
        if np.isfinite(lo) and np.isfinite(hi):
            pad = (hi - lo) * 0.06 or max(abs(hi) * 0.05, 1e-9)
            axis.set_ylim(lo - pad, hi + pad)


def _note_words(ax, tv: float, text: str, pdata: Dict) -> None:
    """A note's words beside its line, whole: on the side with the room, in as many lines as they need (cut to 40 letters, a
    sentence said half of what was written)."""
    import textwrap
    lo, hi = pdata["range"] if pdata.get("range") else ax.get_xlim()
    at = (tv - lo) / ((hi - lo) or 1.0)
    left = at > 0.6                                       # written towards the longer side
    room = max(18, int(150 * (at if left else 1 - at)))
    ax.annotate(_bidi("\n".join(textwrap.wrap(text, room)[:6])), (tv, 1), xycoords=("data", "axes fraction"), xytext=(-3 if left else 3, -4),
                textcoords="offset points", fontsize=6.5, color="#3D8BFD", ha="right" if left else "left", va="top")


def draw_axes(ax, pdata: Dict, theme: str = "light"):
    th = FIG_THEME.get(theme, FIG_THEME["light"])
    ax.set_facecolor(th["bg"])
    names: List[tuple] = []                  # the states' names, placed once the time axis is set (A5)
    for sp in ax.spines.values():
        sp.set_color(th["grid"])
    ax.tick_params(colors=th["axis"], labelsize=8)
    ax.grid(True, color=th["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    mode = pdata["mode"]
    if mode == "xyz":
        _draw_xyz(ax, pdata, th)
        return
    if mode == "hist":
        _draw_hist(ax, pdata, th)
        return
    if mode == "contour":
        _draw_contour(ax, pdata, th)
        return
    if mode == "env":
        e = pdata.get("env")
        if e is not None:
            c = pdata.get("envColor") or TRACE_COLORS[0]
            ax.fill_between(e["t"], e["min"], e["max"], color=c, alpha=0.15, linewidth=0)
            ax.fill_between(e["t"], e["lo"], e["hi"], color=c, alpha=0.35, linewidth=0)
            ax.plot(e["t"], e["median"], color=c, linewidth=1.4)
            if pdata.get("range"):
                ax.set_xlim(*pdata["range"])
        return
    if mode == "spec":
        sp = pdata.get("spec")
        if sp:
            ax.imshow(sp["img"], origin="lower", aspect="auto", extent=sp["extent"], cmap="viridis", interpolation="nearest")
            ax.set_ylabel("Hz", color=th["axis"], fontsize=8)
            ax.grid(False)
            if pdata["signals"]:
                ax.set_title(_bidi(pdata["signals"][0]["label"]), fontsize=8, color=th["axis"], loc="left")
        return
    ax2 = None
    if mode == "time" and any(s.get("axis") == "right" for s in pdata["signals"]):
        ax2 = ax.twinx()                             # T47: the signals on the right axis
        ax2.tick_params(colors=th["axis"], labelsize=8)
        for sp in ax2.spines.values():
            sp.set_color(th["grid"])
        # RE2: each axis says whose it is - its lines' names, the right one in its (first) line's colour
        right = [x for x in pdata["signals"] if x.get("axis") == "right"]
        left = [x for x in pdata["signals"] if x.get("axis") != "right"]
        ax2.set_ylabel(_bidi(", ".join(with_unit(x) for x in right)), color=right[0]["color"], fontsize=8, fontweight="bold")
        ax2.tick_params(axis="y", colors=right[0]["color"])
        ax2.spines["right"].set_color(right[0]["color"])
        if left:
            ax.set_ylabel(_bidi(", ".join(with_unit(x) for x in left)), color=th["axis"], fontsize=8)
    elif mode == "time" and pdata.get("yLabel", y_label(pdata["signals"])):
        # M5 (student review): a lab report's plot names its value axis - the plot's own label, else the signals' unit
        ax.set_ylabel(_bidi(pdata.get("yLabel") or y_label(pdata["signals"])), color=th["axis"], fontsize=8)
    for s in pdata["signals"]:
        x, y = s.get("x"), s.get("y")
        if x is None or not len(x):
            continue
        # N3: the line's style as drawn in the app (dashed / dotted / dash-dot)
        ls = LINE_STYLES.get(s.get("style") or "", "-")
        if ax2 is not None and s.get("axis") == "right":
            ax2.plot(x, y, color=s["color"], linewidth=float(s.get("width") or 1.5) * 0.8, linestyle=ls, label=_bidi(s["label"]))
            _alone(ax2, x, y, s)
            continue
        kw = dict(color=s["color"], linewidth=float(s.get("width") or 1.5) * 0.8, label=_bidi(s["label"]))
        if not s.get("state"):
            kw["linestyle"] = ls
        if mode == "time" and s.get("state") and s.get("states") and any(not o.get("state") for o in pdata["signals"]):
            # RP1: a state next to values is a band of its states along the top (as the app's lane and the HTML)
            pal = STATE_DARK if int(th["bg"][1:3], 16) < 128 else STATE_LIGHT
            st = s["states"]
            lane = sum(1 for o in pdata["signals"][:pdata["signals"].index(s)] if o.get("state") and o.get("states"))
            y1 = 1.0 - lane * 0.07
            for i, p in enumerate(st):
                end = st[i + 1][0] if i + 1 < len(st) else (s.get("statesEnd") if s.get("statesEnd") is not None else x[-1])
                ax.axvspan(p[0], end, ymin=y1 - 0.06, ymax=y1, color=pal[int(round(p[2] if len(p) > 2 else i)) % len(pal)], lw=0)
                names.append((p[0], end, str(p[1]), y1 - 0.03, None))
            continue
        if mode == "time" and s.get("state"):
            ax.step(x, y, where="post", **kw)
            sts = s.get("states") or []
            for i, (tv, val, *_c) in enumerate(sts):
                if i:
                    ax.axvline(tv, color=s["color"], alpha=0.45, linewidth=0.8)
                names.append((tv, sts[i + 1][0] if i + 1 < len(sts) else x[-1], str(val), None, s["color"]))
        else:
            ax.plot(x, y, **kw)
            _alone(ax, x, y, s)
    if mode == "step":
        ax.set_xlabel("ש'" if pdata.get("lang") == "he" else "s", color=th["axis"], fontsize=8)
        ax.axhline(1.0, color=th["axis"], linewidth=0.6, linestyle=":")
    if mode == "fft":
        ax.set_xlabel("Hz", color=th["axis"], fontsize=8)
        if pdata.get("log"):
            ax.set_yscale("log")
        if pdata.get("logx"):                        # ANC C5: a frequency response, on log frequency
            ax.set_xscale("log")
            if pdata.get("yLabel"):
                ax.set_ylabel(pdata["yLabel"], color=th["axis"], fontsize=8)
    elif mode == "xy":
        ax.set_xlabel(_bidi(pdata.get("xLabel", "")), color=th["axis"], fontsize=8)
    elif mode == "time":                                     # seconds, once per figure, small (a picture has no hover to say it)
        he = pdata.get("lang") == "he"
        lo, hi = pdata["range"] if pdata.get("range") else ax.get_xlim()
        clock = is_clock(lo) and is_clock(hi)
        if clock:                                            # the time of day, as the app's axis (svcore/time_axis.clock_ticks)
            from matplotlib.ticker import FixedFormatter, FixedLocator
            at = clock_splits(float(lo), float(hi))
            ax.xaxis.set_major_locator(FixedLocator(at))
            ax.xaxis.set_major_formatter(FixedFormatter(clock_ticks(at) or []))
        ax.set_xlabel(_bidi(("שעה" if clock else "זמן [ש']") if he else "Time of day" if clock else "Time [s]", he), color=th["axis"], fontsize=7)
    if mode == "time":
        for c in pdata.get("conds") or []:                   # RP: the conditions shaded as in the app (a moment stays a line)
            for a, b in c.get("iv") or []:
                if b > a:
                    ax.axvspan(a, b, color=c.get("color") or "#E5534B", alpha=0.14, linewidth=0)
                else:
                    ax.axvline(a, color=c.get("color") or "#E5534B", alpha=0.4, linewidth=0.8)
        for n in pdata.get("notes") or []:                   # the user's notes on time plots
            try:
                tv = float(n.get("t"))
            except (TypeError, ValueError):
                continue
            ax.axvline(tv, color="#3D8BFD", linestyle="--", linewidth=0.8, alpha=0.8)
            try:                                             # T23: a note over a time range is shaded
                t2 = float(n["t2"]) if n.get("t2") is not None else None
            except (TypeError, ValueError):
                t2 = None
            if t2 is not None and t2 > tv:
                ax.axvspan(tv, t2, color="#3D8BFD", alpha=0.1, linewidth=0)
            _note_words(ax, tv, str(n.get("text", "")), pdata)
        cs = pdata.get("cursors") or []                      # FINB: the cursors as on the screen, the span of a pair shaded
        if len(cs) == 2:
            ax.axvspan(min(cs), max(cs), color="#F0A020", alpha=0.12, linewidth=0)
        for c in cs:
            ax.axvline(c, color="#F0A020", linewidth=1.1)
    if mode == "time" and pdata.get("range"):
        ax.set_xlim(*pdata["range"])
        _fit_y_to_window(ax, ax2, pdata)
    if mode == "time" and pdata.get("answer"):
        from app.answer_plot import draw as draw_answer
        draw_answer(ax, pdata, "dark" if int(th["bg"][1:3], 16) < 128 else "light", lambda s: _bidi(s, pdata.get("lang") == "he"), th["bg"])
    if names:
        _state_names(ax, names)
    if mode == "time" and any(x.get("state") for x in pdata["signals"]):
        from matplotlib.ticker import MaxNLocator
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))         # a state's codes are whole numbers: no 0.5, 1.5
    if pdata["signals"]:
        if ax2 is not None:                          # one legend for both axes
            h1, l1 = ax.get_legend_handles_labels()
            h2, l2 = ax2.get_legend_handles_labels()
            leg = ax2.legend(h1 + h2, l1 + l2, fontsize=7.5, loc="best", frameon=True, facecolor=th["bg"], edgecolor=th["grid"])
        else:
            # (over the plot where an answer is drawn: "best" knows its lines, not its words)
            leg = ax.legend(fontsize=7.5, **({"loc": "lower left", "bbox_to_anchor": (0, 1), "ncols": 4, "frameon": False} if pdata.get("answer")
                                             else {"loc": "best", "frameon": True, "facecolor": th["bg"], "edgecolor": th["grid"]}))
        for t in leg.get_texts():
            t.set_color(th["fg"])


def _state_names(ax, names: List[tuple]) -> None:
    """A5: each state's name over its own stretch only - cut with "…", or left out when not even two letters fit
    ("ALT_HOLD" drawn under "LOITER" before); a stretch begun before the plot's start named at its left edge. Fitted
    when drawn, in the figure's final layout (the callers lay it out after draw_axes). `names`: (start, end, text, y as
    a fraction of the axes - a band - or None for a flag at the top, the flag's colour)."""
    from matplotlib.text import Annotation

    class Name(Annotation):
        def __init__(self, a, b, full, **kw):
            super().__init__(full, (a, 1), **kw)
            self.sv = (a, b, full)

        def draw(self, renderer):
            a, b, full = self.sv
            x0, x1 = self.axes.get_xlim()
            a, b = max(a, x0), min(b, x1)
            if b <= a:
                self.set_text("")
                return
            self.xy = (a, self.xy[1])
            T = self.axes.transData
            room = T.transform((b, 0))[0] - T.transform((a, 0))[0] - renderer.points_to_pixels(9 if self.get_bbox_patch() else 4)
            prop = self.get_fontproperties()
            wide = lambda t: renderer.get_text_width_height_descent(t, prop, ismath=False)[0]   # noqa: E731
            t = full
            if wide(t) > room:
                t = next((full[:n] + "…" for n in range(len(full) - 1, 1, -1) if wide(full[:n] + "…") <= room), "")
            self.set_text(t)                        # "": left out (its full name is in the legend's and hover's)
            if t:
                super().draw(renderer)
    for a, b, text, y, colour in names:
        if y is not None:
            nm = Name(a, b, text, xycoords=("data", "axes fraction"), xytext=(2, 0), textcoords="offset points",
                      fontsize=6.5, color="white", va="center", annotation_clip=False)
            nm.xy = (a, y)
            ax.add_artist(nm)
        else:
            ax.add_artist(Name(a, b, text, xycoords=("data", "axes fraction"), xytext=(2, -12), textcoords="offset points",
                               fontsize=7, color="white", bbox=dict(boxstyle="square,pad=0.2", fc=colour, ec="none"),
                               annotation_clip=False))


class ReportNeedsExtra(RuntimeError):
    """T59: PDF / Word reports and images need matplotlib / python-docx (pip extra "reports")."""


def _png_array(b64: str):
    from PIL import Image
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB"))


def _pyplot():
    try:
        import matplotlib
    except ImportError:
        raise ReportNeedsExtra(missing("PDF and Word reports and plot images", "reports")) from None
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def render_figure(pdata: Dict, theme: str = "light", size=(9.0, 3.6), dpi: int = 150):
    plt = _pyplot()
    fig, ax = plt.subplots(figsize=size, dpi=dpi)
    fig.patch.set_facecolor(FIG_THEME.get(theme, FIG_THEME["light"])["bg"])
    draw_axes(ax, pdata, theme)
    if pdata.get("mode") != "xyz":                          # a 3D axes does not take part in tight_layout
        fig.tight_layout()
    return fig


def figure_bytes(fig, fmt: str) -> bytes:
    import matplotlib.pyplot as plt
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, facecolor=fig.get_facecolor())
    plt.close(fig)
    return buf.getvalue()


def build_plot_html(store, spec: Dict, theme: str = "light", lang: str = "en") -> str:
    """One plot as an interactive page (zoom, the lines on and off, values under the pointer) - the
    report's page with just this plot. A map is its own live 3D page."""
    if spec.get("mode") in MAP_MODES:                             # 1.26: the map's live page (three.js, offline)
        from app import scene3d
        return scene3d.build_html(scene3d.scene_data(store, spec), theme, lang)
    return build_html(store, {"title": spec.get("title") or "", "lang": lang, "theme": theme, "notes": spec.get("notes") or [],
                              "tabs": [{"name": "", "plots": [spec]}]})


def build_image(store, spec: Dict, fmt: str, theme: str, scale: float = 1.0) -> bytes:
    """A plot as PNG or SVG; `scale` 2 (or more) gives a PNG with that many times the pixels - for a
    report or a slide (the lines drawn from more points too)."""
    if spec.get("mode") in MAP_MODES:
        from app import scene3d
        return scene3d.render(scene3d.scene_data(store, spec), fmt, theme, scale)
    p = plot_data(store, spec, for_html=False, points=int(4000 * max(1.0, scale)))
    fig = render_figure(p, theme, size=(8, 6) if p.get("mode") in ("xyz", "contour") else (10, 4), dpi=int(200 * scale) if fmt == "png" else 100)
    if p["title"]:
        fig.suptitle(_bidi(p["title"]), fontsize=11, weight="bold", color=FIG_THEME[theme]["fg"])
        fig.subplots_adjust(top=0.88)
    return figure_bytes(fig, fmt)


# =============================================================================
# CP1: A PLOT OR A TAB FOR A CONFLUENCE PAGE (the clipboard)
# =============================================================================
# The whole plot or tab, every sample, is a page attached to the Confluence page (dragged onto it); the HTML macro
# carries only a few lines that fetch that attachment and show it in a frame of its own (its styles and scripts
# cannot touch the page, several share one page). A whole page inside the macro (a first try, 4 MB) stalled the
# owner's editor (2026-11-18): the editor never sees the data now, the reader's browser fetches it.
# The clipboard: text/plain is the macro's lines, text/html the content without scripts (a picture, the statistics
# table, the notes) for a page without the macro, Word or an e-mail.
