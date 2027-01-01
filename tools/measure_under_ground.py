"""How often the map says falsely that a track is under the ground, and how often it finds a true one (MAP M3; the limits, written before the
first run: docs/dev/reviews/2_0/map_under_ground.md).

    python tools/measure_under_ground.py places --set a      # draws the places and keeps the real ground of each (needs the internet, once)
    python tools/measure_under_ground.py made --set b        # the made tracks, every row of the table
    python tools/measure_under_ground.py examples            # every example with a track

The rule is set on the places of sets a and b and judged on those of set c. The real ground is Terrain Tiles at zoom 13 (kept in --cache); the
app's own reading never sees it: nothing here is fetched through the app."""
import argparse
import concurrent.futures as cf
import http.client
import io
import json
import math
import os
import sys
import tempfile
import threading
import urllib.request
from typing import Dict, List, Optional, Tuple

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))

from app import basemap  # noqa: E402
from app.ground_doubt import ground_doubt  # noqa: E402

Z, PX = 13, 256
M = 111_320.0
HEIGHT_P95 = 10.0                                            # a height's own error, 1 in 20 larger
KEEP = os.environ.get("SV_REAL_GROUND") or os.path.join(tempfile.gettempdir(), "sv-real-ground")
SPACINGS = {139: ((29.4, 34.2, 33.4, 35.9), (3e3, 1e4)), 557: ((27.6, 31.6, 35.4, 38.9), (6e3, 2e4)), 3711: ((-52.0, -170.0, 60.0, 170.0), (2.5e4, 5e4))}
SEED = {"a": 20270101, "b": 20270102, "c": 20270103}
_tiles: Dict[Tuple[int, int], np.ndarray] = {}
_lock = threading.Lock()


# ------------------------------------------------------------------ the real ground
def _tile(x: int, y: int) -> np.ndarray:
    got = _tiles.get((x, y))
    if got is not None:
        return got
    from PIL import Image
    path = os.path.join(KEEP, f"{Z}-{x}-{y}.png")
    if not os.path.exists(path):
        os.makedirs(KEEP, exist_ok=True)
        for left in (3, 2, 1, 0):
            try:
                with urllib.request.urlopen(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png", timeout=60) as r:
                    body = r.read()
                break
            except (OSError, http.client.HTTPException):
                if not left:
                    raise
        part = f"{path}.{threading.get_ident()}"
        with open(part, "wb") as f:
            f.write(body)
        os.replace(part, path)
    with open(path, "rb") as f:
        q = np.asarray(Image.open(io.BytesIO(f.read())).convert("RGB"), dtype=np.float32)
    h = q[..., 0] * 256 + q[..., 1] + q[..., 2] / 256 - 32768
    with _lock:
        if len(_tiles) > 400:
            _tiles.clear()
        _tiles[(x, y)] = h
    return h


def real(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """The real ground (m above the sea), between its four pixels."""
    lat, lon = np.asarray(lat, float), np.asarray(lon, float)
    n = 2 ** Z * PX
    fx = (lon + 180) / 360 * n - 0.5
    fy = (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n - 0.5
    x0, y0 = np.floor(fx).astype(int), np.floor(fy).astype(int)
    need = {(int(x) // PX, int(y) // PX) for dx in (0, 1) for dy in (0, 1) for x, y in set(zip(((x0 + dx) // PX * PX).tolist(), ((y0 + dy) // PX * PX).tolist()))}
    with cf.ThreadPoolExecutor(8) as ex:
        have = dict(zip(need, ex.map(lambda k: _tile(*k), need)))

    def at(x, y):
        out, tx, ty = np.zeros(len(x)), x // PX, y // PX
        for k, h in have.items():
            m = (tx == k[0]) & (ty == k[1])
            out[m] = h[y[m] - k[1] * PX, x[m] - k[0] * PX]
        return out
    u, v = fx - x0, fy - y0
    return at(x0, y0) * (1 - u) * (1 - v) + at(x0 + 1, y0) * u * (1 - v) + at(x0, y0 + 1) * (1 - u) * v + at(x0 + 1, y0 + 1) * u * v


# ------------------------------------------------------------------ places and ways
def _off(la0, lo0, e, n):
    return la0 + np.asarray(n) / M, lo0 + np.asarray(e) / (M * math.cos(math.radians(la0)))


def _wander(rng, length: float, n: int = 600) -> Tuple[np.ndarray, np.ndarray]:
    """A way of this length that turns as one that drives or flies does."""
    s = np.linspace(0, length, n)
    turn = sum(rng.normal(0, 0.9) * np.sin(2 * np.pi * (s / length * k + rng.random())) for k in (0.5, 1, 2, 4))
    th = rng.random() * 2 * np.pi + turn
    return np.r_[0, np.cumsum(np.cos(th[:-1]))] * length / (n - 1), np.r_[0, np.cumsum(np.sin(th[:-1]))] * length / (n - 1)


def _valley(rng, la0, lo0, size: float) -> Optional[Tuple[np.ndarray, np.ndarray]]:
    """The way from one side of a square to the other that keeps to the floor; None: no 300 m of relief within 1 km of it."""
    from scipy.ndimage import minimum_filter, maximum_filter
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra
    n = 101
    g = np.linspace(-size / 2, size / 2, n)
    E, N = np.meshgrid(g, g)
    la, lo = _off(la0, lo0, E.ravel(), N.ravel())
    H = real(la, lo).reshape(n, n)
    w = max(3, int(2000 / (size / (n - 1))) | 1)
    cost = (H - minimum_filter(H, w) + 5) ** 1.5
    k = np.arange(n * n).reshape(n, n)
    i, j, c = [], [], []
    for a, b, d in ((k[:, :-1], k[:, 1:], 1), (k[:-1], k[1:], 1), (k[:-1, :-1], k[1:, 1:], 2 ** .5), (k[1:, :-1], k[:-1, 1:], 2 ** .5)):
        i.append(a.ravel()); j.append(b.ravel()); c.append(d * (cost.ravel()[a] + cost.ravel()[b]).ravel() / 2)
    G = coo_matrix((np.concatenate(c), (np.concatenate(i), np.concatenate(j))), shape=(n * n, n * n)).tocsr()
    a, b = k[int(np.argmin(H[:, 0])), 0], k[int(np.argmin(H[:, -1])), -1]
    _, pre = dijkstra(G, directed=False, indices=a, return_predecessors=True)
    way = [b]
    while way[-1] != a:
        way.append(pre[way[-1]])
    r, q = np.divmod(np.array(way[::-1]), n)
    relief = (maximum_filter(H, w) - minimum_filter(H, w))[r, q]
    if np.median(relief) < 300:
        return None
    e, m = g[q], g[r]
    f = np.ones(5) / 5
    e, m = (np.convolve(np.pad(v, 2, mode="edge"), f, "valid") for v in (e, m))
    d = np.r_[0, np.cumsum(np.hypot(np.diff(e), np.diff(m)))]
    s = np.linspace(0, d[-1], 600)
    return np.interp(s, d, e), np.interp(s, d, m)


def _way_error(rng, la, lo) -> float:
    """1 in 20 of |the ground known - the real one| is larger, within 2.5 km of the way."""
    k = rng.integers(0, len(la), 1500)
    c = np.cos(np.radians(la[k]))
    a, b = la[k] + rng.uniform(-2500, 2500, 1500) / M, lo[k] + rng.uniform(-2500, 2500, 1500) / (M * c)
    return float(np.percentile(np.abs(basemap.ground_at(a, b, fetch=False) - real(a, b)), 95))


def places(which: str, per: int) -> List[Dict]:
    """The places of a set, each with a wandering way: kept in a file, so a later run asks nothing."""
    path = os.path.join(KEEP, f"places-{which}.json")
    got: List[Dict] = json.load(open(path)) if os.path.exists(path) else []
    for step, (box, (short, long)) in SPACINGS.items():
        rng = np.random.default_rng([SEED[which], step])
        have = [p for p in got if p["step"] == step]
        bins = {k: sum(p["rough"] == k for p in have) for k in range(3)}
        tries = 0
        while min(bins.values()) < per // 3 and tries < 20_000:
            tries += 1
            la0, lo0 = rng.uniform(box[0], box[2]), rng.uniform(box[1], box[3])
            rng_ = np.random.default_rng([SEED[which], step, tries])
            if tries <= max([p["try"] for p in have], default=0):
                continue
            g, st = basemap.ground_and_step(*[np.asarray(v) for v in _off(la0, lo0, np.array([0, 3e3, -3e3, 0, 0]), np.array([0, 0, 0, 3e3, -3e3]))], fetch=False)
            if not np.allclose(st, step, rtol=.01) or (g == 0).any():
                continue
            e, n = _wander(rng_, rng_.uniform(short, long))
            la, lo = _off(la0, lo0, e, n)
            g, st = basemap.ground_and_step(la, lo, fetch=False)
            if not np.allclose(st, step, rtol=.01) or (g == 0).any():
                continue
            rough = float(np.ptp(g))
            kind = 0 if rough < 60 else 1 if rough < 300 else 2
            if bins[kind] >= per // 3:
                continue
            try:
                T = real(la, lo)
                if (T <= 0).any() and (basemap.ground_at(la, lo, fetch=False) >= 0).all():
                    continue
                p = {"step": step, "try": tries, "rough": kind, "lat": la0, "lon": lo0, "way": [la.tolist(), lo.tolist()], "e": _way_error(rng_, la, lo)}
            except (OSError, http.client.HTTPException) as ex:
                print("left out (no tile):", ex, flush=True)
                continue
            bins[kind] += 1
            got.append(p)
            if len(got) % 10 == 0:
                json.dump(got, open(path, "w"))
                print(which, step, bins, flush=True)
        json.dump(got, open(path, "w"))
    return got


def valleys(which: str, per: int) -> List[Dict]:
    """Ways along the floor of steep valleys, at each spacing (row C)."""
    path = os.path.join(KEEP, f"valleys-{which}.json")
    got: List[Dict] = json.load(open(path)) if os.path.exists(path) else []
    for step, (box, (short, long)) in SPACINGS.items():
        have = [p for p in got if p["step"] == step]
        rng, n, tries = np.random.default_rng([SEED[which], step, 7]), len(have), 0
        while n < per and tries < 60_000:
            tries += 1
            la0, lo0 = rng.uniform(box[0], box[2]), rng.uniform(box[1], box[3])
            if tries <= max([p["try"] for p in have], default=0):
                continue
            g, st = basemap.ground_and_step(*[np.asarray(v) for v in _off(la0, lo0, np.linspace(-4e3, 4e3, 9), np.zeros(9))], fetch=False)
            if not np.allclose(st, step, rtol=.01) or (g == 0).any() or np.ptp(g) < 250:
                continue
            rng_ = np.random.default_rng([SEED[which], step, tries, 7])
            try:
                v = _valley(rng_, la0, lo0, min((long + short) / 2, 1.5e4))
                if v is None:
                    continue
                la, lo = _off(la0, lo0, *v)
                g, st = basemap.ground_and_step(la, lo, fetch=False)
                if not np.allclose(st, step, rtol=.01) or (g == 0).any():
                    continue
                got.append({"step": step, "try": tries, "rough": 2, "lat": la0, "lon": lo0, "way": [la.tolist(), lo.tolist()], "e": _way_error(rng_, la, lo)})
            except (OSError, http.client.HTTPException) as ex:
                print("left out (no tile):", ex, flush=True)
                continue
            n += 1
            json.dump(got, open(path, "w"))
        if tries:
            print(which, step, "valleys", n, "of", tries, "tries", flush=True)
    return got


# ------------------------------------------------------------------ the made tracks
def _drift(rng, n: int, zero: bool = False) -> np.ndarray:
    """A height's own error: slow, 1 in 20 beyond 10 m (a receiver's); `zero`: counted from the start, where it is none."""
    x = np.linspace(0, 1, n)
    v = rng.normal() + sum(rng.normal(0, 0.6) * np.sin(2 * np.pi * (k * x + rng.random())) for k in (0.7, 2, 5))
    v = (v - v[0] if zero else v) * HEIGHT_P95 / 1.96 / 1.24
    return v


def _ramp(s: np.ndarray, a: float, b: float, side: float) -> np.ndarray:
    return np.clip(np.minimum((s - a) / side + 1, (b - s) / side + 1), 0, 1)


def _smooth(v: np.ndarray, k: int) -> np.ndarray:
    return np.convolve(np.pad(v, k, mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")


def make(row: str, p: Dict, rng) -> Optional[Dict]:
    """One track of a row at a place: {t, lat, lon, alt (as it is drawn), ref, T, err}; None: this place has none of it."""
    base = p.get("base", "A" if row == "J" else row)
    la, lo = (np.array(v) for v in p["way"])
    e, step = p["e"], p["step"]
    k = lambda v, q: np.interp(q, np.arange(len(v)), v)   # noqa: E731
    d = np.r_[0, np.cumsum(np.hypot(np.diff(la) * M, np.diff(lo) * M * np.cos(np.radians(la[0]))))]
    n = int(rng.choice([150, 600, 3000]))
    if row == "D":
        kind = rng.choice(["few", "many", "stands", "uneven"])
        n = 8 if kind == "few" else 50_000 if kind == "many" else 3000
        far = d[-1] if kind != "stands" else rng.uniform(50, 300)
        s = np.linspace(0, far, n)
        if kind == "stands":
            s = np.clip((np.linspace(0, 1, n) - rng.uniform(0, .9)) * 10, 0, 1) * far
        if kind == "uneven":
            c = rng.uniform(0, .9) * far
            s = np.sort(np.r_[rng.uniform(c, c + far / 10, n - n // 10), rng.uniform(0, far, n // 10)])
    else:
        s = np.linspace(0, d[-1], n)
    at = np.interp(s, d, np.arange(len(d)))
    la, lo = k(la, at), k(lo, at)
    T = real(la, lo)
    err, ref, h = math.hypot(e, HEIGHT_P95), "msl", T + 1.5
    if base in ("B",):
        up, x = rng.uniform(30, 120), s / s[-1]
        # over the real ground by what it was to be, as one that follows it does: never nearer than three quarters of it
        h = np.maximum(_smooth(T, max(1, n // 40)) + up, T + up * .75)
        h = T + (h - T) * np.clip(np.minimum(x, 1 - x) / .08, 0, 1)
        ref = "home"
    if base == "C":
        h = T + rng.uniform(20, 60)
    if row == "E":
        c = rng.uniform(.1, .9) * s[-1]
        h = h - 10 * _ramp(s, c - 150, c + 150, 50)
    if row == "G":
        up = rng.uniform(30, 120)
        h = np.full(n, max(T[0] + up, T.max() - 3 * err))
        if T.max() <= h[0] - 1:
            return None
        h = np.where(s < s[-1] * .05, T[0] + (h - T[0]) * s / (s[-1] * .05), h)
        if (T - h).max() < 3 * err * .999:
            return None
        ref = "home"
    if row == "F":
        long = min(rng.uniform(1, 5) * step, s[-1] * .7)
        a = rng.uniform(.1 * s[-1], .9 * s[-1] - long)
        r = _ramp(s, a, a + long, step / 2)
        h = h * (1 - r) + (T - 3 * err) * r
    if row == "J":
        ref = "home"
    h = h + _drift(rng, n, ref == "home")
    if row == "I":
        h[int(rng.integers(2, n - 2))] -= 500
    sea = row == "H" and rng.random() < .5
    if row == "H":
        h = h * 0 - 100
    alt = h if ref == "msl" else h - T[0] + basemap.ground_at(la[:1], lo[:1], fetch=False)[0]      # (drawn from the ground the app knows where it began)
    t = s / 15.0 if row != "D" else np.linspace(0, 1200, n)
    return {"t": t, "lat": la, "lon": lo, "alt": alt, "ref": ref, "T": T, "h": h, "err": err, "e": e, "step": step, "sea": sea, "row": row, "s": s}


def said_of(o: Dict):
    from app import heights_seen
    if o["row"] == "H":
        keep = basemap.ground_and_step
        try:                                                    # no ground is known / the sea: 0 m, as the grid answers there
            basemap.ground_and_step = lambda la, lo, *a, **k: (np.full(len(np.asarray(la)), 0.0 if o["sea"] else np.nan, np.float32), np.full(len(np.asarray(la)), float(o["step"]) if o["sea"] else np.nan, np.float32))
            return heights_seen.under(o["t"], o["lat"], o["lon"], o["alt"], o["ref"], fetch=False)
        finally:
            basemap.ground_and_step = keep
    return heights_seen.under(o["t"], o["lat"], o["lon"], o["alt"], o["ref"], fetch=False)


def tracks(which: str, per: int, rounds: int, row: str, step: int):
    """Every track of a row at a spacing: each place `rounds` times (a valley three times that: they are fewer); F is an A, a B and a C in turn."""
    flat, deep = ([p for p in q if p["step"] == step] for q in (places(which, per), valleys(which, per // 3)))
    of = {"C": deep * 3, "F": [{**p, "base": b} for b, q in (("A", flat), ("B", flat), ("C", deep * 3)) for p in q]}.get(row, flat)
    for r in range(rounds):
        for i, p in enumerate(of):
            o = make(row, p, np.random.default_rng([SEED[which], ord(row), step, r, i]))
            if o is not None:
                yield o


def made(which: str, per: int, rounds: int) -> Dict:
    out = {}
    for row in "ABCDEFGHIJ":
        for step in SPACINGS:
            yes = whole = strict = strict_yes = 0
            steep: Dict[str, List[int]] = {}
            for o in tracks(which, per, rounds, row, step):
                whole += 1
                u = said_of(o)
                high = np.ptp(o["T"])
                q = steep.setdefault("flat" if high < 60 else "hilly" if high < 300 else "steep", [0, 0])
                q[0], q[1] = q[0] + (u is not None), q[1] + 1
                there = u is not None and o["h"][u["i"]] < o["T"][u["i"]]
                if row not in "FG":
                    yes += u is not None
                    continue
                yes += bool(there)
                deep = o["T"] - o["h"] > 2 * o["err"]
                if np.diff(o["s"], append=o["s"][-1])[deep].sum() >= step:      # (the whole of a stretch one spacing long is deep, not its top alone)
                    strict += 1
                    strict_yes += bool(there)
            out[row, step] = (yes, whole, strict_yes, strict)
            if row in "ABCDEJ" and step < 1000:
                print(row, step, {k: f"{a} of {b} = {100 * a / b:.1f} %" for k, (a, b) in sorted(steep.items())}, flush=True)
    return out


def table(got: Dict) -> None:
    print("| row | " + " | ".join(f"{s} m" for s in SPACINGS) + " | all |")
    print("|---|" + "---|" * (len(SPACINGS) + 1))
    for row in "ABCDEFGHIJ":
        c = [got[row, s] for s in SPACINGS]
        t = [sum(x[k] for x in c) for k in range(4)]
        f = lambda x: f"{x[0]} of {x[1]} ({100 * x[0] / max(1, x[1]):.1f} %)" + (f"; deep for a spacing: {x[2]} of {x[3]} ({100 * x[2] / max(1, x[3]):.0f} %)" if row == "G" else "")   # noqa: E731
        print(f"| {row} | " + " | ".join(map(f, [*c, t])) + " |")
    f_ = [sum(got[r, s][k] for r in "ABCDE" for s in SPACINGS) for k in (0, 1)]
    print(f"\nsaid falsely in A - E: {f_[0]} of {f_[1]} ({100 * f_[0] / f_[1]:.2f} %)")


def doubt_table(which: str, per: int) -> None:
    """How honest the word of how well the ground is known is (limit 5)."""
    for step in SPACINGS:
        cover, big = [], []
        for p in places(which, per):
            if p["step"] != step:
                continue
            la, lo = (np.array(v) for v in p["way"])
            d = ground_doubt(la, lo, fetch=False)
            cover.append(np.mean(np.abs(basemap.ground_at(la, lo, fetch=False) - real(la, lo)) <= d))
            big.append(np.median(d) / p["e"])
        print(f"{step} m: the real error is within it in {100 * np.mean(cover):.1f} % of the places; its middle value is {np.median(big):.1f} x e (by place 1 in 20 over {np.percentile(big, 95):.1f})")


def examples() -> None:
    """Every track of every recording under examples/, read as the app's map reads it, against the real ground."""
    from app import heights_seen
    from app.objecttrack import no_position_as_gap
    from app.reportparts import detect_objects
    from app.routes.export import acmi_objects
    from app.sites import heights_drawn, heights_each
    from app.store import Store
    print("| Recording | Track | Heights | Ground every | Under the ground we know | Under the real ground | The error there | Said | Judged |")
    print("|---|---|---|---|---|---|---|---|---|")
    seen = said = wrong = missed = none = 0
    for folder, _d, files in sorted(os.walk(os.path.join(ROOT, "examples"))):
        for f in sorted(files):
            path = os.path.join(folder, f)
            if "sweep" in path or not f.lower().endswith((".csv", ".bin", ".ulg", ".tlog", ".mcap", ".mat", ".h5", ".nmea", ".asc", ".blf", ".parquet", ".txt", ".log")):
                continue
            st = Store()
            try:
                st.open_file(path)
                rid = [r["id"] for r in st.runs_info()][0] if hasattr(st, "runs_info") else list(st.runs)[0]
                objs = [o for o in detect_objects(st, [rid]) if o.get("pos") == "lla" and not o.get("aim") and (o.get("picks") or {}).get("lat")]
            except Exception as ex:
                print(f"| {os.path.relpath(path, ROOT)} | | | | | | | | not read: {type(ex).__name__} |")
                continue
            if not objs:
                none += 1
                continue
            ref = heights_drawn(st, rid, next((o["picks"] for o in objs if o["picks"].get("alt")), objs[0]["picks"]))
            each = heights_each(st, rid, objs, str(ref["ref"]))
            for o in objs:
                pk, name = o["picks"], f"{os.path.relpath(path, os.path.join(ROOT, 'examples'))} | {o['name']}"
                r = each.get(pk["lat"]["id"], ref["ref"])
                if not pk.get("alt") or r == "ground":
                    print(f"| {name} | {'on the ground' if r == 'ground' else 'none'} | | | | | no | drawn on the ground |")
                    continue
                w = acmi_objects([{"lat": pk["lat"]["id"], "lon": pk["lon"]["id"], "alt": pk["alt"]["id"], "altRef": r}], st, points=20_000)[0]
                la, lo = no_position_as_gap(w["lat"], w["lon"])
                h, t = np.asarray(w["alt"], float), np.asarray(w["t"], float)
                ok = np.isfinite(la) & np.isfinite(h)
                u = heights_seen.under(t, la, lo, h, r, fetch=False)
                la, lo, h = la[ok], lo[ok], h[ok]
                g, step = basemap.ground_and_step(la, lo, fetch=False)
                T = real(la, lo)
                hr = h - g[0] + T[0] if r == "home" else h
                deep = np.array([np.median((T - hr)[max(0, i - 2):i + 3]) for i in range(len(h))]) if len(h) < 30_000 else T - hr
                err = math.hypot(_way_error(np.random.default_rng(1), la, lo), HEIGHT_P95)
                way = np.r_[np.hypot(np.diff(la) * M, np.diff(lo) * M * np.cos(np.radians(la[1:]))), 0]
                true = way[deep > 3 * err].sum() >= step[0]
                fits = not (deep > HEIGHT_P95).any()
                seen, said = seen + 1, said + (u is not None)
                judged = "FALSE" if u and fits else "MISSED" if true and not u else "right" if u or fits else "between: not said"
                wrong, missed = wrong + (judged == "FALSE"), missed + (judged == "MISSED")
                print(f"| {name} | {r} | {basemap.step_words(float(np.nanmax(step)))} | {100 * np.mean(h < g):.0f} % of the samples, {max(0, (g - h).max()):.0f} m | {100 * np.mean(T > hr):.0f} %, {max(0, deep.max()):.0f} m | {err:.0f} m | "
                      + (f"{100 * u['share']:.0f} % of the time, by up to {u['by']:.0f} m" if u else "no") + f" | {judged} |", flush=True)
    print(f"\n{seen} tracks with a height; said of {said}; falsely {wrong}; missed {missed}; {none} recordings with no place.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["places", "made", "examples"])
    ap.add_argument("--set", default="a", choices=["a", "b", "c"])
    ap.add_argument("--per", type=int, default=90, help="places at each spacing")
    ap.add_argument("--rounds", type=int, default=3, help="tracks of each row at each place")
    a = ap.parse_args()
    if a.what == "made":
        doubt_table(a.set, a.per)
        table(made(a.set, a.per, a.rounds))
    if a.what == "places":
        ps, vs = places(a.set, a.per), valleys(a.set, a.per // 3)
        for s in SPACINGS:
            for what, q in (("places", ps), ("valleys", vs)):
                q = [p for p in q if p["step"] == s]
                print(s, len(q), what, "; e:", np.round(np.percentile([p["e"] for p in q], [5, 50, 95]), 1))
    if a.what == "examples":
        examples()
