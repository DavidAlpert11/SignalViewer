"""N16b (owner, 2026-12-09: "the log was cut, say by a crash - can the expected flight be completed up to the crash,
a ballistic flight for example?"): a recording that ends in the air continued to the ground.

From the last state the recording has (position, and its velocity - recorded, or the position's own rate over its
last second) the vehicle is flown on as a body with no lift and no thrust: gravity and, when its ballistic coefficient
is known (mass / (CD0 · S): from the model's parameters file, given, or estimated from the recording's own loss of
energy - estimate_bc), drag in the standard atmosphere (ISA: density). It stops at
the ground: the terrain below it where the app has its heights (IMP-1, 2026-12-28), else the height it started from, or a height
given - Floor says which. The answer is a prediction under those assumptions (a
vehicle still under control, gliding or with thrust lands elsewhere): the app says so where it shows it.

Operation "ballistic" (one output per derived signal, as "ins"): sources lat, lon, alt [, vn, ve, vd]; params.out
"lat" / "lon" / "alt" / "speed"; params.ground (m; default: the terrain, else the first altitude), params.bc (kg/m²; 0 or absent: no drag),
params.from (s; default: the last sample - continue from an earlier moment to see where it would have gone). The output
starts at that moment (so it joins the recording on the map) and ends at the impact. Pure numpy."""
from __future__ import annotations

import math
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

R_EARTH = 6378137.0
G = 9.80665
# the International Standard Atmosphere (as the lecture example's model, example_data/ballistic_model.py): the
# temperature falls 6.5 K per km up to 11 km and is constant above it
T0, P0, LAPSE, R_AIR, H_TROPO = 288.15, 101325.0, 0.0065, 287.05287, 11000.0
MAX_S = 900.0                       # at most 15 minutes of fall (a glide from very high stops there)
Series = Tuple[np.ndarray, np.ndarray]
# the heights of the terrain at places, and how far apart the heights they were read from are (m); NaN where there are none.
# Set by app/fall_ground.py (svcore does not import app); without it every fall ends at the first altitude
GROUND: Optional[Callable[[np.ndarray, np.ndarray], Tuple[np.ndarray, np.ndarray]]] = None
NEAR = 30.0                         # m: a track that starts nearer the terrain than this starts on the ground (as svcore/outcomes.py)
HIGH = 200.0                        # m over the ground: nearer than this it is asked for at every step
COARSE_M = 1000.0                   # terrain heights further apart than this cannot show a hill (as app/basemap.py)


class BallisticError(ValueError):
    pass


def density(h):
    """the air's density (kg/m³) at height h (m above sea level; a number or an array) in the standard atmosphere"""
    h = np.maximum(_f(h), 0.0)
    T = T0 - LAPSE * np.minimum(h, H_TROPO)
    p = P0 * (T / T0) ** (G / (LAPSE * R_AIR)) * np.exp(-G * np.maximum(h - H_TROPO, 0.0) / (R_AIR * T))
    return p / (R_AIR * T)


def _f(x) -> np.ndarray:
    return np.asarray(x, dtype=np.float64)


class Floor:
    """The ground a fall ends on, in the track's own altitudes. `by`: "terrain"; "first" - the altitude the track started from,
    where there are no heights or nothing says how the track's altitudes stand against them; "given". `step`: how far apart the
    terrain's heights are (m); `coarse`: too far apart to show a hill.
    The two are put in one frame from the track's FIRST sample alone (a recording cut earlier gets the same ground): near the
    terrain, or with altitudes counted from about 0, it starts on the ground, and the terrain's shape is taken from there; well
    over it, the altitudes are above the sea as the terrain's; well under it, nothing is known: the first altitude."""

    def __init__(self, lat0: float, lon0: float, alt0: float, given: Optional[float] = None):
        self.by, self.level, self.shift = "first", float(alt0), 0.0
        self.step: Optional[float] = None
        if given is not None:
            self.by, self.level = "given", float(given)
            return
        if GROUND is None or not (math.isfinite(lat0) and math.isfinite(lon0) and math.isfinite(alt0)):
            return
        g, step = GROUND(np.array([lat0]), np.array([lon0]))
        g0 = float(g[0])
        if not math.isfinite(g0):
            return
        shift = self.shift_of(float(alt0), g0)
        if shift is None:
            return
        self.shift = shift
        self.by, self.step, self.level = "terrain", float(step[0]), g0 + self.shift

    @staticmethod
    def shift_of(alt0: float, ground0: float) -> Optional[float]:
        """the terrain's height put in the frame of a track that starts at `alt0` over the terrain's `ground0`: what to add to it; None: nothing says
        (the rule above, one for every ground of the app: also svcore/outcomes.py)"""
        above = alt0 - ground0
        return above if abs(above) <= NEAR or abs(alt0) <= NEAR else None if above < 0 else 0.0

    @property
    def coarse(self) -> bool:
        return self.step is not None and self.step > COARSE_M

    def under(self, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
        """the ground at places; where the terrain has no height, that under the start"""
        if self.by != "terrain" or GROUND is None:
            return np.full(np.shape(lat), self.level)
        g = np.asarray(GROUND(np.ravel(lat), np.ravel(lon))[0], dtype=np.float64).reshape(np.shape(lat)) + self.shift
        return np.where(np.isfinite(g), g, self.level)


def floor_of(signals: Sequence[Series], given: Optional[float] = None) -> Floor:
    """the ground of a track (latitude, longitude, altitude ...)"""
    a = _f(signals[2][1])
    ok = np.flatnonzero(np.isfinite(a))
    if not len(ok):
        return Floor(math.nan, math.nan, 0.0, given)
    t0 = float(_f(signals[2][0])[ok[0]])
    return Floor(_at(signals[0], t0), _at(signals[1], t0), float(a[ok[0]]), given)


Ground = Union[float, Floor]


def _as_floor(ground: Ground) -> Floor:
    return ground if isinstance(ground, Floor) else Floor(math.nan, math.nan, float(ground), float(ground))


def _at(s: Series, t: float) -> float:
    ts, ys = _f(s[0]), _f(s[1])
    ok = np.isfinite(ys)
    if ok.sum() < 1:
        return float("nan")
    return float(np.interp(t, ts[ok], ys[ok]))


def last_time(signals: Sequence[Series]) -> float:
    """the last moment every position source has a value"""
    ends = []
    for s in signals[:3]:
        ts, ys = _f(s[0]), _f(s[1])
        ok = np.isfinite(ys)
        if not ok.any():
            raise BallisticError("A position source has no value - choose latitude, longitude and altitude with data.")
        ends.append(float(ts[ok][-1]))
    return min(ends)


def state(signals: Sequence[Series], t0: Optional[float] = None) -> Dict:
    """the state at t0 (default: the last sample): lat, lon, alt and the velocity north / east / down - recorded (3 more
    sources) or the position's rate over the second before"""
    if len(signals) not in (3, 6):
        raise BallisticError("Continue to the ground takes latitude, longitude, altitude (and the velocity north, east, down).")
    tend = last_time(signals)
    t = tend if t0 is None else min(float(t0), tend)
    lat, lon, alt = (_at(s, t) for s in signals[:3])
    if len(signals) == 6:
        vn, ve, vd = (_at(s, t) for s in signals[3:])
    else:
        a = t - 1.0
        cos0 = math.cos(math.radians(lat))
        vn = math.radians(lat - _at(signals[0], a)) * R_EARTH
        ve = math.radians(lon - _at(signals[1], a)) * R_EARTH * cos0
        vd = -(alt - _at(signals[2], a))
    if not all(math.isfinite(x) for x in (lat, lon, alt, vn, ve, vd)):
        raise BallisticError("The last state has missing values - continue from an earlier moment (From).")
    return {"t": t, "lat": lat, "lon": lon, "alt": alt, "vn": vn, "ve": ve, "vd": vd}


def fly(s: Dict, ground: Ground, bc: float = 0.0, dt: float = 0.02, lin: float = 0.0) -> Dict[str, Any]:
    """the fall from state s to the ground (a height, or a Floor: the terrain): arrays t, lat, lon, alt, speed and the impact's facts. Drag: the ballistic
    coefficient bc (kg/m², quadratic in the speed), or `lin` (1/s: a deceleration per m/s, the drag a recording of a
    rotorcraft shows - svcore/identify.py), or none"""
    n = e = 0.0
    h = s["alt"]
    v = np.array([s["vn"], s["ve"], s["vd"]], dtype=np.float64)
    ts, ns, es, hs, sp = [s["t"]], [0.0], [0.0], [h], [float(np.linalg.norm(v))]
    k = 0
    floor = _as_floor(ground)
    cos0 = math.cos(math.radians(s["lat"]))
    under = lambda: float(floor.under(np.array([s["lat"] + math.degrees(n / R_EARTH)]),                       # noqa: E731
                                      np.array([s["lon"] + math.degrees(e / (R_EARTH * cos0))]))[0])
    g_old = g_now = under()
    while h > g_now and k * dt < MAX_S:
        def acc(vv, hh):
            a = np.array([0.0, 0.0, G])
            if bc > 0:
                a -= float(density(hh)) * float(np.linalg.norm(vv)) * vv / (2.0 * bc)
            elif lin > 0:
                a -= lin * vv
            return a
        # RK4 on (position, velocity)
        k1v = acc(v, h); k1p = v
        k2v = acc(v + dt / 2 * k1v, h - dt / 2 * k1p[2]); k2p = v + dt / 2 * k1v
        k3v = acc(v + dt / 2 * k2v, h - dt / 2 * k2p[2]); k3p = v + dt / 2 * k2v
        k4v = acc(v + dt * k3v, h - dt * k3p[2]); k4p = v + dt * k3v
        dp = dt / 6 * (k1p + 2 * k2p + 2 * k3p + k4p)
        v = v + dt / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
        n, e, h = n + dp[0], e + dp[1], h - dp[2]
        k += 1
        if floor.by == "terrain" and (k % 10 == 0 or h - g_now < HIGH):       # (high over it the ground is asked for less often)
            g_old, g_now = g_now, under()
        else:
            g_old = g_now
        ts.append(s["t"] + k * dt); ns.append(n); es.append(e); hs.append(h); sp.append(float(np.linalg.norm(v)))
    T, N, E, Hh, S = (np.asarray(x, dtype=np.float64) for x in (ts, ns, es, hs, sp))
    if len(Hh) > 1 and Hh[-1] < g_now:                      # the impact between the last two steps
        f = (Hh[-2] - g_old) / ((Hh[-2] - g_old) - (Hh[-1] - g_now))
        for arr in (T, N, E, Hh, S):
            arr[-1] = arr[-2] + f * (arr[-1] - arr[-2])
        Hh[-1] = g_old + f * (g_now - g_old)
        g_now = Hh[-1]
    lat = s["lat"] + np.degrees(N / R_EARTH)
    lon = s["lon"] + np.degrees(E / (R_EARTH * cos0))
    landed = bool(Hh[-1] <= g_now + 1e-6)
    return {"t": T, "lat": lat, "lon": lon, "alt": Hh, "speed": S,
            "impact": {"t": float(T[-1]), "lat": float(lat[-1]), "lon": float(lon[-1]), "alt": float(Hh[-1]), "landed": landed,
                       "fall": float(T[-1] - T[0]), "distance": float(math.hypot(N[-1], E[-1])), "speed": float(S[-1]),
                       "angle": float(math.degrees(math.atan2(-(Hh[-1] - Hh[-2]) if len(Hh) > 1 else 0.0,
                                                              math.hypot(N[-1] - N[-2], E[-1] - E[-2]) if len(N) > 1 else 1.0)))}}


def states(signals: Sequence[Series]) -> Dict[str, np.ndarray]:
    """the state at every sample of the latitude (the others taken between theirs): arrays t, lat, lon, alt, vn, ve, vd -
    the velocity recorded, or the position's rate (centred over a second)"""
    t = _f(signals[0][0])
    on = lambda s: np.interp(t, _f(s[0]), _f(s[1]), left=np.nan, right=np.nan)       # noqa: E731
    lat, lon, alt = _f(signals[0][1]), on(signals[1]), on(signals[2])
    if len(signals) == 6:
        vn, ve, vd = (on(s) for s in signals[3:])
    else:
        lat0 = float(np.nanmedian(lat))
        n = np.radians(lat - lat0) * R_EARTH
        e = np.radians(lon - float(np.nanmedian(lon))) * R_EARTH * math.cos(math.radians(lat0))
        dt = float(np.median(np.diff(t))) if len(t) > 1 else 1.0
        k = max(1, int(round(0.5 / dt))) if dt > 0 else 1
        def rate(y):
            out = np.full(len(y), np.nan)
            if len(y) > 2 * k:
                out[k:-k] = (y[2 * k:] - y[:-2 * k]) / (t[2 * k:] - t[:-2 * k])
                out[:k], out[-k:] = out[k], out[-k - 1]
            return out
        vn, ve, vd = rate(n), rate(e), -rate(alt)
    return {"t": t, "lat": lat, "lon": lon, "alt": alt, "vn": vn, "ve": ve, "vd": vd}


def estimate_bc(S: Dict[str, np.ndarray], ground: float) -> Dict[str, Any]:
    """The drag the recording itself shows (owner, 2026-12-09: "put an estimate of the drag in, so it is more exact"):
    a body with no thrust loses its specific energy e = |v|²/2 + g·h only to drag, de/dt = −ρ|v|³ / (2·bc), so the
    ballistic coefficient bc (kg/m²) is the slope of −de/dt against ρ|v|³/2 over the samples in the air (a line through
    zero, least squares; the standard atmosphere's density). `found` only when that relation really holds - a positive
    slope explaining at least half of the energy's changes over 20 samples or more: a vehicle under thrust keeps its
    energy and gives no drag here (the fall is then flown without one, and the app says so). Returns found, bc, r2, n."""
    t, h = S["t"], S["alt"]
    sp2 = S["vn"] ** 2 + S["ve"] ** 2 + S["vd"] ** 2
    e = sp2 / 2 + G * h
    out: Dict[str, Any] = {"found": False, "bc": 0.0, "r2": 0.0, "n": 0}
    if len(t) < 5:
        return out
    dt = float(np.nanmedian(np.diff(t)))
    k = max(1, int(round(0.5 / dt))) if dt > 0 else 1          # the rate over about a second (noise of a measured track)
    if len(t) <= 2 * k + 2:
        return out
    de = np.full(len(t), np.nan)
    de[k:-k] = (e[2 * k:] - e[:-2 * k]) / (t[2 * k:] - t[:-2 * k])
    x = density(np.where(np.isfinite(h), h, 0.0)) * sp2 ** 1.5 / 2
    y = -de
    ok = np.isfinite(x) & np.isfinite(y) & (h > ground + 5.0) & (sp2 > 25.0)
    ok[:2 * k] = ok[-2 * k:] = False                          # the ends: a velocity taken from the positions is held there
    out["n"] = int(ok.sum())
    if out["n"] < 20 or float(np.sum(x[ok] ** 2)) <= 0:
        return out
    slope = float(np.sum(x[ok] * y[ok]) / np.sum(x[ok] ** 2))
    tot = float(np.sum(y[ok] ** 2))
    r2 = 1.0 - float(np.sum((y[ok] - slope * x[ok]) ** 2)) / tot if tot > 0 else 0.0
    out["r2"] = r2
    if slope > 0 and r2 >= 0.5 and 1.0 <= 1.0 / slope <= 1e6:
        out.update(found=True, bc=1.0 / slope)
    return out


def impacts(S: Dict[str, np.ndarray], ground: Ground, bc: Union[float, np.ndarray] = 0.0, dt: float = 0.05) -> Dict[str, np.ndarray]:
    """N16b (owner, 2026-12-09: "a shadow track that says, at every moment, what would happen if a ballistic flight began
    now"): from EVERY sample's state, the fall to the ground at once (all of them stepped together) - where and when each
    would land: impact lat / lon, the ground's height there, the time to the ground, the distance. A sample on the ground (or with a missing value)
    gives its own position and 0. bc: one, or one for each (0: no drag)."""
    n0 = len(S["t"])
    coef = np.broadcast_to(_f(bc), (n0,))
    slow = np.where(coef > 0, 0.5 / np.where(coef > 0, coef, 1.0), 0.0)
    floor = _as_floor(ground)
    ok = np.all(np.isfinite(np.vstack([S[k] for k in ("lat", "lon", "alt", "vn", "ve", "vd")])), axis=0)
    la0, lo0 = np.where(ok, S["lat"], 0.0), np.where(ok, S["lon"], 0.0)
    kn, ke = math.degrees(1 / R_EARTH), np.degrees(1 / (R_EARTH * np.cos(np.radians(la0))))
    Gr = floor.under(la0, lo0)                          # the ground under each, where it is now
    with np.errstate(invalid="ignore"):
        ok &= S["alt"] > Gr
    N = np.zeros(n0); E = np.zeros(n0); H = np.where(ok, S["alt"], Gr)
    V = np.vstack([np.nan_to_num(S[k]) for k in ("vn", "ve", "vd")])
    T = np.zeros(n0)
    idx = np.flatnonzero(ok)
    steps = 0
    while len(idx) and steps * dt < MAX_S:
        v = V[:, idx]
        a = np.zeros_like(v); a[2] += G
        if slow.any():
            a -= density(H[idx]) * np.linalg.norm(v, axis=0) * v * slow[idx]
        v_new = v + a * dt                              # semi-implicit Euler: dt 0.05 s, a fall of seconds - centimetres
        h_old, g_old = H[idx], Gr[idx]
        h_new, g_new = h_old - v_new[2] * dt, g_old
        n_new, e_new = N[idx] + v_new[0] * dt, E[idx] + v_new[1] * dt
        steps += 1
        if floor.by == "terrain":
            ask = np.flatnonzero((h_new - g_old < HIGH) | (steps % 5 == 0))      # (high over it the ground is asked for less often)
            g_new = g_old.copy()
            g_new[ask] = floor.under(la0[idx[ask]] + n_new[ask] * kn, lo0[idx[ask]] + e_new[ask] * ke[idx[ask]])
        land = h_new <= g_new
        f = np.where(land, (h_old - g_old) / np.maximum((h_old - g_old) - (h_new - g_new), 1e-12), 1.0)
        N[idx] += v_new[0] * dt * f; E[idx] += v_new[1] * dt * f
        Gr[idx] = g_old + f * (g_new - g_old)
        H[idx] = np.where(land, Gr[idx], h_new); T[idx] += dt * f
        V[:, idx] = v_new
        idx = idx[~land]
    lat0 = np.where(np.isfinite(S["lat"]), S["lat"], 0.0)
    cos0 = np.cos(np.radians(lat0))
    return {"t": S["t"], "lat": np.where(np.isfinite(S["lat"]), S["lat"] + np.degrees(N / R_EARTH), np.nan),
            "lon": np.where(np.isfinite(S["lon"]), S["lon"] + np.degrees(E / (R_EARTH * cos0)), np.nan),
            "fall": T, "dist": np.hypot(N, E), "alt": np.where(np.isfinite(S["alt"]), H, np.nan)}


def _ground_said(floor: Floor) -> Dict[str, Any]:
    return {"groundBy": floor.by, "groundStep": floor.step, "coarse": floor.coarse}


def ballistic(signals: List[Series], params: Dict, report: Optional[Dict] = None) -> Series:
    """the derived signal: one output (params.out) of the fall from the chosen moment to the ground - or, out
    impact_lat / impact_lon / impact_fall / impact_dist, where (when, how far) it would land from every moment"""
    out = str(params.get("out", "alt"))
    if out not in ("lat", "lon", "alt", "speed", "impact_lat", "impact_lon", "impact_fall", "impact_dist"):
        raise BallisticError("Choose what to make: lat, lon, alt, speed, or impact_lat / impact_lon / impact_fall / impact_dist.")
    if len(signals) not in (3, 6):
        raise BallisticError("Continue to the ground takes latitude, longitude, altitude (and the velocity north, east, down).")
    if out.startswith("impact_"):
        floor = floor_of(signals, params.get("ground"))
        r = impacts(states(signals), floor, float(params.get("bc") or 0.0))
        if report is not None:
            report["ballistic"] = _ground_said(floor)
        return r["t"], r[out[len("impact_"):]]
    s = state(signals, params.get("from"))
    floor = floor_of(signals, params.get("ground"))
    bc = float(params.get("bc") or 0.0)
    if bc < 0:
        raise BallisticError("The ballistic coefficient is mass / (CD0 · S), in kg/m² - it cannot be negative.")
    if s["alt"] <= float(floor.under(np.array([s["lat"]]), np.array([s["lon"]]))[0]):
        raise BallisticError("The recording ends on (or under) the ground - nothing to continue. Give a lower ground, or a From in the air.")
    r = fly(s, floor, bc)
    if report is not None:
        imp: Dict[str, Any] = dict(r["impact"])
        report["ballistic"] = {**imp, "from": s["t"], "ground": float(imp["alt"]), "bc": bc, **_ground_said(floor)}
    return r["t"], r[out]


def ballistic_name(n: List[str], p: Dict) -> str:
    o = str(p.get("out", "alt"))
    base = n[0].rsplit(".", 1)[0] if n else ""
    return f"{o[len('impact_'):]} if it fell now ({base})" if o.startswith("impact_") else f"{o} to the ground ({base})"


def ends_in_air(t: np.ndarray, alt: np.ndarray, speed: Optional[np.ndarray], min_height: float = 10.0) -> Optional[Dict]:
    """whether a recording ends in the air: its last altitude more than `min_height` above where it started (and, with a
    speed, still moving at 3 m/s or more) - a log cut short (a crash, a power loss), not a landing"""
    t, alt = _f(t), _f(alt)
    ok = np.isfinite(alt)
    if ok.sum() < 3:
        return None
    a0, a1 = float(alt[ok][0]), float(alt[ok][-1])
    if a1 - a0 < min_height:
        return None
    if speed is not None:
        sp = _f(speed)
        sk = np.isfinite(sp)
        if sk.any() and float(sp[sk][-1]) < 3.0:
            return None
    return {"t": float(t[ok][-1]), "height": a1 - a0, "ground": a0}
