"""When a rise began, asked of its samples alone: the functions on arrays that svcore/jumps.py reads the band [surely not before, surely by then] of a beginning from.

A signal that stood exactly still (`_still`), one that is left at once (`_kink`); the whole of the rise as one of a few forms (`_forms`), else its first samples beside its own
course before them (`_begins`); and what has no moment at which it began, which could have begun as far back as it goes unseen (`_crept`, `_grew`, `_turned`, `_stood`)."""
from typing import List, Optional, Tuple

import numpy as np

FEW = 8                 # samples before a jump under which what is usual is not known
STILL = 8                # samples of one value in a row: it stood still, and when it first moved is known to the sample
# how a rise may begin: at once, as a line, softly, or fast and then slower (a lag of its time, a third of it)
_soft = lambda u: u * u * (3 - 2 * u)                                      # noqa: E731
SHAPES = (lambda x, _s: (x > 0).astype(float), lambda x, _s: x, lambda x, _s: x * x, lambda x, _s: x ** 3, lambda x, s: 1 - np.exp(-x / s), lambda x, s: 1 - np.exp(-3 * x / s),
          *((lambda x, s, c=c: _soft(np.minimum(c * x / s, 1))) for c in (.3, .45, .7, 1, 1.6)))
COURSE = 12.0           # times the noise a steadier course must leave before another is believed
NEAR_BASE = 24          # samples before it that say what it did by itself
SURE_BEGIN = 16.0       # a beginning is ruled out when it fits worse by this
KEPT = 1.5              # bands so many times the narrowest have a say
PAIRS = ((1, 2), (2, 3))
NEED = 4.5              # standard errors off its level: by now it surely has begun


def digit_of(y: np.ndarray) -> float:
    """The last digit these values are written to (1, 0.1, 0.01 ...); 0: they have no such step."""
    top = float(np.max(np.abs(y))) if len(y) else 0.0
    for q in (1.0, .1, .01, .001, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8):
        if q < 1e-9 * top:
            break
        z = y / q
        if np.max(np.abs(z - np.round(z))) < 1e-4 + 1e-12 * top / q:
            return q
    return 0.0


PARTS = (.5, .25, .2, .125, .0625)


def least_step(y: np.ndarray) -> float:
    """The least step these values are written in: their last digit, or a half, a quarter ... of one, as a sensor's scale is often made; 0: none."""
    q = digit_of(y)
    for part in (p * d for d in (1.0, .1, .01) for p in PARTS) if 0 < q < .5 else ():
        if part > 1.01 * q and np.max(np.abs(y / part - np.round(y / part))) < 1e-4:
            return float(part)
    return q


def _rough(y: np.ndarray, else_: float = 0.0) -> float:
    """The noise of each of these samples beside its neighbours: a course, however fast, is none."""
    return float(np.median(np.abs(np.diff(y, 2)))) * 1.4826 / np.sqrt(6) if len(y) > FEW else else_


def _still(t: np.ndarray, y: np.ndarray, a: int, b: int, size: float, noise: float) -> Optional[Tuple[int, float, float]]:
    """(the first sample that moved, seconds before it that a last digit may hide, seconds after it by which it surely had: one digit may turn by itself) of a signal that stood exactly still before its rise, looked for in the samples a .. b."""
    v = y[a:b + 1]
    moved = np.flatnonzero(np.abs(v[1:] - v[:-1]) > 1e-7 * abs(size)) + 1    # (the dust of a computation, 1e-16, is no movement)
    if not len(moved):
        return None
    run = np.diff(np.concatenate([[0], moved]))
    ok = np.flatnonzero(run >= STILL)
    if not len(ok):
        return None
    d = int(moved[ok[-1]]) + a                                            # the last time it stood: from here on it never did again
    was = float(y[d - 1])
    q = digit_of(y[max(0, d - STILL):min(len(y), b + 2)])
    if q and noise > .2 * q:
        return None                                                       # a noise rounded away for a while: its last digit turns by itself
    if q and abs(y[d] - was) < 1.5 * q and abs(size) > 3 * q:
        # the first digit to turn: it may have been on its way as long before as it takes to the next one. And a climb of digits, each held for long, began at the first
        for k in range(len(ok) - 2, -1, -1):
            e = int(moved[ok[k]]) + a
            if (y[e] - y[e - 1]) * size <= 0 or abs(y[e] - y[e - 1]) >= 1.5 * q or abs(y[e] - y[d - 1]) > .5 * q:
                break
            d, was = e, float(y[e - 1])
        far = np.flatnonzero(np.abs(y[d:b + 2] - was) > 1.5 * q)
        hidden = float(t[min(len(t) - 1, d + int(far[0]))] - t[d]) if len(far) else float(t[min(len(t) - 1, b)] - t[d])
        # and a beginning that is soft stays under the first digit for longer than that: one by the fourth power for 1 / (10 ** .25 - 1) of what it then takes to ten of them
        ten = np.flatnonzero(np.abs(y[d:b + 2] - was) > 9.5 * q)
        before = 1.3 * float(t[min(len(t) - 1, d + int(ten[0]))] - t[d]) if len(ten) and abs(size) > 30 * q else 0.0
        return d, max(hidden, before), hidden if not len(far) or far[0] > 1 or abs(y[min(len(y) - 1, d + 1)] - was) > 20 * q else 0.0
    return d, 0.0, 0.0


def _course(x: np.ndarray, y: np.ndarray, s2: float) -> int:
    """What these samples do by themselves: 0 they stand, 1 a steady course, 2 - 3 one that bends (a signal still settling, a slow wave): the least that explains them."""
    left = []
    for q in range(4):
        if len(x) < 2 * (q + 2):
            break
        c = np.polynomial.polynomial.polyfit(x, y, q)
        left.append(float(np.sum((y - np.polynomial.polynomial.polyval(x, c)) ** 2)))
    out = 0
    for q in range(1, len(left)):
        if left[out] - left[q] > COURSE * (q - out) * max(s2, left[q] / max(1, len(x) - q - 1)):
            out = q
    return out


def _before(tt: np.ndarray, z: np.ndarray, nb: int, sd: float, fine: float, wander: float, strict: bool) -> Tuple[int, int, int, int]:
    """Of the nb samples before a rise: (the last of those its own course is read from, for how many samples back it is that course, its order, by which sample it has surely been left).
    fine: its own noise; sd: no less than what is too little of the move to be its beginning.
    strict: its course is only as long as it holds to its own noise."""
    # its own course, from the samples just before (not the very last, where it may be on its way already): as many as one course explains
    unit = max(float(tt[-1] - tt[0]), 1e-300)
    early = nb - min(nb // 3, max(NEAR_BASE // 2, (len(z) - nb) // 2))
    n = min(early, 4 * NEAR_BASE)
    hold = .1 * sd + fine if strict else sd
    while True:
        b = early - n
        xb = (tt[b:early] - tt[early - 1]) / unit
        q = _course(xb, z[b:early], fine * fine)                         # (however little it drifts beside the move: many samples of it are no noise)
        V = np.vander(xb, q + 1, increasing=True)
        G = np.linalg.pinv(V.T @ V)
        c = G @ (V.T @ z[b:early])
        left = float(np.mean((z[b:early] - V @ c) ** 2)) * n / max(1, n - q - 1)
        if n <= FEW or left <= hold * hold * (1 + 3 * np.sqrt(2 / n)):
            break
        n = max(FEW, n * 2 // 3)
    own = n + nb - early if q else len(z)                          # so many samples back it is that course
    # by when it has surely begun: the mean of its last m samples is off that course, by more than is known of it, and stays so
    xs = (tt - tt[early - 1]) / unit
    V = np.vander(xs, q + 1, increasing=True)
    off = z - V @ c
    unsure = np.einsum("ij,jk,ik->i", V, G, V)
    s_ = np.concatenate([[0.0], np.cumsum(off)])
    by, m = len(z) - 1, 1
    while m <= max(1, len(z) // 2):
        mean = (s_[m:] - s_[:-m]) / m
        low = np.flatnonzero(mean <= NEED * sd * np.sqrt(wander * (1 / m + unsure[m - 1:])))
        by = min(by, int(low[-1]) + m if len(low) else m - 1)              # the sample after the last time it was not
        m *= 2
    return early, own, q, by


def _tried(x: np.ndarray, span: float, Q: np.ndarray, v0: np.ndarray) -> np.ndarray:
    """The squared error of each shape from each start (x: the time since that start, a row each), its own course (Q) taken out."""
    total = float(v0 @ v0)
    err = np.empty((len(SHAPES) + len(PAIRS), len(x)))
    for h, (one, two) in enumerate(PAIRS):                            # a beginning that bends as it goes: two powers at once, the first of them its way
        g1, g2 = (x / span) ** one, (x / span) ** two
        g1, g2 = g1 - (g1 @ Q) @ Q.T, g2 - (g2 @ Q) @ Q.T
        s11, s12, s22, r1, r2 = (g1 * g1).sum(1), (g1 * g2).sum(1), (g2 * g2).sum(1), g1 @ v0, g2 @ v0
        det = s11 * s22 - s12 * s12
        with np.errstate(all="ignore"):
            c1, c2 = (s22 * r1 - s12 * r2) / det, (s11 * r2 - s12 * r1) / det
            err[len(SHAPES) + h] = np.where((det > 1e-9 * s11 * s22) & (c1 > 0), total - c1 * r1 - c2 * r2, np.inf)
    for h, shape in enumerate(SHAPES):
        w = shape(x, span)
        wm = w - (w @ Q) @ Q.T
        ww, wv = (wm * wm).sum(1), wm @ v0
        with np.errstate(all="ignore"):
            err[h] = np.where((ww > 1e-9 * (w * w).sum(1)) & (wv > 0), total - wv * wv / ww, np.inf)
    return err


def _begins_by(strict: bool, t: np.ndarray, y: np.ndarray, a: int, i0: int, i1: int, end: int, size: float, noise: float, wander: float) -> Optional[Tuple[float, float, float]]:
    """When a slow rise began, from the samples near its beginning alone: (the likeliest, surely not before, surely by then). Before it a level, a steady course or one that
    bends, whichever its samples show (`_course`); after it a step, a line or a bend (a start that is soft at first): every moment that one of the shapes fits about as well
    stays in the band. What follows is taken in only as far as one of them still fits. a: the first sample of its own; i0 .. i1: where the line through all of it says; end: where the rise does."""
    base = y[a:i0]
    if len(base) < FEW:
        return None
    sd = float(np.median(np.abs(np.diff(base)))) * 1.4826 / np.sqrt(2) if len(base) > 2 * FEW else noise
    digit = digit_of(y[a:end + 1])
    fine = max(.7 * noise, digit * .3, 1e-7 * abs(size)) if sd < .002 * abs(size) else sd
    sd = max(sd, .7 * noise, digit * .3, .002 * abs(size))                # (a thousandth of it is not its beginning)
    if digit > .3 * sd:                                                   # (whole numbers: half of their steps are 0, and the middle one of them is a whole number too)
        sd = max(sd, float(np.std(base)))
        fine = max(fine, digit * .3)
    tt = t[a:end + 1]
    z = (y[a:end + 1] - float(np.median(base))) * (1.0 if size > 0 else -1.0)
    early, own, q, by = _before(tt, z, len(base), sd, fine, wander, strict)
    bands: List[Tuple[float, float, float]] = []
    for q in range(q, 4):                                                 # (a course that its own first part did not show)
        n0, after = max(1, min(by, len(z) - 1)), 2
        while True:
            e, b = min(len(z), n0 + after), max(0, n0 - max(min(max(3 * after, NEAR_BASE), own), n0 - early + FEW))
            u, v, k = tt[b:e], z[b:e], 1
            if len(v) > 240:                                                  # as means of k samples each: where it began is then known to k of them
                k = len(v) // 120
                r = len(v) // k * k
                u, v = u[-r:].reshape(-1, k).mean(1), v[-r:].reshape(-1, k).mean(1)
            s2 = sd * sd / k * (wander if k > 1 else 1.0)
            tau = u[:-1] if len(u) < 90 else np.linspace(u[0], u[-2], 90)
            cell = float(tau[1] - tau[0]) if len(u) >= 90 else 0.0
            x = np.maximum(u[None, :] - tau[:, None], 0.0)
            span = max(float(u[-1] - tt[max(0, n0 - 1)]), float(u[1] - u[0]))
            Q = np.linalg.qr(np.vander((u - u[0]) / max(float(u[-1] - u[0]), 1e-300), q + 1, increasing=True))[0]
            v0 = v - Q @ (Q.T @ v)
            err = _tried(x, span, Q, v0)
            least, free = float(err.min()), max(1, len(v) - 3 - q)
            if not np.isfinite(least) or least > s2 * (free + 2 * np.sqrt(2 * free) + 3):
                if bands or e == len(z):
                    break
            elif float(v0 @ v0) <= least + SURE_BEGIN * max(s2, least / free) * wander:
                if e == len(z):                                           # (as well with no beginning at all: nothing of it is to be seen yet)
                    break
            else:
                each = err.min(0)
                which = np.flatnonzero(each <= least + SURE_BEGIN * max(s2, least / free) * wander)
                last = float(tau[which[-1]]) + cell
                hi = float(tt[min(len(tt) - 1, int(np.searchsorted(tt, last, "right")) + (k - 1))])
                if not q:                                                 # (by then it surely had: and not after that, whatever a line says)
                    hi = min(hi, float(tt[by]))
                lo = min(float(tau[which[0]]) - cell - (k - 1) * float(tt[1] - tt[0]), float(tt[max(0, int(np.searchsorted(tt, hi)) - 1)]))
                if which[0] == 0 and b == 0:
                    lo = float(tt[0])
                best = float(tau[int(np.argmin(each))])
                bands.append((min(max(best, lo), hi), lo, hi))
                if e == len(z):
                    break
            after = max(after + 1, after * 3 // 2)
        if bands:
            break
    if not bands:
        return None
    # the more samples, the narrower - and the more a wrong shape can lead astray: all that are about as narrow have a say
    wide = [h - lo for _b, lo, h in bands]
    best_ = int(np.argmin(wide))
    kept = [x for x, w in zip(bands, wide) if w <= KEPT * wide[best_]]
    return bands[best_][0], min(x[1] for x in kept), max(x[2] for x in kept)


def _kink(y: np.ndarray, a: int, b: int, size: float, noise: float) -> Optional[int]:
    """The first sample of a move that sets off at once, out of a course that was slow beside it: a signal that still settles, or creeps, and then is moved. None: it has no such."""
    d = np.diff(y[a:b + 1]) * (1.0 if size > 0 else -1.0)
    if len(d) < 6:
        return None
    top = float(d.max())
    if 50 * noise > top:
        return None                                                       # (a soft start of a few samples looks the same in a noise)
    for q in np.flatnonzero(d > .3 * top):
        before = np.abs(d[max(0, q - 5):q])
        if len(before) >= 4 and before.max() <= min(.1 * top + 3 * noise, d[q] / 3):
            return a + int(q) + 1
        return None
    return None


def _begins(t: np.ndarray, *about) -> Optional[Tuple[float, float, float]]:
    """The same with its own course read over as long as it about holds, and only as long as it holds to its noise: how far back a course is believed is a choice, and where the
    two do not agree neither rules the other's moments out."""
    got = [x for x in (_begins_by(strict, t, *about) for strict in (True, False)) if x]
    return (got[0][0], min(x[1] for x in got), max(x[2] for x in got)) if got else None


FORMS = (lambda u: u, lambda u: u * u, lambda u: u ** 3, _soft)              # a whole rise, from 0 to 1: a line, two that begin softly, one that also ends so
SHOWN = (None, (5.0, 5), (7.0, 7), (5 / 9, 5), None, (5 / 81, 5))      # a power p of the time adds up to r by the (2p + 1) r, to the 1 / (2p + 1): of each form (factor, root)
SURE_FORM = 11.0        # a start is ruled out when its form fits worse by this; in a noise over HIDES by the next, for there its soft foot is not asked for
SURE_LOUD = 8.0
LIKE = .07              # of a rise: so much its form may be off by, and in seconds no more than a quarter of the shortest time looked back
LIKE_MOST = .25
HIDES = .035            # noise over this share of the rise hides its soft foot: that much of it is not asked for


def _forms(t: np.ndarray, y: np.ndarray, start: float, end: float, size: float, own: float, wander: float) -> Optional[Tuple[float, float, float]]:
    """When a rise began, asked of the whole of it: every start, with every end, of each of these forms that the samples do not rule out. (the likeliest, surely not
    before, surely by then); None: none of them is what it did, to its noise."""
    n, k = len(t), max(1, len(t) // 120)
    x, v = t, y
    if k > 1:                                                             # as means of k samples each
        r = n // k * k
        x, v = t[n - r:].reshape(-1, k).mean(1), y[n - r:].reshape(-1, k).mean(1)
    step, line = float(np.median(np.diff(x))), end - start
    s2 = own / k * (wander if k > 1 else 1.0)
    a = np.linspace(max(float(x[0]), start - 1.3 * line - step), min(float(x[-2]), start + .7 * line + step), 48)
    b = np.linspace(max(float(x[1]), start + .2 * line), min(float(x[-1]), end + .9 * line + 2 * step), 32)
    A, B = (z.ravel() for z in np.meshgrid(a, b, indexing="ij"))
    ok = B - A > .25 * step
    A, B = A[ok], B[ok]
    u = np.clip((x[None, :] - A[:, None]) / (B - A)[:, None], 0, 1)
    v0 = v - v.mean()
    total = float(v0 @ v0)
    err = np.empty((len(FORMS) + 2, len(A)))
    on = np.maximum(x[None, :] - A[:, None], 0) / (B - A)[:, None]
    for h in range(len(FORMS) + 2):
        w = FORMS[h](u) if h < len(FORMS) else 1 - np.exp(-3 * on) if h == len(FORMS) else 1 - np.exp(-3 * on) * (np.cos(3 * on) + np.sin(3 * on))
        ww, wv = (w * w).sum(1) - w.sum(1) ** 2 / len(x), w @ v0
        with np.errstate(all="ignore"):
            err[h] = np.where(ww > 1e-9, total - wv * wv / ww, np.inf)
    least, free = float(err.min()), max(1, len(x) - 5)
    if not np.isfinite(least) or least > s2 * (free + 3 * np.sqrt(2 * free) + 3):
        return None
    each, unit = err.min(0), max(s2, least / free) * wander
    loud = own > (HIDES * size) ** 2
    ok = err <= least + (SURE_LOUD if loud else SURE_FORM) * unit
    # of a soft start in a noise that large only what stands out of it is asked for: from where all its samples so far begin to say as much as one noise does
    hid = .35 * max(0.0, own / max(size * size, 1e-300) - HIDES ** 2)
    shown = [0.0 if c is None else np.minimum((c[0] * hid * (float(np.median(np.diff(t))) / (B - A))) ** (1 / c[1]), .6) for c in SHOWN]
    may = np.concatenate([(A + (B - A) * shown[h])[ok[h]] for h in range(len(SHOWN))])
    cell = float(a[1] - a[0]) / 2
    lo, hi = float(may.min()) - cell, float(may.max()) + cell
    hi = float(t[min(n - 1, int(np.searchsorted(t, hi, "right")) + k - 1)])
    best = float(A[int(np.argmin(each))])
    return min(max(best, lo), hi), lo, hi


BETTER = 2.0            # a growth must fit better by so many of its noises than every rise with a beginning: in a few samples the two are told apart by the dice
UNSEEN = .0002          # of a growth: under this share of it nobody can say that it had not begun
FOURTH = 1 / (4 ** .25 - 1)     # a start by the fourth power was so many times as long ago at one unit as it then takes to four of them


def _crept(t: np.ndarray, y: np.ndarray, a: int, i: int, size: float, noise: float) -> Optional[float]:
    """A rise whose samples before sample i were on their way to it already, faster and faster: it has no moment at which it began, and could have begun as far back as
    it goes unseen - that moment. None: before it they stood, or held a steady course, or settled."""
    v = y[a:max(a, i + 1)] * (1.0 if size > 0 else -1.0)
    if len(v) < 4:
        return None
    unit = max(noise, .3 * digit_of(y[a:i + 1]), 1e-7 * abs(size))
    m = 1
    while len(v) >= 4 * m:
        # the means of m samples each, the last one at i
        k = len(v) // m
        s = v[len(v) - k * m:].reshape(k, m).mean(1)
        g, hair = np.diff(s), 4 * unit * np.sqrt(2 / m)
        if len(g) >= 2 and g[-2] > hair and g[-1] - g[-2] > max(hair * np.sqrt(3), .15 * g[-2]):
            still = np.flatnonzero(g <= .625 * hair)
            first = int(still[-1]) + 1 if len(still) else 0                # the last of these means that was not on its way
            if k - 1 - first >= 3:
                up, u = s[first:] - s[first], hair
                t_ = t[a + len(v) - k * m:i + 1].reshape(k, m).mean(1)[first:]
                one, four = (int(np.argmax(up > x * u)) for x in (1, 4))
                back = FOURTH * float(t_[four] - t_[one]) if up[-1] > 4 * u else 0.0
                return float(min(t_[0], t_[one] - back))
        m *= 2
    return None


def _turned(t: np.ndarray, y: np.ndarray, left: int, i: int, size: float, noise: float) -> Optional[float]:
    """A rise that follows upon a fall, with no stand between them: it began where the fall ended, as early as the noise lets that be. None: it fell not, or stood in between."""
    v = y[left:max(left, i + 1)] * (1.0 if size > 0 else -1.0)
    m = 3 if noise > 1e-7 * abs(size) else 1
    if len(v) < m + 2:
        return None
    s = np.convolve(v, np.ones(m) / m, "valid")
    e, hair = int(np.argmin(s)), 3 * noise / np.sqrt(m)
    falls = np.flatnonzero(s[:e] > s[e] + max(hair, 1e-7 * abs(size)))
    if not len(falls) or s[:e].max() - s[e] < 2 * hair or i - left - int(falls[-1]) > FEW + m:
        return None
    return float(t[left + int(falls[-1]) + 1])


def _grew(t: np.ndarray, y: np.ndarray, start: float, end: float, size: float, own: float, well: bool = False) -> Optional[float]:
    """The same asked of the rise itself, where noise hides what came before it: a growth (a logistic, whose beginning is an exponential) tells it better than any rise that
    has a beginning. The moment at which `UNSEEN` of it was behind. well: and it is a growth, to its noise."""
    n = int(np.searchsorted(t, start + .75 * (end - start), "right"))
    x, v = t[:n], y[:n] * (1.0 if size > 0 else -1.0)
    k = max(1, n // 120)
    if k > 1:
        r = n // k * k
        x, v = x[n - r:].reshape(-1, k).mean(1), v[n - r:].reshape(-1, k).mean(1)
    if len(x) < 8:
        return None
    line, v0 = max(end - start, float(x[1] - x[0])), v - v.mean()
    total = float(v0 @ v0)

    def best(w: np.ndarray) -> Tuple[float, int, np.ndarray]:
        ww, wv = (w * w).sum(1) - w.sum(1) ** 2 / len(x), w @ v0
        with np.errstate(all="ignore"):
            high = np.where((ww > 1e-12) & (wv > 0), wv / ww, 0.0)
        err = total - high * wv
        q = int(np.argmin(err))
        return float(err[q]), q, high
    a = np.linspace(start - 1.3 * line, start + .6 * line, 60)
    on = np.maximum(x[None, :] - a[:, None], 0) / line
    starts = min(best(on ** p)[0] for p in (1, 2, 3))
    A, R = (z.ravel() for z in np.meshgrid(a, line * np.linspace(.6, 3, 16), indexing="ij"))
    starts = min(starts, best(_soft(np.clip((x[None, :] - A[:, None]) / R[:, None], 0, 1)))[0])
    C, tau = (z.ravel() for z in np.meshgrid(np.linspace(start + .2 * line, end + line, 24), line * np.geomspace(.06, .8, 24), indexing="ij"))
    w = 1 / (1 + np.exp(np.clip(-(x[None, :] - C[:, None]) / tau[:, None], -500, 500)))
    grown, q, high = best(w)
    free = max(1, len(x) - 4)
    if starts - grown < BETTER * own / k or well and grown > own / k * (free + 3 * np.sqrt(2 * free) + 3):
        return None
    return float(C[q] - tau[q] * np.log(max(1.5, high[q] / (UNSEEN * abs(size)))))


def _stood(t: np.ndarray, y: np.ndarray, near: int, early: float) -> float:
    """No growth goes on where a signal stands exactly still, whatever is fitted to it: the end of the last long stand before sample `near`, and what its last digit may hide of a soft
    beginning (as in `_still`); `early` when it has no such stand."""
    a = int(np.searchsorted(t, early))
    turns = np.flatnonzero(np.diff(y[a:near + 1])) + a + 1
    runs = np.diff(np.concatenate([[a], turns]))
    long = np.flatnonzero(runs >= 3 * STILL)
    if not len(long):
        return early
    e = int(turns[long[-1]])
    q = digit_of(y[max(0, e - STILL):min(len(y), near + STILL)])
    ten = np.flatnonzero(np.abs(y[e:] - y[e - 1]) > 9.5 * q)
    return float(t[e - 1]) - (1.3 * float(t[e + int(ten[0])] - t[e]) if len(ten) else 0.0)
