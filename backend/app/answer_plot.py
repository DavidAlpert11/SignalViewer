"""The answer on the signal in the report's pictures (PDF, Word, slides): the marks app/on_the_line.py decided, drawn by matplotlib.
`place` is the page's rule (frontend/src/answerPlaces.ts) in Python - where each mark and word goes, on no line and no other word; both are
held to the same cases (tests/data/answer_places.json). The report's page runs the page's own files (report_assets/answer.js)."""
import math
import re
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

BIG, SMALL, GAP = 14, 12, 7
Column = Optional[Tuple[float, float]]
Rect = Dict[str, float]

COLOR = {"light": {"bad": "#b9343e", "ok": "#1a7a43", "ink": "#1f2a36"}, "dark": {"bad": "#ef6b73", "ok": "#4cc38a", "ink": "#d9e1ea"}}


class Geom:
    """Where the plot is and how the check's values become places (y down). lines: what each line covers, by columns."""

    def __init__(self, box: Rect, x: Callable[[float], float], y: Callable[[float], float], d: float, measure: Callable[[str, bool], float],
                 lines: Sequence[Sequence[Column]], step: float):
        self.box, self.x, self.y, self.d, self.measure, self.lines, self.step = box, x, y, d, measure, lines, step


def columns(points: Sequence[Optional[Tuple[float, float]]], left: float, width: float, step: float) -> List[Column]:
    """What a line covers, by columns of `step`: every sample of it, and the way from each to the next (None: it breaks)."""
    out: List[Column] = [None] * math.ceil(width / step)

    def add(k: int, a: float, b: float) -> None:
        if 0 <= k < len(out):
            c, lo, hi = out[k], min(a, b), max(a, b)
            out[k] = (min(c[0], lo), max(c[1], hi)) if c else (lo, hi)
    last: Optional[Tuple[float, float]] = None
    for p in points:
        if p is not None:
            x, y = p
            k1 = math.floor((x - left) / step)
            if last is not None:
                px, py = last
                k0 = math.floor((px - left) / step)

                def at(c: int, px=px, py=py, x=x, y=y) -> float:
                    return y if x == px else py + (y - py) * (max(px, min(x, left + c * step)) - px) / (x - px)
                for k in range(max(0, k0), min(len(out) - 1, k1) + 1):
                    add(k, py if k == k0 else at(k), y if k == k1 else at(k + 1))
            else:
                add(k1, y, y)
        last = p
    return out


def _rect(x: float, y: float, w: float, h: float) -> Rect:
    return {"x": x, "y": y, "w": w, "h": h}


def _meets(a: Rect, b: Rect) -> bool:
    return a["x"] < b["x"] + b["w"] and a["x"] + a["w"] > b["x"] and a["y"] < b["y"] + b["h"] and a["y"] + a["h"] > b["y"]


def covers(g: Geom, r: Rect) -> int:
    """How much of the lines a rectangle would cover, in columns."""
    n = 0
    for cols in g.lines:
        k = max(0, math.floor((r["x"] - g.box["left"]) / g.step))
        while k < len(cols) and g.box["left"] + k * g.step < r["x"] + r["w"]:
            c = cols[k]
            if c and c[0] <= r["y"] + r["h"] and c[1] >= r["y"]:
                n += 1
            k += 1
    return n


Spots = List[Tuple[float, float]]


class _Placing:
    """One picture being placed: the shapes and the words so far, and what each new one keeps clear of."""

    def __init__(self, marks: Sequence[Dict[str, Any]], g: Geom):
        self.g, self.d, self.G = g, g.d, GAP * g.d
        b = g.box
        self.left, self.top, self.right, self.bottom = b["left"], b["top"], b["left"] + b["width"], b["top"] + b["height"]
        self.shapes: List[dict] = []
        self.labels: List[dict] = []
        self.parts = [{**p, "of": m["kind"], "ok": bool(m["ok"])} for m in marks for p in m["parts"]]

    def cx(self, t: float) -> float:
        return _clamp(self.g.x(t), self.left, self.right)

    def cy(self, y: float) -> float:
        return _clamp(y, self.top, self.bottom)

    def seen(self, y: float) -> bool:
        return self.top <= y <= self.bottom

    def shown(self, spans: Sequence[Sequence[float]]) -> List[Tuple[float, float]]:
        """The stretches [from, to] that are in the plot."""
        return [(self.cx(a), self.cx(b)) for a, b in spans if self.g.x(b) >= self.left and self.g.x(a) <= self.right]

    def of(self, kind: str) -> List[dict]:
        return [p for p in self.parts if p["type"] == kind]

    def first(self, kind: str) -> Optional[dict]:
        return next((s for s in self.shapes if s["type"] == kind), None)

    def on_mark(self, r: Rect) -> bool:
        """A word standing on a mark's own line is not read."""
        d = self.d
        for s in self.shapes:
            if s["type"] in ("level", "span") and _meets(r, _rect(s["x0"], s["y"] - d, s["x1"] - s["x0"], 2 * d)):
                return True
            if s["type"] == "span" and _meets(r, _rect(s["x1"] - d, min(s["y"], s["drop"]), 2 * d, abs(s["y"] - s["drop"]))):
                return True
            if s["type"] == "peak" and _meets(r, _rect(s["x"] - d, min(s["y0"], s["y1"]), 2 * d, abs(s["y0"] - s["y1"]))):
                return True
        return False

    def cost(self, r: Rect) -> float:
        inside = r["x"] >= self.left and r["x"] + r["w"] <= self.right and r["y"] >= self.top and r["y"] + r["h"] <= self.bottom
        return covers(self.g, r) + (8 if self.on_mark(r) else 0) + (1000 if any(_meets(q, r) for q in self.labels) else 0) + (0 if inside else 500)

    def put(self, p: dict, text: Optional[str], big: bool, tone: str, at: Callable[[float, float], Spots]) -> None:
        """The best of the spots (a label's top left), in the order they are wished for; a small one with no free spot is left out."""
        if not text:
            return
        w, h = self.g.measure(text, big), (BIG if big else SMALL) * 1.3 * self.d
        best: Optional[Rect] = None
        least = math.inf
        for x, y in at(w, h):
            r = _rect(x, y, w, h)
            c = self.cost(r)
            if c < least:
                best, least = r, c
            if not c:
                break
        if best is None or (least >= 1 and not big):
            return
        self.labels.append({**best, "x": _clamp(best["x"], self.left, max(self.left, self.right - w)), "y": _clamp(best["y"], self.top, max(self.top, self.bottom - h)),
                            "text": text, "big": big, "tone": tone, "of": p["of"]})

    def grounds(self) -> None:
        """What stands in the data itself: the bands, the limits, the parts beyond them."""
        g, add = self.g, self.shapes.append
        for p in self.parts:
            k, ok = p["type"], p["ok"]
            if k == "band":
                a, b = g.y(p["lo"]), g.y(p["hi"])
                for x0, x1 in self.shown([(p["a"], p["b"])]):
                    add({"type": k, "ok": ok, "x0": x0, "x1": x1, "y0": self.cy(min(a, b)), "y1": self.cy(max(a, b))})
            elif k == "level" and self.seen(g.y(p["y"])):
                for x0, x1 in self.shown(p["spans"]):
                    add({"type": k, "ok": ok, "x0": x0, "x1": x1, "y": g.y(p["y"])})
            elif k == "over":
                for x0, x1 in self.shown(p["spans"]):
                    add({"type": k, "ok": ok, "x0": x0, "x1": x1, "y": self.cy(g.y(p["y"])), "side": p["side"]})
            elif k == "corridor":
                for x0, x1 in self.shown([(p["a"], p["b"])]):
                    add({"type": k, "ok": ok, "x0": x0, "x1": x1, "abs": p["abs"], "pct": p["pct"]})
            elif k == "apart":
                for x0, x1 in self.shown(p["spans"]):
                    add({"type": k, "ok": ok, "x0": x0, "x1": x1, **({"period": p["period"]} if p.get("period") else {})})

    def peak(self, p: dict) -> None:
        x, y0, y1, G = self.g.x(p["t"]), self.cy(self.g.y(p["from"])), self.cy(self.g.y(p["y"])), self.G
        up = y1 <= y0
        if x < self.left - 1 or x > self.right + 1:
            return
        self.shapes.append({"type": "peak", "ok": p["ok"], "x": x, "y0": y0, "y1": y1})

        def at(w: float, h: float) -> Spots:
            beyond = y1 - G - h if up else y1 + G
            mid, half = _clamp(x - w / 2, self.left + G, max(self.left + G, self.right - w - G)), (y0 + y1 - h) / 2
            far = [q for k in (1, 2, 3, 4, 5) for q in ((mid, beyond + (-1 if up else 1) * k * h * 0.8), (mid, (y0 + G if up else y0 - G - h) + (1 if up else -1) * k * h * 0.8))]
            return [(mid, beyond), (x + 2 * G, beyond), (x - w - 2 * G, beyond), (x + 1.5 * G, half), (x - w - 1.5 * G, half), (x + 4 * G, y1), (x - w - 4 * G, y1), *far]
        self.put(p, p["text"], True, "ok" if p["ok"] else "bad", at)

    def level(self, p: dict) -> None:
        y, spans, G, d = self.g.y(p["y"]), self.shown(p["spans"]), self.G, self.d
        if not self.seen(y) or not spans:
            return
        a, b = spans[0][0], spans[-1][1]

        def at(w: float, h: float) -> Spots:
            along = (b - w - G, a + G, (a + b - w) / 2, a + (b - a) * 0.75 - w / 2, a + (b - a) * 0.25 - w / 2)
            return [(a - w - G, y - h / 2)] + [q for x in along for q in ((x, y - h - 2 * d), (x, y + 2 * d))]
        self.put(p, p["text"], False, "ok" if p["ok"] else "bad", at)

    def span_row(self, p: dict, x0: float, x1: float) -> Tuple[float, float]:
        """The height that crosses the lines least, near the band: on the side the step came from, where no other mark is; and the band's edge."""
        g, d = self.g, self.d
        band, peak = self.first("band"), self.first("peak")
        lo, hi = (band["y1"], band["y0"]) if band else (self.bottom, self.top)
        start = next((c for c in g.lines[-1] if c), None) if g.lines else None
        busy = (-1 if peak["y1"] < peak["y0"] else 1) if peak else 1 if start and start[0] < hi else -1
        w, h = g.measure(p["text"], True), BIG * 1.3 * d
        room = self.right - x1 >= w + 2 * self.G
        row, least, drop = lo, math.inf, lo
        for side in (1, -1):
            for k in range(9, 60):
                y = lo + k * 8 * d if side > 0 else hi - k * 8 * d
                if y > self.bottom - 26 * d or y < self.top + h + 4 * d:
                    break
                text = _rect(x1 + self.G, y - h / 2, w, h) if room else _rect(x1 - w, y - h - 4 * d, w, h)
                # (the rise itself is crossed once, by the signal and by its command: that is free, along a line is not)
                c = max(0, covers(g, _rect(x0, y - 3 * d, x1 - x0, 6 * d)) - 6) * 2 + self.cost(text) * 4 + covers(g, _rect(x0, y + 5 * d, x1 - x0, SMALL * 1.4 * d)) * 0.5 \
                    + sum(_meets(q, _rect(x0, y - 4 * d, x1 - x0, 8 * d)) for q in self.labels) * 300 + k * 0.4 + (60 if side == busy else 0)
                if c < least:
                    row, least, drop = y, c, lo if side > 0 else hi
        if least == math.inf:
            row = drop = self.cy((self.top + self.bottom) / 2)
        return row, drop

    def span(self, p: dict) -> None:
        g, d, G = self.g, self.d, self.G
        if g.x(p["b"]) < self.left or g.x(p["a"]) > self.right:
            return
        x0, x1, tick = self.cx(p["a"]), self.cx(p["b"]), g.x(p["tick"])
        row, drop = self.span_row(p, x0, x1)
        there = self.left <= tick <= self.right
        self.shapes.append({"type": "span", "ok": p["ok"], "x0": x0, "x1": x1, "y": row, "tick": tick if there else None, "drop": drop})
        self.put(p, p["text"], True, "ok" if p["ok"] else "bad",
                 lambda w, h: [(x1 + G, row - h / 2), (x1 - w, row - h - 4 * d), ((x0 + x1 - w) / 2, row - h - 4 * d), (x0, row - h - 4 * d)])
        if there:
            self.put(p, p["tickText"], False, "ink", lambda w, h: [(tick - w / 2, row + 9 * d), (tick - w - G, row + 6 * d), (tick - w / 2, row - h - 9 * d), (tick - w - G, row - h - 3 * d)])

    def band(self, p: dict) -> None:
        s, b, d = self.first("band"), self.cx(p["b"]), self.d
        if s is None:
            return
        y0, y1 = float(s["y0"]), float(s["y1"])

        def at(w: float, h: float) -> Spots:
            return [(b - w - self.G, y) for y in (y1 + 3 * d, y0 - h - 3 * d, y1 + 14 * d, y0 - h - 14 * d)]
        self.put(p, p["text"], False, "ok", at)

    def corridor(self, p: dict) -> None:
        """By the command's line, at the end that is free: outside what is allowed."""
        line, d = self.g.lines[0] if self.g.lines else [], self.d
        tol = abs(self.g.y(p["tol"]) - self.g.y(0))

        def at(w: float, h: float) -> Spots:
            out: Spots = []
            for f in (0.98, 0.02, 0.75, 0.25, 0.5):
                x = self.left + f * (self.g.box["width"] - w)
                k = math.floor((x + w / 2 - self.left) / self.g.step)
                c = line[k] if 0 <= k < len(line) else None
                if c:
                    out += [(x, c[1] + tol + 3 * d), (x, c[0] - tol - h - 3 * d), (x, c[1] + tol + 14 * d), (x, c[0] - tol - h - 14 * d)]
            return out
        self.put(p, p["text"], False, "ok", at)


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def place(marks: Sequence[Dict[str, Any]], g: Geom) -> Dict[str, List[dict]]:
    """Every mark and word of a picture: {shapes, labels}, as answerPlaces.ts `place`."""
    it = _Placing(marks, g)
    it.grounds()
    for kind, one in (("peak", it.peak), ("level", it.level), ("span", it.span)):
        for p in it.of(kind):
            one(p)
    for p in it.parts:
        if p["type"] in ("band", "corridor"):
            (it.band if p["type"] == "band" else it.corridor)(p)
    return {"shapes": it.shapes, "labels": it.labels}


def values(marks: Sequence[Dict[str, Any]]) -> List[float]:
    """The values the marks are at: the value axis shows them."""
    keys = {"level": ("y",), "peak": ("y", "from"), "band": ("lo", "hi"), "corridor": ("lo", "hi")}
    return [float(p[k]) for m in marks for p in m["parts"] for k in keys.get(p["type"], ())]


def _clean(s: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    return np.asarray(s["x"], dtype=float), np.asarray(s["y"], dtype=float)


def _words(ax: Any, pdata: Dict[str, Any], marks: Sequence[Dict[str, Any]], sig: Tuple[np.ndarray, np.ndarray], ref: Optional[Tuple[np.ndarray, np.ndarray]],
           col: Dict[str, str], bidi: Callable[[str], str], bg: str) -> Any:
    """The measure of a time and the words, as one artist: placed when the figure is drawn, in its final size."""
    from matplotlib.artist import Artist
    from matplotlib.lines import Line2D
    from matplotlib.patheffects import withStroke
    from matplotlib.text import Text
    from matplotlib.transforms import IdentityTransform
    a = pdata["answer"]

    class Words(Artist):
        def draw(self, renderer: Any) -> None:
            fig, b = ax.figure, ax.bbox
            H, T = fig.bbox.height, ax.transData
            d = renderer.points_to_pixels(8.8) / BIG
            box = {"left": b.x0, "top": H - b.y1, "width": b.width, "height": b.height}

            def text(s: str, big: bool) -> Text:
                # a number and its unit in a Hebrew line: with no space between them they stay in their order (a picture has no isolates)
                s = re.sub("\u2066([^\u2069]*)\u2069", lambda m: "\u2066%s\u2069" % m[1].replace(" ", ""), s)
                t = Text(0, 0, bidi(s), fontsize=8.8 if big else 7.5, fontweight="bold" if big else "normal", va="center", ha="left")
                t.set_figure(fig)
                return t

            def cols(s: Tuple[np.ndarray, np.ndarray]) -> List[Column]:
                px = T.transform(np.column_stack(s))
                return columns([None if not np.isfinite(q[1]) else (float(q[0]), float(H - q[1])) for q in px], box["left"], box["width"], 4 * d)
            lines = [cols(ref)] if ref is not None else []
            lines += [cols(_clean(s)) for i, s in enumerate(pdata["signals"]) if i not in (a["signal"], a.get("ref")) and not s.get("state") and s.get("axis") != "right"]
            g = Geom(box, lambda t: float(T.transform((t, 0))[0]), lambda v: float(H - T.transform((0, v))[1]), d,
                     lambda s, big: text(s, big).get_window_extent(renderer).width, [*lines, cols(sig)], 4 * d)
            got = place(marks, g)

            def line(xs, ys, c, w=1.2):
                q = Line2D(xs, [H - y for y in ys], color=c, linewidth=w, transform=IdentityTransform())
                q.set_figure(fig)
                q.draw(renderer)
            for s in got["shapes"]:
                if s["type"] == "span":
                    c, y = col["ok" if s["ok"] else "bad"], s["y"]
                    line([s["x0"], s["x1"]], [y, y], c)
                    line([s["x0"], s["x0"]], [y - 5 * d, y + 5 * d], c)
                    line([s["x1"], s["x1"]], [y + (5 if s["drop"] <= y else -5) * d, s["drop"]], c)
                    if s["tick"] is not None:
                        line([s["tick"], s["tick"]], [y - 7 * d, y + 7 * d], col["ink"], 1.6)
            for w in got["labels"]:
                t = text(w["text"], w["big"])
                t.set_color(col[w["tone"]])
                t.set_position((w["x"], H - (w["y"] + w["h"] / 2)))
                t.set_path_effects([withStroke(linewidth=2.5, foreground=bg, alpha=0.85)])
                t.draw(renderer)
    return Words()


def draw(ax: Any, pdata: Dict[str, Any], theme: str, bidi: Callable[[str], str], bg: str) -> None:
    """The marks on a time plot of matplotlib whose lines are drawn and whose axes are set. What stands in the data is drawn there; the
    measure of a time and the words are placed when the figure is drawn, in its final size."""
    a, col = pdata["answer"], COLOR.get(theme, COLOR["light"])
    marks = a["marks"]
    sig = _clean(pdata["signals"][a["signal"]])
    ref = _clean(pdata["signals"][a["ref"]]) if a.get("ref") is not None else None
    lo, hi = ax.get_ylim()
    at = [lo, hi, *values(marks)]
    peak = next((p for m in marks for p in m["parts"] if p["type"] == "peak"), None)
    room = (max(at) - min(at)) * 0.12
    ax.set_ylim(min(at) - (room if peak and peak["y"] < peak["from"] else 0), max(at) + (0 if peak and peak["y"] < peak["from"] else room))
    x0, x1 = ax.get_xlim()

    def fill(x, y, edge, side, c):
        ax.fill_between(x, edge, y, where=(y - edge) * side >= 0, interpolate=True, facecolor=c, alpha=0.18, linewidth=0, zorder=1.5)
        ax.fill_between(x, edge, y, where=(y - edge) * side >= 0, interpolate=True, facecolor="none", edgecolor=c, hatch="//////", alpha=0.45, linewidth=0, zorder=1.6)

    def inside(x, y, spans):
        """The samples of the stretches, a break between two of them."""
        k = np.zeros(len(x), bool)
        for s0, s1 in spans:
            k |= (x >= s0) & (x <= s1)
        return x, np.where(k, y, np.nan)
    corridor = next((p for m in marks for p in m["parts"] if p["type"] == "corridor"), None)
    for m in marks:
        c = col["ok" if m["ok"] else "bad"]
        for p in m["parts"]:
            if p["type"] == "band":
                ax.fill_between([p["a"], p["b"]], p["lo"], p["hi"], color=col["ok"], alpha=0.13, linewidth=0, zorder=1)
                ax.hlines([p["lo"], p["hi"]], p["a"], p["b"], color=col["ok"], linewidth=0.5, alpha=0.6, zorder=1.2)
            elif p["type"] == "level":
                spans = [(max(s, x0), min(e, x1)) for s, e in p["spans"] if e >= x0 and s <= x1]
                ax.hlines([p["y"]] * len(spans), [s for s, _ in spans], [e for _, e in spans], color=c, linewidth=1.1, linestyle=(0, (5, 3)), zorder=3)
            elif p["type"] == "over":
                at_x, at_y = inside(*sig, p["spans"])
                fill(at_x, at_y, p["y"], p["side"], c)
            elif p["type"] == "corridor" and ref is not None:
                rx, ry = inside(*ref, [(p["a"], p["b"])])
                tol = np.maximum(p["abs"], np.abs(ry) * p["pct"] / 100)
                ax.fill_between(rx, ry - tol, ry + tol, color=col["ok"], alpha=0.13, linewidth=0, zorder=1)
                for e in (ry - tol, ry + tol):
                    ax.plot(rx, e, color=col["ok"], linewidth=0.5, alpha=0.6, zorder=1.2, label="_")
            elif p["type"] == "apart" and ref is not None and corridor:
                sx, sy = inside(*sig, p["spans"])
                r = np.interp(sx, *ref)
                if p.get("period"):                          # an angle: the command where it is nearest to the signal
                    turn = p["period"]
                    r = np.interp(sx, ref[0], np.unwrap(np.nan_to_num(ref[1]), period=turn))
                    r = sy - (np.mod(sy - r + turn / 2, turn) - turn / 2)
                    jump = np.flatnonzero(np.abs(np.diff(sy)) > turn / 2)       # where the line itself goes round, nothing is filled across
                    sx, sy, r = (np.insert(q, jump + 1, np.nan) for q in (sx, sy, r))
                tol = np.maximum(corridor["abs"], np.abs(r) * corridor["pct"] / 100)
                fill(sx, sy, r + tol, 1, c)
                fill(sx, sy, r - tol, -1, c)
            elif p["type"] == "peak":
                ax.plot([p["t"], p["t"]], [p["from"], p["y"]], color=c, linewidth=1.2, zorder=4, label="_")
                ax.plot([p["t"]], [p["y"]], marker="o", markersize=5, markerfacecolor=c, markeredgecolor=bg, color=c, zorder=5, label="_", linestyle="none")

    words = _words(ax, pdata, marks, sig, ref, col, bidi, bg)
    words.set_zorder(6)
    ax.add_artist(words)
