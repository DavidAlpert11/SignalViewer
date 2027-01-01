"""MAP M4: how far a navigation solution went from the reference - what each part of the app says of it today, over every example; and the
line on the map against tracks whose gap is known (docs/dev/reviews/2_0/map_gap_far.md).

    python tools/measure_track_gap.py today               # who says which number, every example with two tracks and more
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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["today"])
    today()
