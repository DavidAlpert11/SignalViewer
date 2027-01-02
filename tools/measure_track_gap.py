"""MAP M4: how far a navigation solution went from the reference - what each part of the app says of it today, over every example; and the
line on the map against tracks whose gap is known (docs/dev/reviews/2_0/map_gap_far.md).

    python tools/measure_track_gap.py today               # who says which number, every example with two tracks and more
    python tools/measure_track_gap.py same                # the map's line against the others, every example
    python tools/measure_track_gap.py made --seed 1        # the rule (svcore/track_gap.py) on tracks whose gap is known
    python tools/measure_track_gap.py lone --seed 1 --main FOLDER      # samples that stand alone; FOLDER: a checkout of what it is held to (row K)
    python tools/measure_track_gap.py cost --main FOLDER    # reference.compare against the one there
"""
import argparse
import os
import sys
from typing import Any, Dict, Iterator, Optional, Tuple

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "backend"))
KINDS = (".csv", ".bin", ".ulg", ".tlog", ".mcap", ".mat", ".h5", ".nmea", ".log", ".blf", ".parquet")


def recordings() -> Iterator[Tuple[str, Any, str]]:
    from app.store import Store
    for folder, _d, files in sorted(os.walk(os.path.join(ROOT, "examples"))):
        for f in sorted(files):
            path = os.path.join(folder, f)
            if "sweep" in path or not f.lower().endswith(KINDS):
                continue
            st = Store()
            try:
                st.open_file(path)
            except Exception as ex:
                print(f"| {os.path.relpath(path, ROOT)} | not read: {type(ex).__name__} |")
                continue
            yield os.path.relpath(path, os.path.join(ROOT, "examples")), st, list(st.runs)[0]


def m(v: Optional[float], t: Optional[float] = None) -> str:
    return "-" if v is None or not np.isfinite(v) else f"{v:.3g}" + ("" if t is None else f" @ {t:.6g}")


def most(t: np.ndarray, e: np.ndarray) -> Tuple[Optional[float], Optional[float]]:
    e = np.abs(np.asarray(e, dtype=np.float64))
    if not np.isfinite(e).any():
        return None, None
    i = int(np.nanargmax(e))
    return float(e[i]), float(t[i])


def drawn(st: Any, o: Dict[str, Any], read: Any) -> Optional[Dict[str, np.ndarray]]:
    """An object's place as the map has it: t, lat, lon, alt as recorded (the two of a pair have the same zero unless said)."""
    from svcore.chain import _position
    pos = _position(o, read)
    if not pos:
        return None
    t = np.asarray(pos[0][0], dtype=np.float64)
    out = {"t": t, "lat": np.asarray(pos[0][1], dtype=np.float64), "lon": np.interp(t, *pos[1])}
    if len(pos) > 2:
        out["alt"] = np.interp(t, *pos[2])
    return out


def today() -> None:
    from app import run_nav
    from app.reportparts import detect_objects
    from svcore import chain_nav as cn
    from svcore.autoevents import nav_error
    from svcore.chain import _position
    from svcore.analysis import compute
    from svcore.objects import as_lla, for_distances
    from svcore.story import moments
    print("| Recording | Compared with | Track | run_nav: the line over the map, the report | its delay | usual | said to stand out | relate (the box at that time, Compare): sideways | height | 3D | Story | navigation table: sideways | height |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name, st, rid in recordings():
        try:
            a = run_nav.navigation(st, rid)
            objs = []
            made: Dict[str, Any] = {}
            for c in detect_objects(st, [rid], nowhere=True):
                got = as_lla(for_distances(c), st.signal)
                if got and not got[0].get("aim"):
                    objs.append(got[0])
                    if got[0].get("local"):
                        made.update({got[0]["picks"][k]["id"]: got[1] for k in ("lat", "lon", "alt")})
        except Exception as ex:
            print(f"| {name} | failed: {type(ex).__name__} {ex} |")
            continue
        if len(objs) < 2:
            continue
        read = lambda i: made[i](i) if i in made else st.signal(i)                                   # noqa: E731
        if not a or not a["ref"]:
            g = (a or {}).get("together") or {}
            print(f"| {name} | nothing ({', '.join(o['name'] + ':' + str(o.get('cls')) for o in objs)}) | | {m(g.get('max'), g.get('t')) if g else '-'} | | {m(g.get('usual')) if g else ''} | {g.get('stands', '')} |")
            continue
        P = next(o for o in objs if o["name"] == a["ref"])
        pp = _position(P, read)
        for S in objs:
            if S is P or S.get("cls") not in ("navigation", "receiver"):
                continue
            n = next((x for x in a["nav"] if x["name"] == S["name"]), None)
            ps = _position(S, read)
            if not ps or not pp:
                continue
            src = [*pp[:3], *ps[:3]]
            lay = {"p": {"alt": len(pp) > 2}, "s": {"alt": len(ps) > 2}}
            rel = {w: compute("relate", src, {"what": w, **lay}) for w in ("err_horiz", "err_vert", "err_3d")}
            le = cn.lla_errors(pp, ps)
            hz, vt = cn.stats(le["t"], le["horiz"]), cn.stats(le["t"], le["height"]) if le["height"] is not None else {"max": None, "tMax": None}
            dp, ds = drawn(st, P, read), drawn(st, S, read)
            try:
                big = [x for x in moments([{**dp, "name": P["name"]}, {**ds, "name": S["name"]}], [], {"primary": P["name"], "secondary": S["name"]}) if x["kind"] in ("largest_error", "farthest")]
                story = "; ".join(f"{x['text'].split(' is ')[-1].split(' of ')[0]} @ {x['t']:g}" for x in big) or "-"
            except Exception as ex:
                story = type(ex).__name__
            at = ""
            if n:
                t, e = rel["err_horiz"]
                at = f" ({m(float(np.interp(n['t'], t, e)))} then)"
            print(f"| {name} | {a['ref']} ({a['kind']}) | {S['name']} ({S['cls']}) | {m(n['max'], n['t']) if n else '-'} | {n.get('lag', '') if n else ''} | {m(n['usual']) if n else ''} | "
                  f"{(n['beyond'] if a['truth'] else n['stands']) if n else ''} | {m(*most(*rel['err_horiz']))}{at} | {m(*most(*rel['err_vert']))} | {m(*most(*rel['err_3d']))} | {story} | {m(hz['max'], hz['tMax'])} | {m(vt['max'], vt['tMax'])} |", flush=True)


class _With:
    """A store that also has the places made of local metres, as the app's map makes them."""

    def __init__(self, st: Any, made: Dict[str, Any]) -> None:
        self.st, self.made = st, made

    def signal(self, i: str) -> Any:
        return self.made[i](i) if i in self.made else self.st.signal(i)

    def __getattr__(self, k: str) -> Any:
        return getattr(self.st, k)


def same() -> None:
    """Every solution of every example: the map's gap against what the line over the map says of it, and what the relation box reads then."""
    from app import gap_seen, run_nav
    from app.reportparts import detect_objects
    from svcore.analysis import compute
    from svcore.objects import as_lla, for_distances
    n = bad = 0
    print("| Recording | Solution | The map | run_nav | The box then | What else the map says |\n|---|---|---|---|---|---|")
    for name, st, rid in recordings():
        got = [g for g in (as_lla(for_distances(c), st.signal) for c in detect_objects(st, [rid], nowhere=True)) if g and not g[0].get("aim")]
        objs = [g[0] for g in got]
        st_ = _With(st, {g[0]["picks"][k]["id"]: g[1] for g in got if g[0].get("local") for k in ("lat", "lon", "alt")})
        if len(objs) < 2:
            continue
        ask = [{"id": o["name"], "name": o["name"], "run": rid, "cls": o.get("cls"), **{k: (o["picks"].get(k) or {}).get("id") for k in ("lat", "lon", "alt")}} for o in objs]
        said = {q["id"]: q for q in gap_seen.seen(st_, ask, objs[0]["name"])}
        want = {q["name"]: q for q in (run_nav.navigation(st, rid) or {}).get("nav") or []}
        for k in sorted(set(said) | set(want)):
            g, w = said.get(k), want.get(k)
            box = None
            if g and g["of"]:
                by = {o["id"]: o for o in ask}
                e = compute("relate", [st_.signal(by[i][r]) for i in (g["of"], k) for r in ("lat", "lon")], {"what": "err_horiz", "p": {}, "s": {}})
                box = float(np.interp(g["t"], *e))
            ok = bool(g and w and abs(g["d"] - w["max"]) < 1e-6 and g["t"] == w["t"])
            n, bad = n + 1, bad + (not ok)
            more = {x: g[x] for x in ("lag", "scatter", "far", "shift", "shared", "height") if g[x]} if g else ""
            print(f"| {name} | {k} | {m(g['d'], g['t']) if g else 'nothing'} | {m(w['max'], w['t']) if w else 'nothing'}{'' if ok else ' **differs**'} | {m(box)} | {more} |", flush=True)
    print(f"\n{n} solutions, {bad} differ")


# ---- made tracks: the gap is known from the making ----

M = 111_194.93                                            # m in a degree, as svcore/navcheck.py has it


class Made:
    """One path, and two tracks of it: each with a slow error of its own; `d`: the distance between them on a clock finer than either."""

    def __init__(self, rng: np.random.Generator, turns: bool = False, long: Optional[float] = None, rates: Optional[Tuple[float, float]] = None) -> None:
        self.rng, self.long = rng, float(long or np.exp(rng.uniform(np.log(60), np.log(3600))))
        self.rates = rates or tuple(float(np.exp(rng.uniform(0, np.log(50)))) for _ in range(2))
        n = int(min(400_000, max(self.long * 10 * min(50.0, max(self.rates)), 2000)))
        self.t = np.linspace(0, self.long, n)
        dt = self.t[1]
        kind = rng.choice(["circle", "eight", "legs"] if turns else ["legs", "circle", "eight", "hover", "straight"])
        v = 0.0 if kind == "hover" else float(rng.uniform(5 if turns else 1, 60))
        period = float(rng.uniform(25, 120))
        turn = {"circle": np.ones(n), "eight": np.sign(np.sin(np.pi * self.t / period)), "legs": (self.t % period < 5) * period / 5 / 4}.get(str(kind), np.zeros(n))
        way = rng.uniform(0, 2 * np.pi) + np.cumsum(2 * np.pi / period * turn) * dt
        self.kind, self.v = str(kind), v
        self.path = np.vstack([np.cumsum(v * np.cos(way)) * dt, np.cumsum(v * np.sin(way)) * dt])
        self.err = [self.slow(rng.uniform(0.3, 2)) for _ in range(2)]
        self.herr = [self.slow(rng.uniform(0.3, 2))[0] for _ in range(2)]
        self.height = 100 + self.slow(20)[0]
        self.lat0 = float(rng.uniform(-60, 60))
        self.shift = 0.0                                  # s the second one's clock is late

    def slow(self, sigma: float) -> np.ndarray:
        out = np.zeros((2, len(self.t)))
        for k in range(4):
            p = np.exp(self.rng.uniform(np.log(10), np.log(300), 2))
            out += np.vstack([np.sin(2 * np.pi * self.t / p[j] + self.rng.uniform(0, 6.3)) for j in (0, 1)])
        return out * sigma / np.sqrt(2)

    def bump(self, size: float, wide: float, at: float) -> np.ndarray:
        x = np.clip((self.t - at) / (wide / 2), -1, 1)
        return size * 0.5 * (1 + np.cos(np.pi * x))

    def gap(self, size: Optional[float] = None, at: Optional[float] = None) -> None:
        size = size or float(np.exp(self.rng.uniform(np.log(5), np.log(200))))
        wide, way = float(self.rng.uniform(5, 60)), self.rng.uniform(0, 2 * np.pi)
        at = at if at is not None else float(self.rng.choice([self.rng.uniform(0, self.long), 0.5, self.long - 0.5], p=[0.8, 0.1, 0.1]))
        self.err[1] = self.err[1] + np.array([[np.cos(way)], [np.sin(way)]]) * self.bump(size, wide, at)
        self.size, self.at, self.wide = size, at, wide

    @property
    def d(self) -> np.ndarray:
        return np.hypot(*(self.err[1] - self.err[0]))

    def clock(self, k: int, span: Optional[Tuple[float, float]] = None) -> np.ndarray:
        a, b = span or (0.0, self.long)
        t = np.arange(a + self.rng.uniform(0, 1 / self.rates[k]), b, 1 / self.rates[k])
        return t

    def track(self, k: int, t: np.ndarray) -> Any:
        p = self.path + self.err[k]
        n, e = (np.interp(t, self.t, p[j]) + self.rng.normal(0, 0.02, len(t)) for j in (0, 1))
        return [t + (self.shift if k else 0.0), self.lat0 + n / M, 20 + e / M / np.cos(np.radians(self.lat0))]


def run(a: Any, b: Any, kind: str = "truth", heights: Any = None) -> Any:
    from svcore import track_gap
    o = {"name": "ref"}
    got = track_gap.gaps({"obj": o, "track": a, "kind": kind, "why": None}, [({"name": "nav"}, b)], heights)
    return got[0] if got else None


def right(q: Any, w: Made, where: Any = None) -> bool:
    d = w.d if where is None else np.where(where, w.d, 0)
    top = float(d.max())
    return q is not None and abs(q["d"] - top) <= max(1.0, 0.05 * top) and float(np.interp(q["t"], w.t, w.d)) >= 0.95 * top - 0.1


def stray(rng: np.random.Generator, tr: Any, lat0: float, end: bool = False) -> Tuple[float, int]:
    """One or two wild samples: anywhere but at the first and the last place, or (`end`) there."""
    n, i = int(rng.integers(1, 3)), int(rng.integers(1, len(tr[0]) - 3))
    if end:
        i = int(rng.choice([0, len(tr[0]) - n]))
    far, way = float(np.exp(rng.uniform(np.log(300), np.log(5000)))), rng.uniform(0, 6.3)
    tr[1][i:i + n] += far * np.cos(way) / M
    tr[2][i:i + n] += far * np.sin(way) / M / np.cos(np.radians(lat0))
    return float(tr[0][i]), n


def made(seed: int, per: int) -> None:
    rows: Dict[str, Any] = {}

    def put(row: str, ok: bool, note: Any = "") -> None:
        rows.setdefault(row, []).append((ok, note))
    for j in range(per):
        rng = np.random.default_rng([seed, j])
        w = Made(rng); w.gap()
        a, b = w.track(0, w.clock(0)), w.track(1, w.clock(1))
        q = run(a, b)
        put("A", right(q, w) and not q["far"] and q["shared"] is None, (q and (q["d"], q["t"], q["far"], q["shared"], q["shift"]), float(w.d.max()), w.at, w.kind, w.v, w.rates))
        put("C0 (said)", bool(q and q["shift"]) or bool(q and q["lag"]), q and (q["shift"], q["lag"], w.kind, w.size, w.v))
        for who in ("solution", "reference"):
            tr = [[x.copy() for x in y] for y in (a, b)]
            at, n = stray(rng, tr[who == "solution"], w.lat0)
            q = run(*tr)
            put(f"B, in the {who}", right(q, w) and any(abs(f["t"] - at) <= 1.5 * n / min(w.rates) for f in q["far"]), (q and (q["d"], q["t"], q["far"]), float(w.d.max()), at, n, w.kind, w.v, w.rates, w.size, w.at, w.wide))
            tr = [[x.copy() for x in y] for y in (a, b)]
            mine, other = (tr[1], tr[0]) if who == "solution" else tr
            at, n = stray(rng, mine, w.lat0, True)
            q, i = run(*tr), int(np.argmin(np.abs(mine[0] - at)))
            was = (b if who == "solution" else a)
            far = float(np.hypot((mine[1][i] - was[1][i]) * M, (mine[2][i] - was[2][i]) * M * np.cos(np.radians(w.lat0))))
            if other[0][0] <= at <= other[0][-1]:        # (where the other has no place there is no gap to say)
                put(f"B-ends, in the {who}", q is not None and abs(q["d"] - far) <= 0.05 * far + w.d.max() and abs(q["t"] - at) <= 1.5 * n / min(w.rates), (q and (q["d"], q["t"], q["far"]), far, at, n, w.rates))
        # C: one clock off
        w = Made(rng, turns=True)
        w.shift = float(np.exp(rng.uniform(np.log(0.3), np.log(20))) * rng.choice([-1, 1]))
        if w.long > 4 * abs(w.shift) + 20:
            a, b = w.track(0, w.clock(0)), w.track(1, w.clock(1))
            from svcore import reference as rf
            top, raw = float(w.d.max()), float(rf.apart(a, b)[1].max())
            if raw > 3.5 * top:
                q = run(a, b)
                s, left = (q["shift"]["s"], q["shift"]["left"]) if q["shift"] else (q["lag"], q["d"])
                put("C", abs(s - w.shift) <= max(0.1, 0.05 * abs(w.shift)) and left <= top + max(1.0, 0.1 * w.v), (s, w.shift, left, top, raw, w.kind, w.v, w.rates, w.long))
        # D: a part of the time
        w = Made(rng); w.gap()
        share, own = float(rng.uniform(0.2, 0.8)), (0.0, w.long)
        cut = (0.0, share * w.long) if rng.random() < 0.5 else ((1 - share) * w.long, w.long)
        if share * w.long * min(w.rates) >= 30:
            q = run(w.track(0, w.clock(0, cut)), w.track(1, w.clock(1, own)))
            both = (w.t >= cut[0] + 1 / w.rates[0]) & (w.t <= cut[1] - 1 / w.rates[0])
            put("D", q is not None and cut[0] <= q["t"] <= cut[1] and q["shared"] is not None and abs(q["shared"] - share) <= 0.05 and q["d"] <= max(1.05 * w.d[(w.t >= cut[0]) & (w.t <= cut[1])].max(), w.d[both].max() + 1), (q and (q["d"], q["t"], q["shared"]), share, cut, w.rates, w.kind, w.v, float(w.d[(w.t >= cut[0]) & (w.t <= cut[1])].max())))
        # E: heights
        w = Made(rng)
        a, b = w.track(0, w.clock(0)), w.track(1, w.clock(1))
        say = lambda k, t, more: (t, np.interp(t, w.t, w.height + w.herr[k] + more))                  # noqa: E731
        off = float(rng.uniform(10, 60) * rng.choice([-1, 1]))
        q = run(a, b)
        put("E1", q is not None and q["height"] is None)
        q = run(a, b, heights={"ref": say(0, a[0], 0), "nav": say(1, b[0], off)})
        true = off + float(np.median(w.herr[1] - w.herr[0]))
        put("E2", bool(q and q["height"] and q["height"]["all"] is not None and abs(q["height"]["all"] - true) <= 1), (q, off))
        at = float(rng.uniform(0, w.long))
        more = w.bump(float(w.d.max() * 1.5 + rng.uniform(5, 100)), float(rng.uniform(5, 60)), at) * rng.choice([-1, 1])
        q = run(a, b, heights={"ref": say(0, a[0], 0), "nav": say(1, b[0], more)})
        dh = np.abs(w.herr[1] - w.herr[0] + more)
        h = (q or {}).get("height")
        put("E3", bool(h and h["all"] is None and abs(abs(h["max"]) - dh.max()) <= max(1, 0.05 * dh.max()) and np.interp(h["t"], w.t, dh) >= 0.95 * dh.max() - 0.1), (h, float(dh.max()), at, w.rates))
        # F: far apart inside a hole only
        w = Made(rng, long=float(rng.uniform(200, 2000)))
        wide, at = float(rng.uniform(5, 60)), float(rng.uniform(0.2, 0.8) * w.long)
        x = np.abs(w.t - at) < wide / 2
        quiet = float(w.d.max())
        w.err[1] = w.err[1] + w.bump(float(rng.uniform(50, 500)), wide, at)
        who = int(rng.integers(0, 2))
        cl = [w.clock(0), w.clock(1)]
        cl[who] = cl[who][np.abs(cl[who] - at) >= wide / 2]
        q = run(w.track(0, cl[0]), w.track(1, cl[1]))
        put("F", q is not None and not abs(q["t"] - at) < wide / 2 and q["d"] <= max(quiet + 1, 1.05 * quiet), (q and (q["d"], q["t"]), quiet, at, wide, who, w.rates, w.kind, w.v))
        # H: a receiver is what it is compared with
        w = Made(rng, rates=(float(rng.uniform(1, 10)), float(rng.uniform(5, 50))), long=float(rng.uniform(120, 3600)))
        noise, late = float(rng.uniform(1, 3)), float(rng.uniform(0, 0.5))
        w.gap(float(rng.uniform(6, 60)) * noise)
        a, b = w.track(0, w.clock(0)), w.track(1, w.clock(1))
        a[1] += rng.normal(0, noise, len(a[0])) / M; a[2] += rng.normal(0, noise, len(a[0])) / M / np.cos(np.radians(w.lat0)); a[0] = a[0] + late
        q = run(a, b, "gnss")
        put("H", q is not None and abs(q["d"] - w.d.max()) <= max(q["scatter"] or 0, 1.0) and np.interp(q["t"], w.t, w.d) >= 0.95 * w.d.max() - 2 * noise - late * w.v, (q and (q["d"], q["t"], q["scatter"], q["far"]), float(w.d.max()), w.at, w.wide, noise, late, w.v, w.rates))
        # I: few, many, uneven
        k = float(rng.uniform(21, 30))
        w = Made(rng, long=float(rng.uniform(60, 600)), rates=(1.0, 1.0)); w.rates = (k / w.long, k / w.long); w.gap(); w.v or None
        ta = w.clock(0)
        q = run(w.track(0, ta), w.track(1, ta))
        d = np.interp(ta, w.t, w.d)                       # (few samples: what lies between them is not in the recording)
        put("I, 20 - 30 samples", q is not None and abs(q["d"] - d.max()) <= max(1.0, 0.05 * d.max()), (q and (q["d"], q["t"], q["far"]), float(d.max()), len(ta), w.kind, w.v, w.wide, w.size))
        if j < per // 10:
            w = Made(rng, long=4000, rates=(50.0, 50.0)); w.gap()
            q = run(w.track(0, w.clock(0)), w.track(1, w.clock(1)))
            put("I, 200,000", right(q, w) and not q["far"], (q and (q["d"], q["t"]), float(w.d.max())))
        w = Made(rng, long=float(rng.uniform(120, 2000))); w.gap()
        a0 = float(rng.uniform(0, 0.9) * w.long)
        dense = lambda: np.sort(np.r_[rng.uniform(a0, a0 + 0.1 * w.long, 900), np.linspace(0.001, w.long - 0.001, 100)])      # noqa: E731
        ta, tb = dense(), dense()
        q = run(w.track(0, ta), w.track(1, tb))
        d = np.interp(tb, w.t, w.d)
        seen = (tb >= a0) & (tb <= a0 + 0.1 * w.long)
        put("  (the same, over the share it says it looked at)", q is not None and q["shared"] is not None and abs(q["d"] - d[seen].max()) <= max(1.0, 0.05 * d[seen].max()), (q and (q["d"], q["shared"]), float(d[seen].max())))
        put("I, uneven", q is not None and abs(q["d"] - d.max()) <= max(1.0, 0.05 * d.max()), (q and (q["d"], q["t"], q["far"], q["shared"]), float(d.max()), w.kind, w.v, a0, w.long, w.at, w.wide))
    table(rows)


def lone(seed: int, per: int, main: Optional[str]) -> None:
    """Rows J1, J2, K, L of the document."""
    import importlib.util
    from svcore import reference as rf
    old = None
    if main:
        spec = importlib.util.spec_from_file_location("reference_of_main", os.path.join(main, "backend", "svcore", "reference.py"))
        old = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(old)
    rows: Dict[str, Any] = {}

    def put(row: str, ok: bool, note: Any = "") -> None:
        rows.setdefault(row, []).append((ok, note))

    def hit(rng: np.random.Generator, tr: Any, lat0: float, at: np.ndarray, size: float) -> int:
        k = np.unique(np.clip(np.searchsorted(tr[0], at), 1, len(tr[0]) - 2))
        way = rng.uniform(0, 6.3, len(k))
        tr[1][k] += size * np.cos(way) / M
        tr[2][k] += size * np.sin(way) / M / np.cos(np.radians(lat0))
        return len(k)
    for j in range(per):
        rng = np.random.default_rng([seed, j, 7])
        w = Made(rng)
        a, b = w.track(0, w.clock(0)), w.track(1, w.clock(1))
        n = hit(rng, b, w.lat0, rng.uniform(0, w.long, rng.poisson(w.long / 600)), float(rng.uniform(20, 300)))
        q = run(a, b)
        put("J1", q is not None and not q["often"], (n, w.long, w.rates, q and len(q["far"])))
        period = float(np.exp(rng.uniform(np.log(2), np.log(60))))
        w = Made(rng, long=float(np.exp(rng.uniform(np.log(max(60, 6 * period)), np.log(3600)))))
        a, b = w.track(0, w.clock(0)), w.track(1, w.clock(1))
        size = float(rng.uniform(20, 300))
        n = hit(rng, b, w.lat0, np.arange(rng.uniform(0.2, 1) * period, w.long, period), size)
        q = run(a, b)
        first = None if q is None else max(f["d"] for f in q["far"]) if q["often"] else q["d"]
        put("J2", first is not None and abs(first - size) <= 0.05 * size + w.d.max() + 2, (first, size, n, period, w.long, w.rates, w.kind, w.v, q and len(q["far"])))
        # K: judged as it was
        w = Made(rng)
        if rng.random() < 0.5:
            w.gap()
        a, b = w.track(0, w.clock(0)), w.track(1, w.clock(1))
        stray(rng, (a, b)[int(rng.integers(0, 2))], w.lat0)
        g = w.track(0, w.clock(0))
        g[1] += rng.normal(0, 1.5, len(g[0])) / M
        g[2] += rng.normal(0, 1.5, len(g[0])) / M / np.cos(np.radians(w.lat0))
        for how, kw in (("a receiver", {"receivers": [({"name": "gps"}, g)]}), ("an own limit", {"own": float(rng.uniform(5, 100))})) if old else ():
            ask = lambda m: m.compare({"obj": {"name": "ref"}, "track": a, "kind": "truth", "why": None}, [({"name": "nav"}, b)], **kw)["nav"][0]         # noqa: B023,E731
            x, y = ask(rf), ask(old)
            put(f"K, {how}", all(x[k] == y[k] for k in ("judge", "beyond", "usual", "end", "stands", "lag")), (x["judge"]["verdict"], y["judge"]["verdict"]))
        # L: a simulation's
        t, n_, e_ = simulated(int(rng.choice([3000, 30000])), float(rng.uniform(300, 3600)), float(rng.uniform(5, 60)))
        tr = [t, 32 + n_ / M, 35 + e_ / M / np.cos(np.radians(32))]
        q = run(tr, [t, tr[1] + (6 * np.exp(-((t - t[-1] / 2) / 30) ** 2) + 0.3 * np.sin(t / 50)) / M, tr[2]])
        put("L", q is not None and not q["far"], q and q["far"][:3])
    table(rows)


def simulated(n: int, long: float = 3600.0, v: float = 30.0) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A simulation's truth: straight legs at one speed, a turn 40 s of each 100, no noise."""
    t = np.linspace(0, long, n)
    way = np.cumsum(np.where(t % 100 < 60, 0, np.radians(180) / 40)) * t[1]
    return t, np.cumsum(v * np.cos(way)) * t[1], np.cumsum(v * np.sin(way)) * t[1]


def cost(main: str) -> None:
    """reference.compare here against `main`'s, in turn, five times each: the quickest."""
    import subprocess
    code = """
import sys, time, json, numpy as np
sys.path.insert(0, sys.argv[1]); sys.path.insert(1, sys.argv[2])
from svcore import reference as rf
import measure_track_gap as m
out = {}
for n in (30000, 200000, 1000000):
    for kind in ("simulated", "legs", "circle", "eight"):
        if kind == "simulated":
            t, x, y = m.simulated(n); a = [t, 32 + x / m.M, 35 + y / m.M]; b = [t, a[1] + 6e-5 * np.exp(-((t - 2000) / 30) ** 2), a[2]]
        else:
            rng = np.random.default_rng(1); w = m.Made(rng, long=3600, rates=(n / 3600, n / 3600)); k = 0
            while w.kind != kind:
                k += 1; rng = np.random.default_rng(k); w = m.Made(rng, long=3600, rates=(n / 3600, n / 3600))
            w.gap(); a, b = w.track(0, w.clock(0)), w.track(1, w.clock(1))
        best = 9e9
        for _ in range(4):
            t0 = time.perf_counter(); rf.compare({"obj": {"name": "r"}, "track": a, "kind": "truth", "why": None}, [({"name": "n"}, b)]); best = min(best, time.perf_counter() - t0)
        out["%s %d" % (kind, n)] = best
print(json.dumps(out))
"""
    import json
    best: Dict[str, Dict[str, float]] = {}
    for _ in range(3):
        for who, root in (("main", main), ("here", ROOT)):
            got = json.loads(subprocess.run([sys.executable, "-c", code, os.path.join(root, "backend"), os.path.join(ROOT, "tools")], capture_output=True, text=True, check=True).stdout.splitlines()[-1])
            best[who] = {k: min(v, best.get(who, got)[k]) for k, v in got.items()}
    print("| Track | main, s | here, s | times |\n|---|---|---|---|")
    for k, v in best["main"].items():
        print(f"| {k} | {v:.3f} | {best['here'][k]:.3f} | {best['here'][k] / v:.2f} |")


def table(rows: Dict[str, Any]) -> None:
    print("| Row | Right | |\n|---|---|---|")
    for row, got in rows.items():
        n = sum(1 for ok, _n in got if ok)
        print(f"| {row} | {n} of {len(got)} | {100 * n / len(got):.1f} % |")
    for row, got in rows.items():
        for ok, note in [x for x in got if x[0] == row.startswith("C0")][:5]:
            print("   ", row, note, file=sys.stderr)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["today", "same", "made", "lone", "cost"])
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--per", type=int, default=300)
    ap.add_argument("--main", help="the root of a checkout to hold it to")
    q_ = ap.parse_args()
    {"today": today, "same": same, "lone": lambda: lone(q_.seed, q_.per, q_.main), "cost": lambda: cost(q_.main)}.get(q_.what, lambda: made(q_.seed, q_.per))()
