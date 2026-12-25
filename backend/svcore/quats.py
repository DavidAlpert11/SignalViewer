"""Which four signals of a recording are a quaternion, where its scalar is, and which way it turns (a GNC engineer, 2026-12-25:
`att_q1 .. att_q4` was "Attitude: none"). General: four signals of one name with a component's ending - q0..q3, q1..q4,
qw qx qy qz, [0..3] - whose squares add up to 1 all along.

The scalar's place is taken from the names when they say it (w); else, with the sense (body -> reference or the reverse), from
what else the recording measured: the gyros (the turning the quaternion itself shows, in body axes, must be theirs), else
the velocity (a vehicle that flies forward moves along its own x). Of the four ways to read the four numbers the one that
fits is told only when it fits well and the others do not - otherwise nothing is claimed (`by`: None) and the person is
asked with nothing pre-decided. Never silent: the caller asks once, with these numbers."""
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import vectors as vec

MOST = 4000                                    # samples looked at (evenly; neighbours kept for the turning)
NORM = 0.02                                    # |q| this near to 1 (rounded logs, a filter that drifts)
SETS = (("w", "x", "y", "z"), ("0", "1", "2", "3"), ("1", "2", "3", "4"))
_COMP = re.compile(r"^(.*?)[_.\s-]?(?:\[([0-4])\]|([0-4wxyz]))$", re.I)
_UNIT = re.compile(r"\s*\[(?!\d+\])[^\]]*\]\s*$")
GYRO = (("p", "q", "r"), ("x", "y", "z"))
_RATE = re.compile(r"gyr|omega|rate|pqr|body_?rate|^w$|ang_?vel", re.I)
_VEL = re.compile(r"vel|speed|^v$|^v_?ned", re.I)


def candidates(names: Sequence[str]) -> List[Dict[str, Any]]:
    """The sets of four by their names: {names (in the order written), stem, scalar: "w" said by the names, else None}."""
    by: Dict[str, Dict[str, str]] = {}
    for n in names:
        m = _COMP.match(_UNIT.sub("", n))
        if m:
            by.setdefault(m.group(1), {}).setdefault((m.group(2) or m.group(3)).lower(), n)
    out = []
    for stem, got in by.items():
        for want in SETS:
            if all(k in got for k in want) and not (want[0] == "1" and "0" in got):
                if want[0] == "w" or re.search(r"q(uat(ernion)?)?[_.\s]*$|q(uat(ernion)?)?[._]", stem, re.I) or want[0] != "w" and stem.lower().endswith("q"):
                    out.append({"names": [got[k] for k in want], "stem": stem.rstrip("_. -"), "scalar": "w" if want[0] == "w" else None})
                break
    return out


def _split(name: str) -> List[str]:
    return [x for x in re.split(r"[_.\s\[\]/-]+", _UNIT.sub("", name).lower()) if x]


def _triple(names: Sequence[str], sets: Sequence[Sequence[str]], about: "re.Pattern[str]") -> Optional[Tuple[str, ...]]:
    """Three signals whose names differ only in one word, each of `sets` in order, the rest of the name being `about` it."""
    by: Dict[Tuple[str, ...], Dict[str, str]] = {}
    words = {w for s in sets for w in s}
    for n in names:
        parts = _split(n)
        for k, w in enumerate(parts):
            for tok, rest in ((w, ""), (w[-1:], w[:-1])):
                if tok in words and (rest or tok == w) and (about.search("_".join(parts[:k] + ([rest] if rest else []))) if k or rest else False):
                    by.setdefault(tuple(parts[:k] + [rest + "*"] + parts[k + 1:]), {}).setdefault(tok, n)
    for got in by.values():
        for s in sets:
            if all(w in got for w in s):
                return tuple(got[w] for w in s)
    return None


def velocity_ned(names: Sequence[str]) -> Optional[Tuple[Tuple[str, ...], bool]]:
    """A velocity over the ground: (three names, True for east / north / up)."""
    got = _triple(names, (("n", "e", "d"), ("north", "east", "down")), _VEL)
    if got:
        return got, False
    got = _triple(names, (("e", "n", "u"), ("east", "north", "up")), _VEL)
    return (got, True) if got else None


def _pick(t: np.ndarray) -> np.ndarray:
    """Places in the recording, evenly, each with its next sample"""
    n = len(t) - 1
    return np.arange(n) if n <= MOST else np.unique(np.linspace(0, n - 1, MOST).astype(int))


def _read(q: np.ndarray, last: bool, rev: bool) -> np.ndarray:
    """(3, 3, n) body -> reference of the four numbers read so"""
    R = vec.quat_to_dcm(q[[3, 0, 1, 2]] if last else q)
    return np.transpose(R, (1, 0, 2)) if rev else R


def judge(t: np.ndarray, q: np.ndarray, gyro: Optional[np.ndarray] = None, vel: Optional[np.ndarray] = None,
          said_last: Optional[bool] = None) -> Dict[str, Any]:
    """The way to read `q` (4, n) that the other measurements show. gyro: (3, n) body rates (any angle unit); vel: (3, n) N / E / D."""
    lasts = (False, True) if said_last is None else (said_last,)
    ways = [(a, b) for a in lasts for b in (False, True)]
    k = _pick(t)
    out: Dict[str, Any] = {"qlast": said_last, "rev": None, "by": None}
    if gyro is not None:
        dt = t[k + 1] - t[k]
        w = 0.5 * (gyro[:, k] + gyro[:, k + 1])
        ok = np.isfinite(w).all(axis=0) & (dt > 0) & np.isfinite(q[:, k]).all(axis=0) & np.isfinite(q[:, k + 1]).all(axis=0)
        fits = []
        for last, rev in ways:
            A, B = _read(q[:, k[ok]], last, rev), _read(q[:, k[ok] + 1], last, rev)
            r = np.radians(vec.rotvec(np.einsum("jin,jkn->ikn", A, B))) / dt[ok]
            scale = float(np.sqrt(np.sum(w[:, ok] ** 2)))
            fits.append(min((float(np.sqrt(np.sum((r * u - w[:, ok]) ** 2))) / scale for u in (1.0, 180 / np.pi)), default=9.0) if scale > 0 else 9.0)
        best = int(np.argmin(fits))
        others = [f for j, f in enumerate(fits) if j != best]
        # the turning must be there at all, and be the gyros' in this reading and in no other
        if ok.sum() > 50 and fits[best] < 0.35 and min(others) > 2.5 * fits[best] and min(others) > 0.6:
            out.update(qlast=ways[best][0], rev=ways[best][1], by="gyro", fit=round(1 - fits[best], 3))
    if vel is not None:
        speed = np.sqrt(np.sum(vel ** 2, axis=0))
        ok = np.isfinite(speed) & np.isfinite(q).all(axis=0)
        fast = ok & (speed > max(1.0, 0.3 * float(np.nanmax(speed)) if ok.any() else 1.0))
        body = {}
        if fast.sum() > 50:
            j = np.flatnonzero(fast)
            j = j[:: max(1, len(j) // MOST)]
            for way in ways:
                b = np.einsum("jin,jn->in", _read(q[:, j], *way), vel[:, j])
                body[way] = (b, float(np.mean(b[0] / speed[j])))
            order = sorted(ways, key=lambda x: -body[x][1])
            if out["by"] is None and body[order[0]][1] > 0.9 and body[order[1]][1] < 0.8:
                out.update(qlast=order[0][0], rev=order[0][1], by="velocity", fit=round(body[order[0]][1], 3))
            now = (bool(out["qlast"]), bool(out["rev"]))
            if now in body:                                # the check a person reads: his velocity in body axes, this way and the other
                out["forward"] = [round(float(v), 2) + 0.0 for v in np.median(body[now][0], axis=1)]
                out["other"] = [round(float(v), 2) + 0.0 for v in np.median(body[(now[0], not now[1])][0], axis=1)]
    return out


def of_run(store, rid: str) -> List[Dict[str, Any]]:
    """The recording's quaternions: names (as written), stem, scalarBy ("names" / "data" / None), qlast, rev, by, flips (how often the
    signs of all four turn over: the same attitude), forward / other (the velocity in body axes in this sense and in the other)."""
    names = [n for n in store.runs[rid].run.signals]
    out = []
    for c in candidates(names):
        rows = [store.signal(f"{rid}/{n}") for n in c["names"]]
        t = np.asarray(rows[0][0], dtype=np.float64)
        if len(t) < 100 or any(len(r[0]) != len(t) for r in rows):
            continue
        q = np.vstack([np.asarray(r[1], dtype=np.float64) for r in rows])
        size = np.linalg.norm(q, axis=0)
        fin = np.isfinite(size)
        if fin.sum() < 100 or float(np.mean(np.abs(size[fin] - 1) < NORM)) < 0.99 or float(np.max(np.ptp(q[:, fin], axis=1))) < 1e-6:
            continue

        def on(ids: Optional[Sequence[str]]) -> Optional[np.ndarray]:
            if not ids:
                return None
            got = [store.signal(f"{rid}/{n}") for n in ids]
            if any(len(a) < 2 for a, _ in got):
                return None
            return np.vstack([np.interp(t, np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64), np.nan, np.nan) for a, b in got])
        rest = [n for n in names if n not in c["names"]]
        v = velocity_ned(rest)
        vel = on(v[0]) if v else None
        if v and v[1] and vel is not None:
            vel = np.vstack([vel[1], vel[0], -vel[2]])
        said = False if c["scalar"] == "w" else None
        j = judge(t, q, on(_triple(rest, GYRO, _RATE)), vel, said)
        dots = np.einsum("ij,ij->j", q[:, 1:], q[:, :-1])
        out.append({"names": c["names"], "stem": c["stem"], "scalarBy": "names" if said is not None else "data" if j["by"] else None, **j,
                    "flips": int(np.sum(dots[np.isfinite(dots)] < -0.5))})
    return out
