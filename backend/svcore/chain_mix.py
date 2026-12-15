"""GN5: the mixer's round trip - pure functions on the fitted mixing matrix (svcore/chain.mixer_fit) and, when the model
file has one, the vehicle's own mixer: given as a matrix (`mixer.<output>.roll / pitch / yaw / thrust`) or as the
geometry it comes from (`mixer.<motor>.x / y / spin` - metres forward / right, +1 clockwise seen from above). The model's
mixer is the pseudo-inverse of the geometry's effectiveness; the recording's is the least-squares fit. Compared column by
column (an axis' scale is the input's own unit, so only its direction counts), row by row (which output is which), and
in a round trip: what the vehicle's effectiveness makes of the fitted mixer should be each axis alone."""
from __future__ import annotations

import itertools
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

AXES = ("roll", "pitch", "yaw", "thrust")
GEOMETRY = ("x", "y", "spin")


def model_mixer(flat: Optional[Dict[str, Any]], axes: Sequence[str]) -> Optional[Dict[str, Any]]:
    """the model's mixer as {form, rows: {output: {axis: coef}}}: form "matrix" (coefficients given), "geometry" (motors'
    places and spins, the mixer their effectiveness' pseudo-inverse) or None (a mixer section with neither - the words say
    what to add). None when the model has no mixer section at all."""
    if not flat:
        return None
    outs: Dict[str, Dict[str, float]] = {}
    for k, v in flat.items():
        parts = k.split(".")
        if len(parts) == 3 and parts[0].lower() == "mixer" and isinstance(v, (int, float)) and not isinstance(v, bool):
            outs.setdefault(parts[1], {})[parts[2].lower()] = float(v)
    if not outs and not any(k.lower().startswith("mixer") for k in flat):
        return None
    mat = {o: {a: c.get(a, 0.0) for a in axes} for o, c in outs.items() if any(a in c for a in AXES)}
    if mat:
        return {"form": "matrix", "rows": mat}
    geo = {o: c for o, c in outs.items() if "x" in c and "y" in c}
    if len(geo) >= 3:
        names = list(geo)
        B = np.array([[-geo[o]["y"] for o in names], [geo[o]["x"] for o in names],
                      [-geo[o].get("spin", 0.0) for o in names], [1.0 for _ in names]])     # roll, pitch, yaw, thrust
        rows = {a: B[AXES.index(a)] for a in axes}
        M = np.linalg.pinv(np.array([rows[a] for a in axes]))          # outputs × axes
        return {"form": "geometry", "rows": {o: {a: float(M[i, j]) for j, a in enumerate(axes)} for i, o in enumerate(names)}}
    return {"form": None, "rows": {}}


def _cols(M: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(M, axis=0)
    return M / np.where(n > 0, n, 1.0)


def round_trip(M: np.ndarray, axes: Sequence[str], B: Optional[np.ndarray] = None) -> Dict[str, Any]:
    """M (outputs × axes) taken back through B (axes × outputs; the pseudo-inverse of M when None): R = B·M with each
    column scaled by its own diagonal. Per axis: its leakage into the others (largest |off-diagonal|), its sign (the
    diagonal's), and whether it can be told apart at all (rank). cond: how far from independent the axes are."""
    M = _cols(np.asarray(M, float))
    if B is None:
        B = np.linalg.pinv(M)
    R = np.asarray(B, float) @ M
    rank = int(np.linalg.matrix_rank(M, tol=1e-6))
    s = np.linalg.svd(M, compute_uv=False)
    cond = float(s[0] / s[-1]) if s[-1] > 1e-12 else float("inf")
    rows = []
    for j, a in enumerate(axes):
        d = R[j, j]
        col = R[:, j] / (abs(d) if abs(d) > 1e-9 else 1.0)
        leak = max((abs(col[i]) for i in range(len(axes)) if i != j), default=0.0)
        into = axes[int(np.argmax([abs(col[i]) if i != j else -1 for i in range(len(axes))]))] if len(axes) > 1 else None
        rows.append({"axis": a, "sign": 1 if d > 0 else -1 if d < 0 else 0, "leak": float(leak), "into": into,
                     "lost": bool(abs(d) < 1e-6)})
    lost = []                                            # the axes that cannot be told apart: the null space's largest parts
    if rank < len(axes):
        _, _, vt = np.linalg.svd(M)
        for v in vt[rank:]:
            lost += [axes[i] for i in np.argsort(-np.abs(v))[:2] if abs(v[i]) > 0.3]
    return {"rank": rank, "cond": cond, "axes": rows, "lost": sorted(set(lost), key=list(axes).index)}


def match(fit: Dict[str, Dict[str, float]], ref: Dict[str, Dict[str, float]], axes: Sequence[str]) -> Dict[str, Any]:
    """the fitted mixer against the model's: which model output each recorded one behaves as (the best assignment of the
    column-normalised magnitudes - permutations up to 8 outputs, else greedy), each axis' direction (cosine of the mapped
    columns; below zero: the axis is reversed), and the rows whose name says otherwise than their behaviour."""
    fn, rn = list(fit), list(ref)
    F = _cols(np.array([[fit[o].get(a, 0.0) for a in axes] for o in fn]))
    G = _cols(np.array([[ref[o].get(a, 0.0) for a in axes] for o in rn]))

    def score(i: int, k: int) -> float:
        return float(np.dot(np.abs(F[i]), np.abs(G[k])) / ((np.linalg.norm(F[i]) * np.linalg.norm(G[k])) or 1.0))
    S = np.array([[score(i, k) for k in range(len(rn))] for i in range(len(fn))])
    best: Tuple[float, Tuple[int, ...]] = (-1.0, ())
    if len(fn) <= len(rn) <= 8:
        for perm in itertools.permutations(range(len(rn)), len(fn)):
            v = float(sum(S[i, k] for i, k in enumerate(perm)))
            if v > best[0] + 1e-9:
                best = (v, perm)
    else:
        used: List[int] = []
        for i in range(len(fn)):
            k = max((k for k in range(len(rn)) if k not in used), key=lambda k: S[i, k], default=None)
            if k is None:
                break
            used.append(k)
        best = (float(sum(S[i, k] for i, k in enumerate(used))), tuple(used))
    perm = best[1]
    pairs = {fn[i]: rn[k] for i, k in enumerate(perm)}
    by_name = {o: next((r for r in rn if _same(o, r)), None) for o in fn}
    swaps = []
    for o in fn:
        nm = by_name[o]
        if o in pairs and nm and pairs[o] != nm and float(S[fn.index(o)][rn.index(pairs[o])]) > float(S[fn.index(o)][rn.index(nm)]) + 0.1:
            swaps.append({"output": o, "behaves": pairs[o], "named": nm})
    Gm = np.array([G[rn.index(pairs[o])] for o in fn if o in pairs])
    Fm = np.array([F[fn.index(o)] for o in fn if o in pairs])
    signs = []
    for j, a in enumerate(axes):
        c = float(np.dot(Fm[:, j], Gm[:, j]))
        signs.append({"axis": a, "cos": c, "sign": 1 if c > 0.5 else -1 if c < -0.5 else 0})
    return {"pairs": pairs, "swaps": swaps, "signs": signs, "fit": float(best[0] / max(len(perm), 1))}


def _same(a: str, b: str) -> bool:
    """a recorded output and a model output named alike: act.vtail_l_cmd ~ vtail_l"""
    a = a.lower().rsplit(".", 1)[-1]
    for suf in ("_cmd", "_out", "_pwm"):
        a = a[: -len(suf)] if a.endswith(suf) else a
    return a == b.lower()


def given_up(X: np.ndarray, Y: np.ndarray, M: np.ndarray, offset: np.ndarray, sat: np.ndarray, axes: Sequence[str]) -> Optional[Dict[str, Any]]:
    """under saturation: what the outputs did (Y, at their stops) taken back to the axes through the fitted mixer's
    pseudo-inverse, against what was asked (X). Per axis the share achieved; the axis given up is the one furthest from
    its command. None with fewer than 10 saturated samples."""
    if int(sat.sum()) < 10:
        return None
    A = (np.linalg.pinv(M) @ (Y[sat] - offset).T).T
    Xs = X[sat]
    rows: List[Dict[str, Any]] = []
    for j, a in enumerate(axes):
        ask = float(np.sqrt(np.mean(Xs[:, j] ** 2)))
        if ask < 1e-9:
            continue
        rows.append({"axis": a, "achieved": float(np.clip(1.0 - np.sqrt(np.mean((A[:, j] - Xs[:, j]) ** 2)) / ask, 0.0, 1.0))})
    if not rows:
        return None
    worst = min(rows, key=lambda r: float(r["achieved"]))
    return {"samples": int(sat.sum()), "axes": rows, "axis": worst["axis"], "achieved": worst["achieved"]}


def effect_sign(t: np.ndarray, u: Dict[str, np.ndarray], rate: Dict[str, np.ndarray]) -> List[Dict[str, Any]]:
    """each axis' command against what the vehicle did: the body rate's derivative fitted on the three commands and the
    rate itself (its damping), so a closed loop's own correlation does not decide it. sign +1: the command turns the
    vehicle the way it is named; -1: the other way. r: how much of the derivative the fit explains."""
    out = []
    keys = [a for a in ("roll", "pitch", "yaw") if a in u]
    for a in keys:
        if a not in rate:
            continue
        w = rate[a]
        dt = np.gradient(t)
        dw = np.gradient(w) / np.where(dt > 0, dt, np.nan)
        X = np.column_stack([u[k] for k in keys] + [w, np.ones(len(t))])
        ok = np.isfinite(dw) & np.all(np.isfinite(X), axis=1)
        if ok.sum() < 20 or np.std(u[a][ok]) < 1e-9:
            continue
        coef, *_ = np.linalg.lstsq(X[ok], dw[ok], rcond=None)
        fit = X[ok] @ coef
        ss = float(np.sum((dw[ok] - dw[ok].mean()) ** 2))
        r2 = 1.0 - float(np.sum((dw[ok] - fit) ** 2)) / ss if ss > 0 else 0.0
        c = float(coef[keys.index(a)]) * float(np.std(u[a][ok])) / (float(np.std(dw[ok])) or 1.0)
        out.append({"axis": a, "sign": 1 if c > 0 else -1, "effect": c, "r2": r2})
    return out
