"""IMP-2 (owner, 2026-12-27: "simply estimated from the vehicle's motion so far", the same for every object): at every moment of a
track, from what was recorded UP TO it, where it would come down. Nothing is asked and the kind of vehicle is not needed.

What carries it is read from the track: the acceleration less gravity (what an accelerometer would feel), across the way it flies.
  falls    nothing carries it: a body with the drag it shows now (its loss of energy over the last seconds)
  sinks    something carries it and it comes down steadily: its path goes on as it does now, under power or not
  holds    carried, not coming down: a glide without thrust - its own earlier loss of energy, else a typical glide
  hovered  it was seen to stand in the air: no wing, so no glide; only the cross ("nothing carries it from now")
  ground, unknown
The wind: the air's velocity is along the nose, so the part of the ground velocity across the nose is the wind's (and a constant error of
the heading); it is known once the vehicle has turned. No thrust is assumed anywhere: a motor takes it further than the area says.

Causal by construction: an even grid of DT, each value read between the samples on its two sides and given at the later of them; windows that
end there; one pass forward. Cut the recording at t and every moment up to t has the same answer (a test does). Pure numpy."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from svcore import ballistic as bl

G = bl.G
DT = 0.2                                         # s: the grid
WIN = (3.0, 8.0)                                 # s: a parabola over this gives velocity and acceleration; the longer one for a noisy track
HOLE = 3.0                                       # s: between samples further apart nothing is known
STEADY = 8.0                                     # s of the same sinking before it is taken to go on
TYPICAL = (6.0, 10.0, 18.0)                      # the glide ratio of a winged vehicle nobody described: 90 % lie within
STATES = ("ground", "falls", "sinks", "holds", "hovered", "unknown")
HOW = ("none", "now", "own", "typical", "drag", "noDrag", "pushed")
SECTORS = 24                                     # the area: how far, every 15 degrees from north
Series = Tuple[np.ndarray, np.ndarray]


def _known(s: Series, g: np.ndarray, cols: Sequence[np.ndarray] = ()) -> Tuple[List[np.ndarray], np.ndarray]:
    """the values of a signal (and of `cols`, on its samples) on the grid, and when each was known: the time of the sample after it. A value
    held between two fixes is one fix (a standing one is still said once a second); NaN across a hole"""
    t = np.asarray(s[0], dtype=np.float64)
    ys = [np.asarray(y, dtype=np.float64) for y in (s[1], *cols)]
    ok = np.isfinite(t) & np.all([np.isfinite(y) for y in ys], axis=0)
    ok[ok] = np.diff(np.maximum.accumulate(t[ok]), prepend=-np.inf) > 0
    t, ys = t[ok], [y[ok] for y in ys]
    if len(t) < 2:
        return [np.full(len(g), np.nan) for _ in ys], np.full(len(g), np.inf)
    new = np.r_[True, np.any([np.diff(y) != 0 for y in ys], axis=0)]
    last = np.maximum.accumulate(np.where(new, np.arange(len(t)), 0))
    held = np.floor(t - t[last])
    new |= np.r_[False, (held[1:] != held[:-1]) & (held[1:] > 0)]
    t, ys = t[new], [y[new] for y in ys]
    if len(t) < 2:
        return [np.full(len(g), np.nan) for _ in ys], np.full(len(g), np.inf)
    k = np.clip(np.searchsorted(t, g, side="left"), 0, len(t) - 1)
    gap = (k > 0) & (t[k] - t[np.maximum(k - 1, 0)] > HOLE)
    out = (g < t[0]) | (g > t[-1])
    return [np.where(gap | out, np.nan, np.interp(g, t, y)) for y in ys], np.where(g > t[-1], np.inf, t[k])


def _trail(p: np.ndarray, seconds: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """a parabola over the window that ends at each step: the velocity at its middle and at its end, the acceleration, and how far the samples
    lie from it (rms)"""
    n = int(round(seconds / DT)) // 2 * 2 + 1
    x = np.arange(-(n - 1), 1) * DT
    A = np.c_[np.ones(n), x, x * x]
    c = np.linalg.pinv(A)
    N = len(p)
    nan = np.full(p.shape, np.nan)
    if N < n:
        return nan, nan, nan, np.full(N, np.nan)

    def run(row: np.ndarray) -> np.ndarray:
        out = np.stack([np.convolve(p[:, k], row[::-1])[:N] for k in range(p.shape[1])], axis=1)
        out[:n - 1] = np.nan
        return out
    slope, curve = run(c[1]), 2 * run(c[2])
    mid = run((np.eye(n) - A @ c)[n // 2])        # the middle sample's distance from the parabola
    r2 = np.sum(mid ** 2, axis=1)
    return slope - curve * (n // 2) * DT, slope, curve, np.sqrt(r2 / 3)


def _at_or_before(s: Series, at: np.ndarray) -> np.ndarray:
    """the last value a signal had by each time"""
    t, y = np.asarray(s[0], dtype=np.float64), np.asarray(s[1], dtype=np.float64)
    ok = np.isfinite(t) & np.isfinite(y)
    t, y = t[ok], y[ok]
    k = np.searchsorted(t, at, side="right") - 1
    if not len(t):
        return np.full(len(at), np.nan)
    return np.where((k >= 0) & (at - t[np.maximum(k, 0)] <= HOLE), y[np.maximum(k, 0)], np.nan)


def _back(y: np.ndarray, k: int) -> np.ndarray:
    """y k steps earlier"""
    out = np.full(y.shape, np.nan)
    if k < len(y):
        out[k:] = y[:len(y) - k]
    return out


def _over(y: np.ndarray, k: int) -> np.ndarray:
    """the sum of y over the last k steps (NaN counted as 0), along the first axis"""
    c = np.cumsum(np.nan_to_num(y), axis=0)
    out = c.copy()
    out[k:] = c[k:] - c[:-k]
    return out


def _wind(v: np.ndarray, yaw: np.ndarray, use: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """the wind (north, east) at each step from the ground velocity across the nose over the last 15 minutes, and one standard deviation of
    its worse direction. Unknowns: the wind and a constant error of the heading (a declination not set)"""
    s, c = np.sin(yaw), np.cos(yaw)
    gs = np.hypot(v[:, 0], v[:, 1])
    y = -v[:, 0] * s + v[:, 1] * c
    ok = use & np.isfinite(y) & (gs > 5.0)
    X = np.where(ok[:, None], np.stack([-s, c, gs], axis=1), 0.0)
    y = np.where(ok, y, 0.0)
    k = int(900 / DT)
    XX, Xy = _over(np.nan_to_num(X)[:, :, None] * np.nan_to_num(X)[:, None, :], k), _over(np.nan_to_num(X) * np.nan_to_num(y)[:, None], k)
    yy, n = _over(y * y, k), _over(ok.astype(float), k)
    prior = np.diag([1 / 8.0 ** 2, 1 / 8.0 ** 2, 1 / math.radians(3.0) ** 2])   # winds of 8 m/s, headings 3 degrees off
    each = 30.0 / DT                               # errors and gusts last tens of seconds: that many samples say one thing
    beta = np.linalg.solve(XX / each / 0.5 ** 2 + prior, (Xy / each / 0.5 ** 2)[:, :, None])[:, :, 0]
    rest = np.maximum(yy - 2 * np.sum(beta * Xy, axis=1) + np.einsum("ni,nij,nj->n", beta, XX, beta), 0.0) / np.maximum(n, 1)
    var = np.maximum(rest, 0.4 ** 2)
    A = XX / each / var[:, None, None] + prior
    beta = np.linalg.solve(A, (Xy / each / var[:, None])[:, :, None])[:, :, 0]
    cov = np.linalg.inv(A)[:, :2, :2]
    half, d = (cov[:, 0, 0] + cov[:, 1, 1]) / 2, np.hypot((cov[:, 0, 0] - cov[:, 1, 1]) / 2, cov[:, 0, 1])
    return beta[:, :2], np.sqrt(half + d + 0.3 ** 2 + np.sum((0.1 * beta[:, :2]) ** 2, axis=1))      # (a wind is never one wind: a tenth of it)


def _lost(d: np.ndarray, way: np.ndarray, k: int, skip: int = 0) -> np.ndarray:
    """metres of `d` lost for each metre of the way over k steps, that ended `skip` steps ago"""
    a, b = _back(d, k + skip), _back(d, skip) if skip else d
    wa, wb = _back(way, k + skip), _back(way, skip) if skip else way
    with np.errstate(invalid="ignore", divide="ignore"):
        return (a - b) / np.maximum(wb - wa, 1e-6)


def _down(lat: np.ndarray, lon: np.ndarray, alt: np.ndarray, un: np.ndarray, ue: np.ndarray, floor: bl.Floor) -> Tuple[np.ndarray, np.ndarray]:
    """straight down a slope to the ground: (un, ue) is the way over the ground, north and east, for each metre of height lost. Returns the metres
    of height lost until it meets the ground, and the ground's height there"""
    kn, ke = math.degrees(1 / bl.R_EARTH), np.degrees(1 / (bl.R_EARTH * np.cos(np.radians(lat))))
    low = floor.under(lat, lon)
    lost = np.maximum(alt - low, 0.0)
    if floor.by != "terrain":
        return lost, low
    f = np.linspace(0.0, 1.0, 81)[1:]
    done = np.zeros(len(lat), dtype=bool)
    end = low.copy()
    deep = lost.copy()
    for _ in range(5):                            # (the ground may fall away under it: further down each time)
        i = np.flatnonzero(~done & (deep > 0))
        if not len(i):
            break
        H = deep[i, None] * f
        g = floor.under(lat[i, None] + un[i, None] * H * kn, lon[i, None] + ue[i, None] * H * ke[i, None])
        over = np.c_[(alt[i] - floor.under(lat[i], lon[i]))[:, None], alt[i, None] - H - g]
        hit = over[:, 1:] <= 1e-6
        got = hit.any(axis=1)
        k = np.argmax(hit, axis=1)
        r = np.arange(len(i))
        a, b = over[r, k], over[r, k + 1]
        part = np.where(a - b > 0, a / np.maximum(a - b, 1e-9), 0.0)
        H0 = np.c_[np.zeros(len(i)), H]
        there = H0[r, k] + part * (H0[r, k + 1] - H0[r, k])
        lost[i] = np.where(got, there, deep[i])
        end[i] = alt[i] - lost[i]
        done[i] = got
        deep[i] = np.where(got, deep[i], np.maximum(alt[i] - g.min(axis=1), deep[i] * 1.2))
    return lost, end


def _place(lat: np.ndarray, lon: np.ndarray, n: np.ndarray, e: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    return lat + np.degrees(n / bl.R_EARTH), lon + np.degrees(e / (bl.R_EARTH * np.cos(np.radians(lat))))


def _moments(known: np.ndarray, state: np.ndarray, points: int) -> np.ndarray:
    """the steps to answer: evenly over the recording, the last two minutes each second, and both sides of every change of state"""
    ok = np.flatnonzero(np.isfinite(known))
    ok = ok[np.diff(known[ok], prepend=-np.inf) > 0]
    if not len(ok):
        return ok
    t = known[ok]
    want = np.r_[np.linspace(t[0], t[-1], max(2, points)), np.arange(max(t[0], t[-1] - 120.0), t[-1], 1.0)]
    k = np.searchsorted(t, want).clip(0, len(t) - 1)
    turn = np.flatnonzero(np.diff(state[ok]) != 0)
    return ok[np.unique(np.r_[k, turn, turn + 1])]


def estimate(signals: Sequence[Series], yaw: Optional[Series] = None, floor: Optional[bl.Floor] = None, points: int = 800,
             landing: Optional[Tuple[float, float, float]] = None, wingless: bool = False) -> Dict[str, Any]:
    """signals: latitude, longitude (degrees), altitude (m) and maybe the velocity north, east, down; yaw: the heading, in RADIANS. landing: (t,
    lat, lon) where it really came down - the only thing here that is not of the past, and it goes only into `off`. wingless: known to be a
    drone or the like - as if it had been seen to hover. Returns arrays, one value for each moment (NaN: none): see app/routes/objects.py"""
    floor = floor or bl.floor_of(signals)
    t0s = [np.asarray(s[0], dtype=np.float64) for s in signals[:3]]
    starts = [float(t[np.isfinite(t)][0]) for t in t0s if np.isfinite(t).any()]
    ends = [float(t[np.isfinite(t)][-1]) for t in t0s if np.isfinite(t).any()]
    none: Dict[str, Any] = {"t": np.zeros(0)}
    if len(starts) < 3 or min(ends) - max(starts) < 1.0:
        return none
    if (min(ends) - max(starts)) / DT > 2e6:
        raise bl.BallisticError("The recording is too long for this estimate - cut it to the flight.")
    g = np.arange(max(starts), min(ends) + 1e-9, DT)
    lon_on = np.interp(t0s[0], t0s[1], np.asarray(signals[1][1], dtype=np.float64)) if len(t0s[0]) != len(t0s[1]) or not np.array_equal(t0s[0], t0s[1]) \
        else np.asarray(signals[1][1], dtype=np.float64)
    (lat, lon), k1 = _known((signals[0][0], signals[0][1]), g, [lon_on])
    (alt,), k2 = _known(signals[2], g)
    known = np.maximum(k1, k2)
    if not np.array_equal(t0s[0], t0s[1]):
        known = np.maximum(known, _known(signals[1], g)[1])
    first = np.flatnonzero(np.isfinite(lat) & np.isfinite(lon) & np.isfinite(alt))
    if len(first) < 5:
        return none
    la0, lo0 = float(lat[first[0]]), float(lon[first[0]])
    p = np.stack([np.radians(lat - la0) * bl.R_EARTH, np.radians(lon - lo0) * bl.R_EARTH * math.cos(math.radians(la0)), alt], axis=1)
    N = len(g)
    # the motion: over 3 s, and over 8 where the track is too noisy for that
    parts = [_trail(p, w) for w in WIN]
    n3 = int(round(WIN[0] / DT)) // 2
    trust = []
    for w, (_, _, _, r) in zip(WIN, parts):
        n = int(w / DT)
        held = _over(r ** 2, int(20 / DT)) / np.maximum(_over(np.isfinite(r).astype(float), int(20 / DT)), 1)
        trust.append(np.sqrt(held) * math.sqrt(720.0 / n) / w ** 2 <= 1.0)           # one standard deviation of the acceleration, m/s2
    pick = trust[0] | ~trust[1]
    vmid, vend, acc = (np.where(pick[:, None], parts[0][i], parts[1][i]) for i in range(3))
    clear = trust[0] | trust[1]
    vmid3 = parts[0][0]                                                          # (always the same delay: for sums over time)
    gs = np.hypot(vend[:, 0], vend[:, 1])
    under = np.full(N, np.nan)
    has = np.isfinite(lat) & np.isfinite(alt)
    under[has] = floor.under(lat[has], lon[has])
    agl = alt - under
    # the wind: the nose at the middle of the window the velocity is of
    wind, wsd = np.zeros((N, 2)), np.full(N, np.inf)
    f = acc + np.array([0.0, 0.0, G])
    if yaw is not None:
        psi0 = np.asarray(yaw[1], dtype=np.float64)
        has = np.isfinite(psi0)                                                  # (a missing heading was read as north)
        (psi,), k3 = _known((np.asarray(yaw[0], dtype=np.float64)[has], np.unwrap(psi0[has])), g)
        psi = np.where(_back(k3, n3) <= known, _back(psi, n3), np.nan)
        wind, wsd = _wind(vmid3, psi, (agl > 5.0) & (np.linalg.norm(f, axis=1) > 0.6 * G))
    knows = wsd < 1.5
    W = np.where(knows[:, None], wind, 0.0)
    air = vmid[:, :2] - W
    V = np.sqrt(np.sum(air ** 2, axis=1) + vmid[:, 2] ** 2)
    along = (np.sum(f[:, :2] * air, axis=1) + f[:, 2] * vmid[:, 2]) / np.maximum(V, 1e-6)
    across = np.sqrt(np.maximum(np.sum(f ** 2, axis=1) - along ** 2, 0.0))
    felt = np.linalg.norm(f, axis=1)
    unlifted = np.where(V > 5.0, across - 0.1 * np.abs(along), felt) < 0.35 * G   # (a hard push or drag, seen a little aslant, is no lift)
    loose = unlifted & (np.linalg.norm(acc, axis=1) > 0.35 * G)
    # how fast it comes down, and how fast it loses energy, for each metre through the air
    step = np.nan_to_num(np.linalg.norm(vmid3 - np.c_[W, np.zeros(N)], axis=1)) * DT
    way = np.cumsum(step)
    h = _back(alt, n3)
    lag = lambda s: int(round(s / DT))                                           # noqa: E731
    sinks = [(_lost(h, way, lag(s))) for s in (6, 12, 20, 30)]
    old, new = _lost(h, way, lag(STEADY / 2), lag(STEADY / 2)), _lost(h, way, lag(STEADY / 2))

    def energy(k: int) -> np.ndarray:
        a = _back(vmid3, k) - np.c_[W, np.zeros(N)]
        b = vmid3 - np.c_[W, np.zeros(N)]
        with np.errstate(invalid="ignore", divide="ignore"):
            return (_back(h, k) - h + (np.sum(a ** 2, axis=1) - np.sum(b ** 2, axis=1)) / (2 * G)) / np.maximum(way - _back(way, k), 1.0)
    loss, drop = energy(lag(20)), _lost(h, way, lag(20))                        # of energy, and of height alone
    calm = _over((np.abs(across / G - 1) > 0.25) | loose, lag(20)) < lag(4)
    # the drag it shows while nothing carries it: over its last 15 s
    rho = bl.density(np.nan_to_num(h))
    x, y = rho * V ** 3 / 2, -along * V
    free = loose & (along < 0.5) & np.isfinite(x) & (V > 5)
    k15 = lag(15)
    xx, xy, yy = (_over(np.where(free, q, 0.0), k15) for q in (x * x, x * y, y * y))
    nf = _over(free.astype(float), k15)
    with np.errstate(invalid="ignore", divide="ignore"):
        cd = np.where(xx > 0, xy / np.maximum(xx, 1e-9), 0.0)
        r2 = np.where(yy > 0, 1 - (yy - 2 * cd * xy + cd * cd * xx) / np.maximum(yy, 1e-9), 0.0)
        csd = np.sqrt(np.maximum(yy - cd * xy, 0) / np.maximum(nf - 1, 1) / np.maximum(xx, 1e-9) * 10)       # (ten in a row say one thing)
    drag = (nf >= lag(2)) & (r2 >= 0.5) & (cd > 1e-6) & (cd < 1)

    # ---- one pass forward: the state, and the glide ratio it goes on with
    state = np.full(N, STATES.index("unknown"), dtype=np.int8)
    how = np.zeros(N, dtype=np.int8)                                             # in HOW
    ratio = np.full((N, 3), np.nan)
    mosts = np.zeros(N)                                                          # the fastest steady loss of energy so far
    most, best, still, for_ = 0.0, 0.0, 0, 0                                     # (best: that of a stretch it came down in)
    falling: Optional[bool] = None
    shows: Optional[Tuple[float, float]] = None                                  # the drag seen in this fall, and how sure
    with np.errstate(invalid="ignore", divide="ignore"):
        dragging = np.where(x > 0, y / np.maximum(x, 1e-9), np.nan)              # what brakes it along its way, as a drag
    stood = np.zeros(N, dtype=bool)
    hovered, flew, low = wingless, False, 15.0 if floor.by == "terrain" else 3.0
    mean_v, seen = 0.0, 0
    shown: Optional[float] = None                                                # log of the ratio, eased over 4 s: no jump as a motor stops
    ease = 1 - math.exp(-DT / 4.0)
    sk = np.stack(sinks, axis=1)
    slope_now = np.nan_to_num(vend[:, 2])
    for j in range(N):
        stood[j] = hovered
        if not (np.isfinite(vend[j, 0]) and np.isfinite(agl[j]) and clear[j]):
            for_ = still = 0
            falling = None
            continue
        flew = flew or agl[j] > low                                              # (a car's height is off its terrain by a few metres)
        if not flew or agl[j] < 3.0 and abs(slope_now[j]) < 1.5 or agl[j] <= 0:
            state[j], shown, still, for_, falling = 0, None, 0, 0, None
            continue
        if falling is None:
            falling = bool(loose[j])
        # near its terminal speed it no longer gathers any: with no lift, and braked by the drag this fall has shown, it falls all the same
        goes = bool(loose[j]) or falling and shows is not None and bool(unlifted[j]) and slope_now[j] < 0 and 0.5 * shows[0] < dragging[j] < 2 * shows[0]
        for_ = for_ + 1 if goes != falling else 0
        if for_ >= 8:                                                            # 1.6 s of it: a push of the stick is not a fall
            falling, for_, shows = not falling, 0, None
        still = still + 1 if gs[j] < 2.0 and slope_now[j] > -3.0 and agl[j] > 5.0 and not falling else 0
        if still >= 15:
            hovered = stood[j] = True
        if falling:
            state[j], shown = 1, None
            if drag[j]:
                shows = float(cd[j]), float(csd[j])
            elif shows is not None and not loose[j]:
                drag[j], cd[j], csd[j] = True, shows[0], shows[1]
            how[j] = 6 if along[j] > 0.5 else 4 if drag[j] else 5
            continue
        if hovered:
            state[j] = 4
            continue
        if still:
            shown = None
            continue
        seen += 1
        mean_v += (V[j] - mean_v) / seen
        if calm[j] and 0 < loss[j] < 1 and V[j] < 1.3 * mean_v:                      # (no thrust would lose at least that)
            most = max(most, float(loss[j]))
            if drop[j] > 0.6 * loss[j]:
                best = max(best, float(loss[j]))
        mosts[j] = most
        lo, mid, hi = TYPICAL
        src = 3
        if most > 0:
            hi = min(hi, 1.2 / most)
            mid, lo = min(mid, 0.8 * hi), min(lo, 0.5 * hi)
        if best > 0.05:
            mid, src = 1 / best, 2
            lo, hi = 0.6 * mid, 1.3 * mid
        a, b = old[j], new[j]
        if b > 0.02 and a > 0.02 and abs(a - b) <= 0.3 * max(a, b) + 0.01 and slope_now[j] < -0.2:
            now = sk[j, 0] if sk[j, 0] > 0.02 else b                       # as long back as it did the same
            for q in sk[j, 1:]:
                if not (np.isfinite(q) and abs(q - now) <= 0.15 * now + 0.004):
                    break
                now = float(q)
            sd = max(0.1 * now, abs(a - b) / 2, abs(b - now))
            mid, src = 1 / now, 1
            lo, hi = 1 / (now + 1.65 * sd), 1 / max(now - 1.65 * sd, now / 2.5)
        shown = math.log(mid) if shown is None else shown + ease * (math.log(mid) - shown)
        eased = math.exp(shown)
        state[j], how[j] = 2 if src == 1 else 3, src
        ratio[j] = min(lo, eased), eased, max(hi, eased)

    # ---- the answer, at the moments asked for
    k = _moments(known, state, points)
    M = len(k)
    La, Lo, Al, st = lat[k], lon[k], alt[k], state[k]
    nan = lambda *s: np.full((M, *s), np.nan)                                     # noqa: E731
    out: Dict[str, Any] = {"t": known[k], "state": st, "how": how[k], "agl": agl[k], "load": across[k] / G, "ratio": ratio[k],
                           "wind": np.where((knows & ~stood)[k, None], wind[k], np.nan), "windSd": np.where((knows & ~stood)[k], wsd[k], np.nan)}
    point, band, reach, cross = nan(3), nan(4), nan(SECTORS), nan(3)
    up = np.flatnonzero((st != 0) & np.isfinite(vend[k, 0]) & np.isfinite(agl[k]))
    ve = vend[k].copy()
    if len(signals) >= 6:                                                        # recorded: better than the position's own rate
        on = [_at_or_before(s, known[k]) for s in signals[3:6]]
        rec = np.stack([on[0], on[1], -on[2]], axis=1)
        ve = np.where(np.isfinite(rec), rec, ve)
    S = {"t": known[k][up], "lat": La[up], "lon": Lo[up], "alt": Al[up], "vn": ve[up, 0], "ve": ve[up, 1], "vd": -ve[up, 2]}
    dz = 2.0 if floor.by != "terrain" else 60.0 if floor.coarse else 12.0        # m: how wrong the ground's height may be
    c = np.where(drag[k] & (st == 1), cd[k], 0.0)
    if len(up):
        bc = lambda q: np.where(q > 0, 1 / np.maximum(q, 1e-9), 0.0)              # noqa: E731
        ended = bl.impacts(S, floor, bc(c[up]))
        cross[up] = np.stack([ended["lat"], ended["lon"], ended["alt"]], axis=1)
        fall = np.flatnonzero(st[up] == 1)
        if len(fall):
            Sf = {q: v[fall] for q, v in S.items()}
            m = up[fall]
            point[m] = cross[m]
            spread = np.maximum(0.25 * c[m], 2 * csd[k][m])
            none_ = c[m] <= 0
            near = bl.impacts(Sf, floor, bc(np.where(none_, 1 / 200.0, c[m] + spread)))
            far = bl.impacts(Sf, floor, bc(np.where(none_, 0.0, np.maximum(c[m] - spread, 0.0))))
            gone = ended["fall"][fall]
            loose_v = 1.0 + 0.02 * np.linalg.norm(ve[m], axis=1)                  # m/s: what the velocity may be wrong by
            tall = dz * ended["dist"][fall] / np.maximum(2 * agl[k][m], 1.0)          # what the ground's height may be wrong by
            band[m] = np.stack([np.maximum(near["dist"] - loose_v * gone - tall, 0), far["dist"] + loose_v * gone + tall,
                                np.degrees(np.arctan2(ve[m, 1], ve[m, 0])) % 360,
                                np.minimum(180, 2 + np.degrees(np.arctan2(loose_v * gone, np.maximum(ended["dist"][fall], 1.0))))], axis=1)
    fly = np.flatnonzero((st == 2) | (st == 3))
    if len(fly):
        q = k[fly]
        a2 = vend[q, :2] - W[q]
        A2 = np.maximum(np.hypot(a2[:, 0], a2[:, 1]), 1e-6)
        head = a2 / A2[:, None]
        Vq = np.maximum(np.hypot(A2, vend[q, 2]), 5.0)
        brake = (_back(np.hypot(vmid3[:, 0], vmid3[:, 1]), lag(STEADY)) - np.hypot(vmid3[:, 0], vmid3[:, 1]))[q] / STEADY       # m/s2: how it slows down
        turn = np.degrees(np.abs(vend[q, 0] * acc[q, 1] - vend[q, 1] * acc[q, 0]) / np.maximum(gs[q] ** 2, 9.0))       # deg/s
        ways = []
        for i in (1, 0, 2):
            R = ratio[q, i]
            u = head * np.sqrt(np.maximum(R ** 2 - 1, 0.0))[:, None] + W[q] * (R / Vq)[:, None]
            lost, ground = _down(La[fly], Lo[fly], Al[fly], u[:, 0], u[:, 1], floor)
            ways.append((u * lost[:, None], lost * R / Vq, ground))
        (o, last, ground), (n_, _, _), (f_, _, _) = ways
        pl, po = _place(La[fly], Lo[fly], o[:, 0], o[:, 1])
        point[fly] = np.stack([pl, po, ground], axis=1)
        brake = np.where(brake > 0.15, brake, 1e-9)                               # one that slows down all the time may stop short
        till = np.minimum(last, gs[q] / brake)
        short = np.minimum(np.hypot(*n_.T), gs[q] * till - brake * till ** 2 / 2)
        round_ = (turn > 3.0) & (turn * last > 360.0)                             # it circles: kept up, it comes down near here, on any side
        short = np.where(round_, 0.0, short)
        band[fly] = np.stack([np.maximum(short - 5.0 - dz * ratio[q, 0], 0.0), np.hypot(*f_.T) + 5.0 + dz * ratio[q, 2],
                              np.degrees(np.arctan2(o[:, 1], o[:, 0])) % 360, np.where(round_, 180.0, np.minimum(180.0, 5 + 5 * turn + 0.5 * last))], axis=1)
        # the area: the best glide there may be in it, any way it turns, and part of its speed turned into height
        far_r = np.maximum(ratio[q, 2], np.where(how[q] == 1, np.minimum(TYPICAL[2], 1.3 / np.maximum(mosts[q], 1e-3)), 0.0))
        brg = np.radians(np.arange(SECTORS) * 360.0 / SECTORS)
        dn, de = np.cos(brg), np.sin(brg)
        wa = W[q, 0:1] * dn + W[q, 1:2] * de
        wx = -W[q, 0:1] * de + W[q, 1:2] * dn
        kk = np.maximum(wa + np.sqrt(np.maximum(Vq[:, None] ** 2 - wx ** 2, 0.0)), 0.0) / Vq[:, None] * far_r[:, None]
        z = Al[fly] + 0.5 * Vq ** 2 / (2 * G)
        rep = lambda v: np.repeat(v, SECTORS)                                     # noqa: E731
        u = (kk * dn).ravel(), (kk * de).ravel()
        lost, _ = _down(rep(La[fly]), rep(Lo[fly]), rep(z), u[0], u[1], floor)
        reach[fly] = (kk.ravel() * lost).reshape(-1, SECTORS)
    out.update(point=point, band=band, reach=reach, cross=cross)
    if landing is not None:
        t1, la1, lo1 = landing
        off = np.hypot(np.radians(point[:, 0] - la1), np.radians(point[:, 1] - lo1) * math.cos(math.radians(la1))) * bl.R_EARTH
        out["off"] = np.where(out["t"] < t1, off, np.nan)
        out["inBand"], out["inReach"] = _inside(La, Lo, band, reach, la1, lo1)
    return out


def _inside(lat: np.ndarray, lon: np.ndarray, band: np.ndarray, reach: np.ndarray, la1: float, lo1: float) -> Tuple[np.ndarray, np.ndarray]:
    """whether a place is inside each moment's band and inside its area"""
    n, e = np.radians(la1 - lat) * bl.R_EARTH, np.radians(lo1 - lon) * bl.R_EARTH * np.cos(np.radians(lat))
    d, b = np.hypot(n, e), np.degrees(np.arctan2(e, n)) % 360
    with np.errstate(invalid="ignore"):
        side = np.abs((b - band[:, 2] + 180) % 360 - 180)
        i = b / (360.0 / SECTORS)
        a = np.floor(i).astype(int) % SECTORS
        r = np.arange(len(lat))
        edge = reach[r, a] + (i - np.floor(i)) * (reach[r, (a + 1) % SECTORS] - reach[r, a])
        return (np.where(np.isfinite(band[:, 1]), (d >= band[:, 0]) & (d <= band[:, 1]) & (side <= band[:, 3]), np.nan),
                np.where(np.isfinite(edge), d <= edge, np.nan))
