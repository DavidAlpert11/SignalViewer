"""Signal Viewer from Python - the same readers as the app, without the window or the server.

    import signalviewer as sv
    rec = sv.load("flight.bin")            # .csv .mat .bin .tlog .ulg
    rec.signals                            # names
    t, y = rec.signal("ATT.Roll")          # numpy arrays (each signal keeps its own time);
                                           # the unit may be left out: "ATT.Roll [deg]"
    df = rec.to_dataframe(["ATT.Roll", "ATT.Pitch"], t0=10, t1=60)   # one time base (pandas)
    rec.info(match="ATT.*")                # unit, rate, kind, min / max of each signal (AG1)
    rec.stats(["ATT.Roll"], where="{MODE.Mode} == \"AUTO\"")    # on all the samples, where a condition holds
    rec.when("ATT.Roll > 30")              # each stretch, their count and total time
    rec.overview()                         # phases; gaps, stuck / saturated signals, spikes
    rec.plot(["ATT.Roll", "ATT.Pitch"], "roll.png", panels=True)   # a picture (min / max per pixel)
    sv.show(t, {"roll": y}, name="from a script")   # into the open app (see push_client)

Map objects and their comparison (L12) - the app's rules and numbers (docs/api.md):

    rec.objects()                          # found objects: name, class, frame, origin, why
    nav = rec.object("XKF1[0]")            # t, lat, lon, alt (NED placed on Earth by its origin), angles, velocity
    cmp = sv.compare_objects(rec, reference="POS", objects=["XKF1[0]", "XKF1[1]"],
                             what=("position", "velocity", "attitude"), frame="ned")
    cmp.values(); cmp.errors(); cmp.stats(); cmp.to_csv("errors.csv"); cmp.to_mat("errors.mat")
    sv.similar(rec)                        # families of similar signals (nav1 / nav2, XKF1[0] / XKF1[1])
    sv.compare_signals(rec, ["nav1.att.roll", "nav2.att.roll"], reference="truth.att.roll")
    sv.map_image(rec, path="map.png"); sv.map_html(rec, path="map.html")
    sv.report(rec, path="report.html", compare=cmp, map=True)   # .pdf / .docx too

From MATLAB or a shell, use the command line instead: `python cli.py --help`.
"""
import contextlib as _contextlib
import os as _os
import sys as _sys
from typing import Callable, Dict, List, Optional, Sequence, Tuple

# T56: installed with pip, the app's own modules (app, svcore), its UI and the examples live in
# signalviewer/_core; from the source folder they are next to this package (backend/).
_CORE = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "_core")
if _os.path.isdir(_CORE) and _CORE not in _sys.path:
    _sys.path.insert(0, _CORE)

import numpy as np

from app.store import Store
from svcore.analysis import align_to
from svcore.naming import resolve_signal_name
from svcore.palette import TRACE_COLORS

from .push_client import show

__all__ = ["load", "Recording", "show", "Comparison", "compare_objects", "similar", "compare_signals", "map_image", "map_html", "scene_image", "scene_html", "report"]

_COLORS = list(TRACE_COLORS)     # MR1: the app's palette (svcore/palette.py)


class Recording:
    """One file, read the way the app reads it (same auto-detection, same signal names)."""

    def __init__(self, store: Store, run_id: str):
        self._store, self._id = store, run_id
        lr = store.get(run_id)
        self.name: str = lr.name
        self.path: str = lr.run.file_path
        self.report: Dict = dict(lr.load_report)
        self.names_file: Optional[str] = None       # AG8: the names file (else <name>.names.json / names.json beside it)
        self._added: List[Dict] = []                # AG8: objects named by their signals (add_object)

    @property
    def signals(self) -> List[str]:
        return list(self._store.get(self._id).run.signals.keys())

    def signal(self, name: str) -> Tuple[np.ndarray, np.ndarray]:
        """(time, values) of one signal, by its name in the app - or without its unit, in any
        case ("ATT.Roll" for "ATT.Roll [deg]") when that is one signal. A name that is not raises
        KeyError with the closest names."""
        full = resolve_signal_name(self.signals, name, self.name)
        t, y = self._store.signal(f"{self._id}/{full}")
        return np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)

    def table(self, names: Optional[Sequence[str]] = None, t0: Optional[float] = None,
              t1: Optional[float] = None, alignment: str = "linear") -> Tuple[np.ndarray, Dict[str, np.ndarray]]:
        """Signals on ONE time base - the first signal's, inside [t0, t1], full resolution -
        exactly like "Export CSV" in the app. Returns (time, {name: values})."""
        names = list(names) if names else self.signals
        if not names:
            raise ValueError("No signals to put in the table.")
        t_base, y0 = self.signal(names[0])
        i0 = 0 if t0 is None else int(np.searchsorted(t_base, t0, "left"))
        i1 = len(t_base) if t1 is None else int(np.searchsorted(t_base, t1, "right"))
        t = t_base[i0:i1]
        cols = {names[0]: y0[i0:i1]}
        for n in names[1:]:
            ts, ys = self.signal(n)
            cols[n] = np.asarray(align_to(t, ts, ys, alignment), dtype=np.float64)
        return t, cols

    def to_dataframe(self, names: Optional[Sequence[str]] = None, t0: Optional[float] = None,
                     t1: Optional[float] = None, alignment: str = "linear"):
        """`table()` as a pandas DataFrame with a "Time" column."""
        import pandas as pd
        t, cols = self.table(names, t0, t1, alignment)
        return pd.DataFrame({"Time": t, **cols})

    # ---- AG1: explore - the same numbers the command line and an AI agent get (signalviewer/explore.py) ----------

    def info(self, match: str = "", limit: int = 0) -> Dict:
        """The signals: name, unit, samples, start, end, rate (Hz), kind (number / state / text / bytes), min, max, and
        a state's text values. `match`: a glob (`ATT.*`) or words that must all be in the name."""
        from . import explore
        return explore.info(self, match, limit)

    def find(self, pattern: str) -> List[str]:
        """The names a glob or words pick (case ignored): rec.find("roll des"), rec.find("*temp*")."""
        from . import explore
        return explore.matches(self.signals, pattern)

    def stats(self, names: Optional[Sequence[str]] = None, t0: Optional[float] = None, t1: Optional[float] = None,
              where: str = "") -> Dict:
        """Statistics on all the samples in [t0, t1], and only where a condition holds: min / max and when, mean, rms,
        std (time-weighted on uneven sampling), first / last, samples, duration."""
        from . import explore
        return explore.stats(self, explore.resolve(self, names) if names else self.signals, t0, t1, where)

    def when(self, condition: str, min_duration: float = 0.0, merge_gap: float = 0.0) -> Dict:
        """When a condition holds (`Speed > 20 and {Mode} == "CRUISE"`): each stretch, their count and total time."""
        from . import explore
        return explore.when(self, condition, min_duration, merge_gap)

    def overview(self) -> Dict:
        """A first look: the phases (the mode / phase signal) and what stands out - gaps, stuck, saturated, spikes."""
        from . import explore
        return explore.overview(self)

    def plot(self, names: Sequence[str], path: str = "plot.png", mode: str = "time", t0: Optional[float] = None,
             t1: Optional[float] = None, x: Optional[str] = None, panels: bool = False, title: str = "",
             theme: str = "light") -> str:
        """A picture (.png / .svg) of signals over time, their spectrum (mode="fft") or against `x` (mode="xy");
        panels=True: one panel each on one time axis. Min / max per pixel: a short spike is in the picture."""
        from . import explore
        return explore.plot(self, explore.resolve(self, names), path, mode, t0, t1, x, panels, title, theme)

    def __repr__(self) -> str:
        return f"<Recording {self.name!r}: {len(self.signals)} signals>"

    # ---- L12: map objects ------------------------------------------------------------------------

    def _sig(self, sid: str) -> Tuple[np.ndarray, np.ndarray]:
        t, y = self._store.signal(sid)
        return np.asarray(t, dtype=np.float64), np.asarray(y, dtype=np.float64)

    def _detect(self) -> Dict:
        from svcore import names as nm
        from svcore.objects import apply_names, detect, resolve_frames
        run = self._store.get(self._id).run
        d = detect([(f"{self._id}/{n}", n) for n in run.signals], self._id, self.name)
        d["candidates"] = resolve_frames(d["candidates"], self._sig)      # N1: posx / posy / posz by their values
        # AG8: as the app - the names file's roles and objects (beside the recording, or names_file), then add_object's
        names = nm.resolve(self.path, self.names_file)
        if names.get("error"):
            raise ValueError(names["error"])
        d = apply_names(d, names, self._id, list(run.signals))
        if self._added:
            d = apply_names(d, {"objects": self._added}, self._id, list(run.signals))
        return d

    def add_object(self, name: str, lat: str, lon: str, alt: Optional[str] = None, roll: Optional[str] = None,
                   pitch: Optional[str] = None, yaw: Optional[str] = None) -> Dict:
        """AG8: an object the names do not tell, by its signals (latitude / longitude in degrees, altitude in metres,
        angles optional) - as an object of the names file; it is then on the map, in compare_objects and the 3D view.
        Returns it as objects() gives it."""
        sig = {r: resolve_signal_name(self.signals, v, self.name) for r, v in
               (("lat", lat), ("lon", lon), ("alt", alt), ("roll", roll), ("pitch", pitch), ("yaw", yaw)) if v}
        self._added = [o for o in self._added if o["name"] != name] + [{"name": name, **sig}]
        return next(o for o in self.objects(all=True) if o["name"] == name)

    def objects(self, all: bool = False) -> List[Dict]:
        """The objects found in this file - the app's suggestion bar / *Choose…* list, best first. Each: name,
        cls (truth / navigation / receiver / other), frame (lla / ned / enu / ecef), origin (where a local
        position is placed: {via, rule}), addable (what *Add all* takes), signals ({role: name}) and why
        (the reasons, as the app's *Why?* gives them in data). all=False: only what *Add all* would add."""
        from svcore.objects import addable
        out = []
        for c in self._detect()["candidates"]:
            if not all and not addable(c):
                continue
            out.append({"name": c["name"], "cls": c["cls"], "frame": c["pos"], "attitude": c["attitude"],
                        "origin": {"via": c["origin"]["via"], "rule": c["origin"]["rule"], **({"moves": True} if c["origin"].get("moves") else {})} if c.get("origin") else None,
                        "addable": addable(c), "signals": {r: p["name"] for r, p in c["picks"].items()},
                        "why": {"class": c["clsWhy"], "picks": {r: {"rule": p["rule"], "word": p["word"], **({"via": p["via"]} if p.get("via") else {})} for r, p in c["picks"].items()},
                                "missing": c["missing"], **({"badUnit": c["badUnit"]} if c.get("badUnit") else {}), **({"lane": c["lane"]} if c.get("lane") else {}),
                                "nearMisses": [{"name": m["name"], "role": m["role"], "why": m["why"]} for m in c["nearMisses"]]}})
        return out

    def _candidate(self, name: str) -> Dict:
        for c in self._detect()["candidates"]:
            if c["name"] == name:
                return c
        raise KeyError(f"No object named {name!r} in {self.name} (found: {', '.join(c['name'] for c in self._detect()['candidates'])})")

    def object(self, name: str) -> Dict[str, np.ndarray]:
        """One object's arrays on its position's time: t, lat, lon, alt (a NED / ENU / ECEF position placed on
        Earth exactly as the app does), roll / pitch / yaw (its own, as recorded) and vn / ve / vd when it has them,
        aligned onto that time (linear)."""
        from svcore.objcompare import position
        c = self._candidate(name)
        pos = position(self._sig, c)
        t = pos[0][0]
        out: Dict[str, np.ndarray] = {"t": t, "lat": pos[0][1], "lon": np.asarray(align_to(t, *pos[1], "linear"))}
        if len(pos) > 2:
            out["alt"] = np.asarray(align_to(t, *pos[2], "linear"))
        for r in ("roll", "pitch", "yaw", "vn", "ve", "vd"):
            p = c["picks"].get(r)
            if p:
                out[r] = np.asarray(align_to(t, *self._sig(p["id"]), "linear"))
        return out


def load(path: str, settings: Optional[dict] = None, names: Optional[str] = None) -> Recording:
    """Read a file. `settings` are the CSV import options of the app's Import dialog
    (e.g. {"delimiter": ";", "time_column": "t"}); usually not needed. As in the app's Time axis
    dialog, {"time_scale": 0.001} puts a time logged in milliseconds into seconds (CSV, MAT,
    Parquet, HDF5), and {"own_time_scale": ...} does the same for columns with a time of their own."""
    store = Store()
    # the readers print progress ("[OK] Loaded ...") for the app's console; in a script or a
    # notebook stdout is the user's own output, so it goes to stderr (as on the command line)
    with _contextlib.redirect_stdout(_sys.stderr):
        lr = store.open_file(path, settings)
    rec = Recording(store, lr.id)
    rec.names_file = names                          # AG8: a names file for this recording (its objects, roles)
    return rec


# ---- L12: comparisons, similar signals, maps and reports ------------------------------------------

class Comparison:
    """The result of compare_objects: values(), errors(), stats() as pandas DataFrames; to_csv / to_mat."""

    def __init__(self, res: Dict):
        self.raw = res
        self.reference: str = res["reference"]
        self.frame: str = res["frame"]
        self.left_out: Dict = res["left_out"]
        self.reasons: Dict = res["reasons"]

    @staticmethod
    def _frame(series: Dict[str, Tuple[np.ndarray, np.ndarray]]):
        """Columns on the first column's time (the others aligned onto it, linear) - as the app's export."""
        import pandas as pd
        if not series:
            return pd.DataFrame()
        items = list(series.items())
        t = items[0][1][0]
        cols = {"Time": t}
        for k, (ts, ys) in items:
            cols[k] = ys if ts is t else np.asarray(align_to(t, ts, ys, "linear"))
        return pd.DataFrame(cols)

    def values(self, quantity: Optional[str] = None):
        """Time + each object's components (`quantity`: one of them; default all) - column "object.component"."""
        s = {f"{o}.{c}": ts for q, objs in self.raw["values"].items() if quantity in (None, q) for o, comps in objs.items() for c, ts in comps.items()}
        return self._frame(s)

    def errors(self, quantity: Optional[str] = None):
        """Time + each object's errors against the reference - column "object.component"."""
        s = {f"{o}.{c}": ts for q, objs in self.raw["errors"].items() if quantity in (None, q) for o, comps in objs.items() for c, ts in comps.items()}
        return self._frame(s)

    def stats(self):
        """object × component -> rms, mean, max_abs, p95_abs, t_max_abs, samples (full resolution)."""
        import pandas as pd
        return pd.DataFrame(self.raw["stats"], columns=["object", "qty", "comp", "rms", "mean", "max_abs", "p95_abs", "t_max_abs", "samples"])

    def to_csv(self, path: str, what: str = "errors") -> str:
        """errors (default), values or stats as CSV (UTF-8 with BOM, like the app's CSV)."""
        df = self.stats() if what == "stats" else self.values() if what == "values" else self.errors()
        df.to_csv(path, index=False, encoding="utf-8-sig")
        return path

    def to_mat(self, path: str) -> str:
        """errors, values and stats in one .mat (scipy): each column a variable, names made MATLAB-safe."""
        from scipy.io import savemat
        from svcore.subset import mat_name
        d = {}
        taken = {"stats_rms", "stats_names"}
        for part, df in (("err", self.errors()), ("val", self.values())):
            for k in df.columns:
                d[mat_name(f"{part}_{k}", taken)] = df[k].to_numpy()
        st = self.stats()
        d["stats_rms"] = st["rms"].to_numpy(dtype=float)
        d["stats_names"] = np.array([f"{o}.{c}" for o, c in zip(st["object"], st["comp"])], dtype=object)
        savemat(path, d)
        return path

    def __repr__(self) -> str:
        return f"<Comparison vs {self.reference} ({self.frame}): {len(self.raw['stats'])} error components>"


def _objects_of(recs) -> Tuple[Callable[[str], Tuple[np.ndarray, np.ndarray]], List[Dict]]:
    """One signal reader and one object list for one or several recordings; with several files an object's
    name is "file:name" where two files have the same name (POS in both)."""
    recs = recs if isinstance(recs, (list, tuple)) else [recs]
    cands, readers = [], {}
    for r in recs:
        readers[r._id] = r
        for c in r._detect()["candidates"]:
            cands.append((r, c))
    names = [c["name"] for _, c in cands]
    out = []
    for r, c in cands:
        c = dict(c)
        if len(recs) > 1 and names.count(c["name"]) > 1:
            c["name"] = f"{r.name}:{c['name']}"
        out.append(c)
    sig = lambda sid: readers[sid.split("/", 1)[0]]._sig(sid)
    return sig, out


def compare_objects(recs, reference: str, objects: Optional[Sequence[str]] = None,
                    what: Sequence[str] = ("position", "velocity", "attitude"), frame: str = "ned") -> Comparison:
    """The app's *Compare objects…* (L8) on one recording or several ([rec_truth, rec_flight]): each object
    against `reference` - positions (NED / ENU / ECEF / LLA / along-across track), velocities and angles,
    values, errors and their statistics. Several files: on their own times as recorded (no offset), the
    compared object read onto the reference's samples (linear), as the app's relation signals."""
    from svcore.objcompare import compare
    sig, objs = _objects_of(recs)
    return Comparison(compare(sig, objs, reference, objects, what, frame))


def similar(rec: "Recording", loose: bool = False) -> List[Dict]:
    """The families of similar signals of a file (L9): [{leaf, how, members: [{name, seg, unit, cls}]}]."""
    from svcore.similar import families
    run = rec._store.get(rec._id).run
    out = []
    for f in families([(n, n) for n in run.signals], loose):
        out.append({"leaf": f["leaf"], "how": f["how"], "unitsDiffer": f["unitsDiffer"],
                    "members": [{k: m[k] for k in ("name", "seg", "unit", "cls")} for m in f["members"]]})
    return out


def compare_signals(rec: "Recording", names: Sequence[str], reference: str):
    """Each signal minus `reference` (angles wrapped to ±180° / ±pi as in the app), on the reference's time:
    a DataFrame with Time, the values and "name - reference" columns; .attrs["stats"] holds the statistics."""
    import pandas as pd
    from svcore.analysis import compute
    from svcore.ops import compute_signal_stats
    from svcore.similar import angle_wrap
    tr, yr = rec.signal(reference)
    cols = {"Time": tr, reference: yr}
    stats = []
    for n in names:
        if n == reference:
            continue
        t, y = rec.signal(n)
        w = angle_wrap(n)
        if w == "ask":
            from svcore.objcompare import angle_units
            w = "2pi" if angle_units({"yaw": (n, t, y)})["yaw"][0] == "rad" else 360
        te, e = compute("sub", [(t, y), (tr, yr)], {"wrap": w} if w else {})
        cols[n] = np.asarray(align_to(tr, t, y, "linear"))
        cols[f"{n} - {reference}"] = np.asarray(align_to(tr, te, e, "linear"))
        s = compute_signal_stats(te, e) or {}
        stats.append({"signal": n, "rms": s.get("rms"), "mean": s.get("mean"), "max_abs": s.get("abs_max"), "p95_abs": s.get("p95_abs"), "t_max_abs": s.get("t_abs_max")})
    df = pd.DataFrame(cols)
    df.attrs["stats"] = stats
    return df


def _geo_spec(rec, objects=None, title: str = "", cursor: Optional[float] = None, base: str = "offline",
              places: Optional[Sequence[Dict]] = None) -> Dict:
    """The map plot of the app for some objects (default: all that *Add all* would add)."""
    want = [o["name"] for o in rec.objects()] if objects in (None, "all") else list(objects)
    objs = []
    for i, n in enumerate(want):
        c = rec._candidate(n)
        if c["pos"] == "lla":
            lat, lon, alt = c["picks"]["lat"]["id"], c["picks"]["lon"]["id"], (c["picks"].get("alt") or {}).get("id")
        else:                                                       # a position in metres: placed on Earth first
            lat, lon, alt = (_derived_lla(rec, c))
        objs.append({"name": n, "color": _COLORS[i % len(_COLORS)], "lat": lat, "lon": lon, "alt": alt})
    geo: Dict = {"objects": objs, "base": base, "cursor": cursor, "bounds": None}
    if places:
        geo["places"] = list(places)                # AG8: points, lines and areas (My places, a .kml / .geojson / .csv)
    return {"mode": "geo", "title": title or rec.name, "signals": [], "geo": geo}


def _derived_lla(rec, c) -> Tuple[str, str, str]:
    """A local / ECEF object's lat / lon / alt as derived signals of the recording's store (the app's frame group)."""
    vec = [f"{c['picks'][r]['id']}" for r in ("px", "py", "pz")]
    params = {"qty": "position", "src": c["pos"], "dst": "lla"}
    srcs = vec
    if c["pos"] != "ecef":
        if not c.get("origin"):
            raise ValueError(f"{c['name']} has no origin")
        params["ref"] = "signals"
        srcs = vec + list(c["origin"]["ids"])
    ids = []
    for k, a in enumerate(("lat", "lon", "alt")):
        d = rec._store.add_derived("frame", srcs, {**params, "axis": k}, f"{c['name']}_lla.{a}")
        ids.append(f"derived/{d.name}")
    return ids[0], ids[1], ids[2]


def map_image(rec: "Recording", objects=None, path: str = "map.png", theme: str = "light", scale: float = 2.0, cursor: Optional[float] = None,
              places: Optional[Sequence[Dict]] = None, title: str = "") -> str:
    """The app's map picture (L11): offline basemap, tracks, objects at `cursor` (else at their end), legend,
    scale bar, north arrow, attribution. path: .png or .svg."""
    from app import mapimage
    fmt = "svg" if path.lower().endswith(".svg") else "png"
    data = mapimage.render(mapimage.map_data(rec._store, _geo_spec(rec, objects, title, cursor=cursor, places=places)), fmt, theme, scale)
    with open(path, "wb") as f:
        f.write(data)
    return path


def map_html(rec: "Recording", objects=None, path: str = "map.html", theme: str = "light",
             places: Optional[Sequence[Dict]] = None, title: str = "") -> str:
    """The standalone offline map page (L11): pan, zoom, a time slider, light / dark - no network needed."""
    from app import mapimage
    text = mapimage.build_html(mapimage.map_data(rec._store, _geo_spec(rec, objects, title, places=places)), theme)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def _scene_spec(rec, objects=None, cursor: Optional[float] = None, places: Optional[Sequence[Dict]] = None, title: str = "") -> Dict:
    """The map plot seen in 3D (1.26): the objects as on the map, with their own angles when they have them."""
    spec = _geo_spec(rec, objects, title, cursor=cursor, places=places)
    objs = []
    for o in spec["geo"]["objects"]:
        picks = rec._candidate(o["name"]).get("picks") or {}
        att = {r: (picks.get(r) or {}).get("id") for r in ("roll", "pitch", "yaw")}
        objs.append({**o, "kind": "aircraft", **{r: v for r, v in att.items() if v}})
    return {**spec, "mode": "3d", "scene": {"objects": objs, "follow": None}}


def scene_image(rec: "Recording", objects=None, path: str = "view3d.png", theme: str = "light", scale: float = 2.0, cursor: Optional[float] = None,
                places: Optional[Sequence[Dict]] = None, title: str = "") -> str:
    """The map seen in 3D as a picture (1.26): the offline map on the terrain, the tracks, the objects at `cursor`
    (else at their end) - as in PDF / Word reports. path: .png or .svg."""
    from app import scene3d
    fmt = "svg" if path.lower().endswith(".svg") else "png"
    data = scene3d.render(scene3d.scene_data(rec._store, _scene_spec(rec, objects, cursor, places, title)), fmt, theme, scale)
    with open(path, "wb") as f:
        f.write(data)
    return path


def scene_html(rec: "Recording", objects=None, path: str = "view3d.html", theme: str = "light", lang: str = "en",
               places: Optional[Sequence[Dict]] = None, title: str = "") -> str:
    """The map seen in 3D as a live offline page (1.26, three.js embedded): orbit, zoom, follow an object,
    a time slider moving the models with their attitude - no network needed."""
    from app import scene3d
    text = scene3d.build_html(scene3d.scene_data(rec._store, _scene_spec(rec, objects, None, places, title)), theme, lang)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def tacview_csv(rec: "Recording", objects=None, folder: str = "tacview", rate: float = 10.0) -> List[str]:
    """Tacview CSV files (P1, 1.26): one per object, named "Model (name) [Colour].csv" as Tacview's CSV
    import wants them; in Tacview: File > Open the first, File > Merge the others (Tacview Standard).
    Returns the paths. Objects with no position (0, 0 for the whole recording) are left out."""
    from app.routes.export import acmi_objects
    from svcore.acmi import fit_rate
    from svcore.tacview_csv import write_csvs
    objs = acmi_objects(_scene_spec(rec, objects)["scene"]["objects"], rec._store)
    return write_csvs(objs, folder, fit_rate(objs, rate))


def kml(rec: "Recording", objects=None, path: str = "flight.kml", rate: float = 10.0, places: Optional[Sequence[Dict]] = None) -> str:
    """The objects as one KML file for Google Earth (P1, 1.26): a timed track per object when the recording
    has real dates, else a line; `places`: [{name, lat, lon, alt?}] as points."""
    from app.routes.export import acmi_objects
    from svcore.acmi import fit_rate
    from svcore.kml import write_kml
    objs = acmi_objects(_scene_spec(rec, objects)["scene"]["objects"], rec._store)
    with open(path, "w", encoding="utf-8") as f:
        f.write(write_kml(objs, places, rate=fit_rate(objs, rate), title=rec.name))
    return path


def report(rec: "Recording", path: str, compare: Optional[Comparison] = None, map: bool = True, title: str = "", lang: str = "en") -> str:
    """A report as the app makes it (.html / .pdf / .docx by the extension): the map of the objects, and for a
    comparison its error plots (one per quantity, the errors of every object) and its statistics table."""
    from app import report as reports, report_office
    fmt = path.rsplit(".", 1)[-1].lower()
    if fmt not in ("html", "pdf", "docx"):
        raise ValueError("A report is .html, .pdf or .docx")
    tabs = []
    if map:
        tabs.append({"name": "Map", "plots": [_geo_spec(rec, None, title="Map")]})
    sections = []
    if compare is not None:
        plots = []
        for q, objs in compare.raw["errors"].items():
            for comp in next(iter(objs.values()), {}):
                sigs = []
                for i, (o, comps) in enumerate(objs.items()):
                    t, e = comps[comp]
                    sid = rec._store.add_pushed(f"{o}_{comp}", _pushed_run(f"{o} - {compare.reference}: {comp}", t, e))[0].id
                    sigs.append({"id": f"{sid}/{_PUSHED}", "label": f"{o}: {comp}", "color": _COLORS[i % len(_COLORS)], "width": 1.5, "scale": 1, "offset": 0})
                plots.append({"title": f"{q}: {comp} vs {compare.reference}", "mode": "time", "signals": sigs})
        tabs.append({"name": f"vs {compare.reference}", "plots": plots})
        st = compare.stats()
        sections.append({"title": f"Errors against {compare.reference} ({compare.frame.upper()})",
                         "table": {"head": ["object", "quantity", "component", "RMS", "mean", "max |error|", "95% |error|", "t of max (s)"],
                                   "rows": [[r["object"], r["qty"], r["comp"]] + [f"{v:.6g}" if v is not None and v == v else "" for v in (r["rms"], r["mean"], r["max_abs"], r["p95_abs"], r["t_max_abs"])]
                                            for r in st.to_dict("records")]}})
    body = {"path": path, "format": fmt, "title": title or rec.name, "lang": lang, "tabs": tabs, "sections": sections}
    if fmt == "html":
        with open(path, "w", encoding="utf-8") as f:
            f.write(reports.build_html(rec._store, body))
    elif fmt == "pdf":
        report_office.build_pdf(rec._store, body, path)
    else:
        report_office.build_docx(rec._store, body, path)
    return path


_PUSHED = "error"


def _pushed_run(name: str, t: np.ndarray, y: np.ndarray):
    from svcore.models import Run, Signal
    r = Run(file_path=name, csv_display_name=name, time=np.asarray(t, dtype=np.float64))
    r.signals[_PUSHED] = Signal(name=_PUSHED, data=np.asarray(y, dtype=np.float64), time=np.asarray(t, dtype=np.float64))
    r.compute_metadata()
    return r
