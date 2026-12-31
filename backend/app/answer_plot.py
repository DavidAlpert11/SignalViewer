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


def place(marks: Sequence[Dict[str, Any]], g: Geom) -> Dict[str, List[dict]]:
    d, box = g.d, g.box
    left, top, right, bottom = box["left"], box["top"], box["left"] + box["width"], box["top"] + box["height"]
    shapes: List[dict] = []
    labels: List[dict] = []

    def clamp(v: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, v))

    def cx(t: float) -> float:
        return clamp(g.x(t), left, right)

    def cy(y: float) -> float:
        return clamp(y, top, bottom)

    def seen(y: float) -> bool:
        return top <= y <= bottom

    def shown(spans) -> List[Tuple[float, float]]:
        return [(cx(a), cx(b)) for a, b in spans if g.x(b) >= left and g.x(a) <= right]

    def on_mark(r: Rect) -> bool:
        for s in shapes:
            if s["type"] in ("level", "span") and _meets(r, _rect(s["x0"], s["y"] - d, s["x1"] - s["x0"], 2 * d)):
                return True
            if s["type"] == "span" and _meets(r, _rect(s["x1"] - d, min(s["y"], s["drop"]), 2 * d, abs(s["y"] - s["drop"]))):
                return True
            if s["type"] == "peak" and _meets(r, _rect(s["x"] - d, min(s["y0"], s["y1"]), 2 * d, abs(s["y0"] - s["y1"]))):
                return True
        return False

    def cost(r: Rect) -> float:
        inside = r["x"] >= left and r["x"] + r["w"] <= right and r["y"] >= top and r["y"] + r["h"] <= bottom
        return covers(g, r) + (8 if on_mark(r) else 0) + (1000 if any(_meets(q, r) for q in labels) else 0) + (0 if inside else 500)

    def put(of: str, text: Optional[str], big: bool, tone: str, at: Callable[[float, float], List[Tuple[float, float]]]) -> None:
        if not text:
            return
        w, h = g.measure(text, big), (BIG if big else SMALL) * 1.3 * d
        best, least = None, math.inf
        for x, y in at(w, h):
            r = _rect(x, y, w, h)
            c = cost(r)
            if c < least:
                best, least = r, c
            if not c:
                break
        if best is None or (least >= 1 and not big):
            return
        labels.append({**best, "x": clamp(best["x"], left, max(left, right - w)), "y": clamp(best["y"], top, max(top, bottom - h)), "text": text, "big": big, "tone": tone, "of": of})

    parts = [{**p, "of": m["kind"], "ok": bool(m["ok"])} for m in marks for p in m["parts"]]
    G = GAP * d
    for p in parts:
        k, ok = p["type"], p["ok"]
        if k == "band":
            a, b = g.y(p["lo"]), g.y(p["hi"])
            shapes += [{"type": k, "ok": ok, "x0": x0, "x1": x1, "y0": cy(min(a, b)), "y1": cy(max(a, b))} for x0, x1 in shown([(p["a"], p["b"])])]
        elif k == "level" and seen(g.y(p["y"])):
            shapes += [{"type": k, "ok": ok, "x0": x0, "x1": x1, "y": g.y(p["y"])} for x0, x1 in shown(p["spans"])]
        elif k == "over":
            shapes += [{"type": k, "ok": ok, "x0": x0, "x1": x1, "y": cy(g.y(p["y"])), "side": p["side"]} for x0, x1 in shown(p["spans"])]
        elif k == "corridor":
            shapes += [{"type": k, "ok": ok, "x0": x0, "x1": x1, "abs": p["abs"], "pct": p["pct"]} for x0, x1 in shown([(p["a"], p["b"])])]
        elif k == "apart":
            shapes += [{"type": k, "ok": ok, "x0": x0, "x1": x1} for x0, x1 in shown(p["spans"])]
    for p in (q for q in parts if q["type"] == "peak"):
        x, y0, y1 = g.x(p["t"]), cy(g.y(p["from"])), cy(g.y(p["y"]))
        up = y1 <= y0
        if x < left - 1 or x > right + 1:
            continue
        shapes.append({"type": "peak", "ok": p["ok"], "x": x, "y0": y0, "y1": y1})

        def peak_at(w: float, h: float, x=x, y0=y0, y1=y1, up=up):
            beyond = y1 - G - h if up else y1 + G
            mid, half = clamp(x - w / 2, left + G, max(left + G, right - w - G)), (y0 + y1 - h) / 2
            far = [q for k in (1, 2, 3, 4, 5) for q in ((mid, beyond + (-1 if up else 1) * k * h * 0.8), (mid, (y0 + G if up else y0 - G - h) + (1 if up else -1) * k * h * 0.8))]
            return [(mid, beyond), (x + 2 * G, beyond), (x - w - 2 * G, beyond), (x + 1.5 * G, half), (x - w - 1.5 * G, half), (x + 4 * G, y1), (x - w - 4 * G, y1), *far]
        put(p["of"], p["text"], True, "ok" if p["ok"] else "bad", peak_at)
    for p in (q for q in parts if q["type"] == "level" and seen(g.y(q["y"]))):
        y, in_ = g.y(p["y"]), shown(p["spans"])
        if not in_:
            continue
        a, b = in_[0][0], in_[-1][1]
        put(p["of"], p["text"], False, "ok" if p["ok"] else "bad", lambda w, h, y=y, a=a, b=b: [(a - w - G, y - h / 2)] + [
            q for x in (b - w - G, a + G, (a + b - w) / 2, a + (b - a) * 0.75 - w / 2, a + (b - a) * 0.25 - w / 2) for q in ((x, y - h - 2 * d), (x, y + 2 * d))])
    for p in (q for q in parts if q["type"] == "span"):
        if g.x(p["b"]) < left or g.x(p["a"]) > right:
            continue
        x0, x1, tick = cx(p["a"]), cx(p["b"]), g.x(p["tick"])
        band = next((s for s in shapes if s["type"] == "band"), None)
        lo, hi = (band["y1"], band["y0"]) if band else (bottom, top)
        peak = next((s for s in shapes if s["type"] == "peak"), None)
        first = next((c for c in g.lines[-1] if c), None) if g.lines else None
        busy = (-1 if peak["y1"] < peak["y0"] else 1) if peak else 1 if first and first[0] < hi else -1
        w, h = g.measure(p["text"], True), BIG * 1.3 * d
        room = right - x1 >= w + 2 * G
        row, least, drop = lo, math.inf, lo
        for side in (1, -1):
            for k in range(9, 60):
                y = lo + k * 8 * d if side > 0 else hi - k * 8 * d
                if y > bottom - 26 * d or y < top + h + 4 * d:
                    break
                text = _rect(x1 + G, y - h / 2, w, h) if room else _rect(x1 - w, y - h - 4 * d, w, h)
                c = max(0, covers(g, _rect(x0, y - 3 * d, x1 - x0, 6 * d)) - 6) * 2 + cost(text) * 4 + covers(g, _rect(x0, y + 5 * d, x1 - x0, SMALL * 1.4 * d)) * 0.5 \
                    + sum(_meets(q, _rect(x0, y - 4 * d, x1 - x0, 8 * d)) for q in labels) * 300 + k * 0.4 + (60 if side == busy else 0)
                if c < least:
                    row, least, drop = y, c, lo if side > 0 else hi
        if least == math.inf:
            row = drop = cy((top + bottom) / 2)
        shapes.append({"type": "span", "ok": p["ok"], "x0": x0, "x1": x1, "y": row, "tick": tick if left <= tick <= right else None, "drop": drop})
        put(p["of"], p["text"], True, "ok" if p["ok"] else "bad", lambda lw, lh: [(x1 + G, row - lh / 2), (x1 - lw, row - lh - 4 * d), ((x0 + x1 - lw) / 2, row - lh - 4 * d), (x0, row - lh - 4 * d)])
        if left <= tick <= right:
            put(p["of"], p["tickText"], False, "ink", lambda lw, lh: [(tick - lw / 2, row + 9 * d), (tick - lw - G, row + 6 * d), (tick - lw / 2, row - lh - 9 * d), (tick - lw - G, row - lh - 3 * d)])
    for p in parts:
        if p["type"] == "band":
            band, b = next((x for x in shapes if x["type"] == "band"), None), cx(p["b"])
            if band:
                put(p["of"], p["text"], False, "ok", lambda w, h, s=band, b=b: [(b - w - G, s["y1"] + 3 * d), (b - w - G, s["y0"] - h - 3 * d), (b - w - G, s["y1"] + 14 * d), (b - w - G, s["y0"] - h - 14 * d)])
        elif p["type"] == "corridor":
            line, tol = g.lines[0] if g.lines else [], abs(g.y(p["tol"]) - g.y(0))

            def beside(w: float, h: float, line=line, tol=tol):
                out = []
                for f in (0.98, 0.02, 0.75, 0.25, 0.5):
                    x = left + f * (box["width"] - w)
                    k = math.floor((x + w / 2 - left) / g.step)
                    c = line[k] if 0 <= k < len(line) else None
                    if c:
                        out += [(x, c[1] + tol + 3 * d), (x, c[0] - tol - h - 3 * d), (x, c[1] + tol + 14 * d), (x, c[0] - tol - h - 14 * d)]
                return out
            put(p["of"], p["text"], False, "ok", beside)
    return {"shapes": shapes, "labels": labels}


def values(marks: Sequence[Dict[str, Any]]) -> List[float]:
    """The values the marks are at: the value axis shows them."""
    keys = {"level": ("y",), "peak": ("y", "from"), "band": ("lo", "hi"), "corridor": ("lo", "hi")}
    return [float(p[k]) for m in marks for p in m["parts"] for k in keys.get(p["type"], ())]


def _clean(s: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    return np.asarray(s["x"], dtype=float), np.asarray(s["y"], dtype=float)


def draw(ax: Any, pdata: Dict[str, Any], theme: str, bidi: Callable[[str], str], bg: str) -> None:
    """The marks on a time plot of matplotlib whose lines are drawn and whose axes are set. What stands in the data is drawn there; the
    measure of a time and the words are placed when the figure is drawn, in its final size."""
    from matplotlib.artist import Artist
    from matplotlib.lines import Line2D
    from matplotlib.patheffects import withStroke
    from matplotlib.text import Text
    from matplotlib.transforms import IdentityTransform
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
                fill(*inside(*sig, p["spans"]), p["y"], p["side"], c)
            elif p["type"] == "corridor" and ref is not None:
                rx, ry = inside(*ref, [(p["a"], p["b"])])
                tol = np.maximum(p["abs"], np.abs(ry) * p["pct"] / 100)
                ax.fill_between(rx, ry - tol, ry + tol, color=col["ok"], alpha=0.13, linewidth=0, zorder=1)
                for e in (ry - tol, ry + tol):
                    ax.plot(rx, e, color=col["ok"], linewidth=0.5, alpha=0.6, zorder=1.2, label="_")
            elif p["type"] == "apart" and ref is not None and corridor:
                sx, sy = inside(*sig, p["spans"])
                r = np.interp(sx, *ref)
                tol = np.maximum(corridor["abs"], np.abs(r) * corridor["pct"] / 100)
                fill(sx, sy, r + tol, 1, c)
                fill(sx, sy, r - tol, -1, c)
            elif p["type"] == "peak":
                ax.plot([p["t"], p["t"]], [p["from"], p["y"]], color=c, linewidth=1.2, zorder=4, label="_")
                ax.plot([p["t"]], [p["y"]], marker="o", markersize=5, markerfacecolor=c, markeredgecolor=bg, color=c, zorder=5, label="_", linestyle="none")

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
    words = Words()
    words.set_zorder(6)
    ax.add_artist(words)
