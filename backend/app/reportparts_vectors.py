"""RG7 (owner, 2026-12-16): the sensors and the navigation drawn as vectors, the way an engineer compares them.

- The sensors against the navigation: a vector sensor three plots in a row, one per axis - the accelerometers against
  the specific force the navigation's motion makes, the gyros against the body rates its attitude turns at, the GPS
  against its position (north, east, height); the single sensors (a barometer, a magnetometer's heading, an airspeed)
  together in one row.
- Each navigation solution against the 6-DOF: its position, velocity and attitude, each a grid of 3 x 2 - the value
  with the 6-DOF's beside it | the error against the 6-DOF with the bound that judges it (the chain's thresholds).

The numbers stay the chain's (`[[chain sensors]]`, `[[chain navigation]]` judge them); this module only draws, on
every sample (the page reduces a line per pixel, keeping its extremes). The math is svcore's (`chain_nav`).
"""
import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from app.reportparts_base import Part, sig_line
from svcore import chain as ch
from svcore import chain_nav as cn
from svcore import reportparts as rp

Series = Tuple[np.ndarray, np.ndarray]

W = {"en": {"sens_h": "The sensors against the navigation ({nav})", "sens_lead": "Each sensor beside what the navigation ({nav}) says it should read - a vector sensor three plots in a row, one per axis.",
            "acc": "{s}: against the specific force of {nav}", "gyro": "{s}: against the body rate of {nav}", "gps": "{g} {ax}: against {nav}",
            "alt": "{s}: against the height of {nav}", "heading": "{s}: against the heading of {nav}", "speed": "{s}: against the ground speed of {nav} (no wind)",
            "nav_h": "{nav} against {truth}: position, velocity, attitude", "nav_lead": "Each a grid of 3 × 2: the value with {truth}'s beside it | the error against {truth}{b}.",
            "value": "{nav} {ax}", "error": "{nav} {ax}: error against {truth}", "err": "error",
            "north": "north", "east": "east", "height": "height", "vn": "velocity north", "ve": "velocity east", "vd": "velocity down",
            "roll": "roll", "pitch": "pitch", "yaw": "heading", "pos": "position", "vel": "velocity", "att": "attitude",
            "no_truth": "No 6-DOF (truth) in this recording - the navigation is drawn against nothing; record the simulation's state to see its errors.",
            "u_m": "m", "u_ms": "m/s", "u_deg": "deg"},
     "he": {"sens_h": "החיישנים מול הניווט ({nav})", "sens_lead": "כל חיישן לצד מה שהניווט ({nav}) אומר שהוא אמור למדוד - חיישן וקטורי בשלושה גרפים בשורה, גרף לכל ציר.",
            "acc": "{s}: מול הכוח הסגולי של {nav}", "gyro": "{s}: מול קצב הגוף של {nav}", "gps": "{g} {ax}: מול {nav}",
            "alt": "{s}: מול הגובה של {nav}", "heading": "{s}: מול הכיוון של {nav}", "speed": "{s}: מול מהירות הקרקע של {nav} (בלי רוח)",
            "nav_h": "{nav} מול {truth}: מיקום, מהירות, וויסות", "nav_lead": "כל אחד רשת של 3 × 2: הערך עם זה של {truth} לצדו | השגיאה מול {truth}{b}.",
            "value": "{nav} {ax}", "error": "{nav} {ax}: השגיאה מול {truth}", "err": "שגיאה",
            "north": "צפון", "east": "מזרח", "height": "גובה", "vn": "מהירות צפון", "ve": "מהירות מזרח", "vd": "מהירות מטה",
            "roll": "גלגול", "pitch": "עלרוד", "yaw": "כיוון", "pos": "מיקום", "vel": "מהירות", "att": "וויסות",
            "no_truth": "אין בהקלטה הזו 6-DOF (אמת) - הניווט מצויר מול כלום; הקליטו את מצב הסימולציה כדי לראות את שגיאותיו.",
            "u_m": "מ'", "u_ms": "מ'/ש'", "u_deg": "מעלות"}}
GRAV = 9.80665
R_EARTH = 6378137.0


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


def body_rates(t: np.ndarray, roll: np.ndarray, pitch: np.ndarray, yaw: np.ndarray) -> np.ndarray:
    """the body rates p, q, r (rad/s, N x 3) that turn the Euler angles (rad) as they change - what an ideal gyro reads"""
    yaw = np.unwrap(yaw)
    dr, dp, dy = (np.gradient(a, t) for a in (roll, pitch, yaw))
    cr, sr, cp, sp = np.cos(roll), np.sin(roll), np.cos(pitch), np.sin(pitch)
    return np.column_stack([dr - dy * sp, dp * cr + dy * sr * cp, -dp * sr + dy * cr * cp])


def in_unit_of(y: np.ndarray, ref: np.ndarray, factors: Sequence[float], unit: str) -> float:
    """the factor that puts `ref` in the sensor's unit: by its unit's name (rad, deg, g), else the one whose size is the
    sensor's (an RMS ratio nearest 1) - a gyro in rad/s against rates in deg/s is the classic"""
    u = (unit or "").lower()
    if "rad" in u:
        return factors[1] if len(factors) > 1 else 1.0
    if "deg" in u or "°" in u:
        return factors[0]
    if u in ("g", "gee"):
        return factors[1] if len(factors) > 1 else 1.0
    a, b = np.nanstd(y), np.nanstd(ref)
    if not (np.isfinite(a) and np.isfinite(b)) or a <= 0 or b <= 0:
        return factors[0]
    return min(factors, key=lambda k: abs(math.log(a / (b * k))))


def _objects(store, rid: str):
    from svcore.objects import find_objects
    lr = store.get(rid)
    ids = [f"{rid}/{n}" for n in lr.run.signals]

    def read(sid: str) -> Series:
        t, y = store.signal(sid)
        return _f(t), _f(y)
    return read, find_objects([(i, i.split("/", 1)[1]) for i in ids], rid, lr.name, read, lr.run.beside or lr.run.file_path)["candidates"]


def _unit(store, sid: str) -> str:
    rid, _, name = sid.partition("/")
    s = store.get(rid).run.signals.get(name)
    return str(getattr(s, "unit", "") or "")


def _local(lat0: float, lon0: float, lat: np.ndarray, lon: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    n = np.radians(lat - lat0) * R_EARTH
    e = np.radians(lon - lon0) * R_EARTH * math.cos(math.radians(lat0))
    return n, e


def _neh(pos: List[Series], origin: Tuple[float, float, float]) -> Optional[List[Series]]:
    """north, east (m from the origin) and height (m above it) on the latitude's clock"""
    if pos is None or len(pos) < 2:
        return None
    t = pos[0][0]
    lon = np.interp(t, pos[1][0], pos[1][1])
    n, e = _local(origin[0], origin[1], pos[0][1], lon)
    out = [(t, n), (t, e)]
    if len(pos) > 2:
        out.append((t, np.interp(t, pos[2][0], pos[2][1]) - origin[2]))
    return out


def _start(pos: List[Series]) -> Tuple[float, float, float]:
    def first(s: Series) -> float:
        ok = np.isfinite(s[1])
        return float(s[1][ok][0]) if ok.any() else 0.0
    return first(pos[0]), first(pos[1]), first(pos[2]) if len(pos) > 2 else 0.0


class _Grid:
    """plots laid out in a grid (one item: the page keeps its columns; paper two a row)"""

    def __init__(self, p: Part, cols: int):
        self.p, self.cols = p, cols
        self.specs: List[Dict[str, Any]] = []

    def add(self, title: str, lines: List[dict], ylabel: str = "", caption: str = ""):
        sp: Dict[str, Any] = {"title": title, "caption": caption, "mode": "time", "range": None, "signals": lines}
        if ylabel:
            sp["yLabel"] = ylabel
        self.specs.append(sp)

    def done(self):
        if not self.specs:
            return
        self.p.items.append({"kind": "plots", "plots": self.specs, "table": "none", "tab": "", "auto": True,
                             "grid": {"cols": self.cols if len(self.specs) > 1 else 1}})
        self.p.md.append("⟦%d⟧" % (len(self.p.items) - 1))


def _line(p: Part, label: str, s: Series, k: int, **kw) -> dict:
    return sig_line(p.series(label, s[0], s[1]), label, k, **kw)


def _heading(p: Part, text: str, many: bool):
    lv = p.level + (2 if many else 1)
    p.say(("#" * lv + " " + text) if lv <= 6 else "**%s**" % text)


def _nav_obj(objs: List[dict], truth: Optional[dict], read) -> Optional[dict]:
    """the navigation the sensors are drawn against: the first solution with a position, else the truth"""
    return next((c for c in objs if c.get("cls") == "navigation" and ch._position(c, read)), None) or truth


def sensors(p: Part, rid: str, r: Dict, L: str, many: bool):
    """the sensors against the navigation (else against the truth): a vector three plots in a row"""
    V = W[L]
    read, objs = _objects(p.store, rid)
    truth = next((c for c in objs if c["name"] == r["plan"].get("truth")), None)
    nav = _nav_obj(objs, truth, read)
    if nav is None:
        return
    ss = [s for s in r["plan"].get("sensors") or []]
    acc = sorted([s for s in ss if s.get("quantity") == "acc"], key=lambda x: x["name"])[:3]
    gyr = sorted([s for s in ss if s.get("quantity") == "gyro"], key=lambda x: x["name"])[:3]
    pos = ch._position(nav, read)
    vel = ch._velocity(nav, read, pos)[0] if pos else None
    att = ch._attitude_deg(nav, read)
    rows: List[Tuple[str, List[Tuple[str, Optional[str], Series, Series, str]]]] = []
    if len(acc) == 3 and vel is not None and att is not None:
        t = vel[0][0]
        v = [np.interp(t, a, b) for a, b in vel]
        an = [np.radians(np.interp(t, a, b)) for a, b in att]
        sf = cn.specific_force(t, *v, *an)
        row = []
        for k, s in enumerate(acc):
            y = read(s["id"])
            f = in_unit_of(y[1], sf[:, k], (1.0, 1 / GRAV), _unit(p.store, s["id"]))
            row.append((V["acc"].format(s=rp.bare(s["name"]), nav=nav["name"]), s["id"], y, (t, sf[:, k] * f), _unit(p.store, s["id"])))
        rows.append(("acc", row))
    if len(gyr) == 3 and att is not None:
        t = att[0][0]
        an = [np.radians(np.interp(t, a, b)) for a, b in att]
        pqr = body_rates(t, *an)
        row = []
        for k, s in enumerate(gyr):
            y = read(s["id"])
            f = in_unit_of(y[1], pqr[:, k], (180 / math.pi, 1.0), _unit(p.store, s["id"]))
            row.append((V["gyro"].format(s=rp.bare(s["name"]), nav=nav["name"]), s["id"], y, (t, pqr[:, k] * f), _unit(p.store, s["id"])))
        rows.append(("gyro", row))
    for s in ss:                                         # a GPS (an object of its own): north, east, height
        if s.get("quantity") != "position" or not pos:
            continue
        g = next((c for c in objs if c["name"] == s.get("object")), None)
        gp = ch._position(g, read) if g else None
        if not gp:
            continue
        o = _start(pos)
        a, b = _neh(gp, o), _neh(pos, o)
        if a and b:
            axes = [V["north"], V["east"], V["height"]][:min(len(a), len(b))]
            rows.append(("gps", [(V["gps"].format(g=s["name"], ax=ax, nav=nav["name"]), None, a[k], b[k], V["u_m"]) for k, ax in enumerate(axes)]))
    single = []
    for s in ss:                                         # one-axis sensors, together in one row
        q = s.get("quantity")
        if q == "alt" and pos and len(pos) > 2:
            single.append((V["alt"].format(s=rp.bare(s["name"]), nav=nav["name"]), s["id"], read(s["id"]), pos[2], V["u_m"]))
        elif q == "heading" and att is not None:
            single.append((V["heading"].format(s=rp.bare(s["name"]), nav=nav["name"]), s["id"], read(s["id"]), (att[2][0], np.mod(att[2][1], 360.0)), V["u_deg"]))
        elif q == "speed" and vel is not None:
            t = vel[0][0]
            single.append((V["speed"].format(s=rp.bare(s["name"]), nav=nav["name"]), s["id"], read(s["id"]), (t, np.hypot(vel[0][1], np.interp(t, *vel[1]))), V["u_ms"]))
    for k in range(0, len(single), 3):
        rows.append(("single", single[k:k + 3]))
    if not rows:
        return
    _heading(p, V["sens_h"].format(nav=nav["name"]), many)
    p.say(V["sens_lead"].format(nav=nav["name"]))
    for _, row in rows:
        gr = _Grid(p, 3)
        for title, sid, y, ref, unit in row:
            lines = [sig_line(sid, rp.bare(sid.split("/", 1)[1]), 0) if sid else _line(p, title.split(":")[0], y, 0),
                     _line(p, nav["name"], ref, 1, style="dash")]
            gr.add(title, lines, ylabel=unit)
        gr.done()


def navigation(p: Part, rid: str, r: Dict, L: str, many: bool):
    """each navigation solution against the 6-DOF: position, velocity, attitude - each 3 x 2 (value | error, bound)"""
    V = W[L]
    read, objs = _objects(p.store, rid)
    truth = next((c for c in objs if c["name"] == r["plan"].get("truth")), None)
    navs = [c for c in objs if c.get("cls") == "navigation"]
    if not navs:
        return
    if truth is None:
        p.say("*%s*" % V["no_truth"])
        return
    lim = dict(ch.DEFAULTS)
    lim.update(((r.get("thresholds") or {}).get("values") or {}))
    tp = ch._position(truth, read)
    if not tp:
        return
    o = _start(tp)
    tpos = _neh(tp, o)
    tvel = ch._velocity(truth, read, tp)[0]
    tatt = ch._attitude_deg(truth, read)
    for nav in navs[:4]:
        npos_ll = ch._position(nav, read)
        if not npos_ll:
            continue
        npos = _neh(npos_ll, o)
        nvel = ch._velocity(nav, read, npos_ll)[0]
        natt = ch._attitude_deg(nav, read)
        # a bound is drawn only where a person set one: with none, the recording's own measure judges (svcore/chain.py own_limit)
        quantities: List[Tuple[str, List[str], Any, Any, Optional[float], str, Optional[int]]] = [("pos", [V["north"], V["east"], V["height"]], npos, tpos, ch.own_limit(lim, "navErr"), V["u_m"], None),
                      ("vel", [V["vn"], V["ve"], V["vd"]], nvel, tvel, ch.own_limit(lim, "navVelErr"), V["u_ms"], None),
                      ("att", [V["roll"], V["pitch"], V["yaw"]], natt, tatt, ch.own_limit(lim, "navAttErr"), V["u_deg"], 2)]
        made = [q for q in quantities if q[2] and q[3]]
        if not made:
            continue
        _heading(p, V["nav_h"].format(nav=nav["name"], truth=truth["name"]), many)
        p.say(V["nav_lead"].format(truth=truth["name"], b="".join(", %s ±%g %s" % (V[q[0]], q[4], q[5]) for q in made if q[4] is not None)))
        for key, axes, mine, ref, bound, unit, wrap_at in made:
            gr = _Grid(p, 2)
            for k, ax in enumerate(axes[:min(len(mine), len(ref))]):
                t, y = mine[k]
                ry = np.interp(t, ref[k][0], np.unwrap(ref[k][1], period=360.0) if k == wrap_at else ref[k][1])
                yy = np.unwrap(y, period=360.0) if k == wrap_at else y
                e = yy - ry
                if k == wrap_at:                         # the heading's error the short way round
                    e = (e + 180.0) % 360.0 - 180.0
                gr.add(V["value"].format(nav=nav["name"], ax=ax), [_line(p, nav["name"], (t, y), 1),
                                                                  _line(p, truth["name"], ref[k], 0, style="dash")], ylabel=unit)
                ends = t[[0, -1]] if len(t) else np.zeros(2)
                gr.add(V["error"].format(nav=nav["name"], ax=ax, truth=truth["name"]),
                       [_line(p, V["err"], (t, e), 3)] + ([] if bound is None else [
                           _line(p, "+%g %s" % (bound, unit), (ends, np.full(2, bound)), 2, style="dot", width=1),
                           _line(p, "\u2212%g %s" % (bound, unit), (ends, np.full(2, -bound)), 2, style="dot", width=1)]), ylabel=unit)
            gr.done()
