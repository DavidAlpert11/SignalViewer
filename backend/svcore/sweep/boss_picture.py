"""The one picture of the page for the boss (T2.9, T3.3 - 4), as SVG text: the drawing of Results (frontend/src/sweeps/picture.ts,
pictureOf.ts) with only what is sent - the chosen one's line or the best's, both marks, the limit, and every combination that
was run. Up to EACH_DOT each is a circle; above it how many fall in a small cell is its darkness and a lone one is a dot of its
own: no point is ever left out. What holds, the lines and the marks are the conclusion's; nothing is worked out here."""
from __future__ import annotations

import html
import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from svcore.sweep.numbers import number, plain

EACH_DOT = 2000
CELL = 3                                      # px: the cell a dense picture counts in
L, R, T, B, PAD = 46, 22, 34, 44, 24          # px at 13 px text
HE = re.compile("[\u0590-\u05ff]")
FONT = "IBM Plex Sans, IBM Plex Sans Hebrew, system-ui, sans-serif"
# the page's own inks: light, whatever the screen's theme
INK = {"ok": "#1a7a43", "ok-soft": "rgba(31,138,76,.10)", "muted": "#5a6979", "line": "#dde3ea", "panel": "#ffffff", "ink": "#1d2a37",
       "ink-strong": "#0f1822", "warn": "#855d00", "warn-soft": "rgba(191,135,0,.10)"}


def n1(v: float) -> str:
    return plain(math.floor(v * 10 + 0.5) / 10)


def nice_ticks(lo: float, hi: float, n: int = 5) -> List[float]:
    span = hi - lo
    if not span > 0:
        return [lo]
    mag = 10.0 ** math.floor(math.log10(span / n))
    step = next((m * mag for m in (1, 2, 2.5, 5, 10) if span / (m * mag) <= n), 10 * mag)
    v, out = math.ceil(lo / step - 1e-6) * step, []
    while v <= hi + step * 1e-6:
        out.append(float(f"{v:.12g}"))
        v += step
    return out


@dataclass
class Mark:
    kind: str                                 # star | open | check
    x: float
    y: float
    text: str = ""
    grey: bool = False


@dataclass
class Line:
    pts: List[Tuple[float, Optional[float]]]
    star: bool = False
    check: bool = False
    plain: bool = False


@dataclass
class XY:
    x: str
    y: str
    ticks: List[Tuple[float, str]]
    dx: np.ndarray
    dy: np.ndarray
    ok: np.ndarray                            # 1 holds, 0 does not, -1 not judged
    lines: List[Line] = field(default_factory=list)
    marks: List[Mark] = field(default_factory=list)
    limits: List[Tuple[str, float]] = field(default_factory=list)
    x_limits: List[Tuple[str, float]] = field(default_factory=list)
    lost: List[float] = field(default_factory=list)
    legend: Optional[Tuple[str, str]] = None      # the two kinds of point in words, where a limit judges them: (meet, break)
    blank: bool = False                          # a table with no program: its value has no result - nothing was sent that could come back


@dataclass
class Row:
    name: str
    down: bool
    values: np.ndarray
    ok: np.ndarray
    limits: List[Tuple[str, float]]
    marks: List[Mark]


@dataclass
class Shown:
    draw: Callable[[int, int], str]
    kind: str                                 # xy | rows
    input: str = ""                           # the input its line moves along
    points: int = 0


# ------------------------------------------------------------------ what is on it

def limits_of(q: Dict[str, Any], column: str) -> List[Tuple[str, float]]:
    return [(c["op"], float(c["value"])) for c in q.get("conditions") or [] if c.get("column") == column and c.get("in") is None and c.get("op") in (">=", "<=", ">", "<")]


def _axis(values: np.ndarray) -> Tuple[np.ndarray, Optional[List[str]]]:
    """A column's places on an axis: its numbers, or - words - their order, with the words."""
    from svcore.sweep.encode import category_labels, labels_of
    s = pd.Series(values)
    if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
        return s.to_numpy(dtype=float), None
    labels = category_labels(s)
    codes = pd.Categorical(labels_of(s), categories=labels).codes.astype(float)
    codes[codes < 0] = np.nan
    return codes, labels


def _ticks(v: np.ndarray, labels: Optional[List[str]] = None) -> List[Tuple[float, str]]:
    """The values under the axis: each one there is while they are few, else round numbers."""
    if labels is not None:
        return [(float(i), x) for i, x in enumerate(labels)]
    u = np.unique(v[np.isfinite(v)])
    if len(u) <= 14:
        return [(float(x), plain(float(x))) for x in u]
    return [(x, plain(x)) for x in nice_ticks(float(u[0]), float(u[-1]), 8)]


BOUNDS_SAID = 6                 # more of them: marked, and not written one by one


def open_star(c: Dict[str, Any]) -> bool:
    """No best may be called the best yet (runs missing, a round running): its mark is ○ everywhere on the page."""
    head = c.get("head") or {}
    return head.get("mark") == "none" or head.get("state") in ("missing", "unmatched", "incomplete", "never_sent", "so_far")


def picture(a: Dict[str, Any], q: Dict[str, Any], c: Dict[str, Any], t: Callable[..., str], judge: str, label: str) -> Optional[Shown]:
    """The picture of an answer's conclusion; None: there is none to draw (no goal, no input). judge: how the goal was judged,
    in words ("" - a combination is one run); label: the goal's name."""
    d = a["data"]
    if "#goal" not in d or not (q.get("goal") or {}).get("column") or not c.get("places") and c.get("state") not in ("none_holds", "unranked"):
        return None
    y = np.array(d["#goal"], dtype=float)
    under = {int(x["set"]): x for x in c.get("only_known") or [] if x["column"] == q["goal"]["column"]}          # (known only as "< 0.05": drawn there, and written so)
    for i, k in under.items():
        y[i] = k["x"]
    ok = np.asarray(d["#holds"], dtype=float) if q.get("conditions") else np.full(len(y), -1.0)
    none = c["state"] == "none_holds"
    open_ = none or open_star(c)
    grey = c["state"] == "luck"
    places, now = c.get("places") or [], (c.get("chosen") or {}).get("now")
    # (the one the marks may be of besides the chosen: the best, else the closest)
    main = places[0]["set"] if places else (c.get("closest") or {}).get("set") if none else None
    mine = now if now and now["set"] != main else None
    tick = "✓ " if now and not mine else ""
    ytext = t("rvAxisJudged", c=label, judge=judge) if judge else label
    goal = q["goal"]["column"]
    # nothing meets it: the picture is of the limit the closest is furthest from, not of the goal (pictureOf.ts)
    far = (c.get("closest") or {}).get("draw") if none else None
    cond = q["conditions"][far] if far is not None else None
    other = cond["column"] if cond is not None and cond["column"] != goal and f"#c{far}.worst" in d else None
    if other:
        y = np.array(d[f"#c{far}.worst"], dtype=float)
        under = {}
        ytext = t("rvAxisJudged", c=other, judge=judge) if judge else other
    one = len(q.get("conditions") or []) == 1
    legend = (t("rvMeets1" if one else "rvMeets"), t("rvBreaks1" if one else "rvBreaks")) if q.get("conditions") else None

    def star(x: float, v: float) -> Mark:
        return Mark("open" if open_ else "star", x, v, ("" if mine else tick) + number(v), grey)
    objs = q.get("objectives") or []
    kind = (c.get("picture") or {}).get("kind") or ("many" if len(objs) > 2 else "two" if len(objs) == 2 else "one")
    if kind != "one" and places and not other:
        cols = [y, *(np.asarray(d[f"#obj{i}"], dtype=float) if f"#obj{i}" in d else None for i in range(1, len(objs)))]
        best = places[0]["set"]
        if kind == "two":
            x = cols[1]
            if x is None:
                return None
            lines = []
            if "#pareto" in d:
                on = np.flatnonzero((np.asarray(d["#pareto"]) == 1) & np.isfinite(x) & np.isfinite(y))
                lines = [Line(sorted((float(x[i]), float(y[i])) for i in on), star=True)]
            marks = [star(float(x[best]), float(y[best]))]
            if mine:
                marks.insert(0, Mark("check", float(x[mine["set"]]), float(y[mine["set"]]), number(float(y[mine["set"]]))))
            p = XY(objs[1]["column"], t("rvAxisJudged", c=objs[0]["column"], judge=judge) if judge else objs[0]["column"], _ticks(x), x, y, ok, lines, marks,
                   limits_of(q, objs[0]["column"]), limits_of(q, objs[1]["column"]), legend=legend)
            return Shown(lambda w, h: draw_xy(p, w, h, t), "xy")
        rows = []
        for o, v in zip(objs, cols):
            if v is not None:
                m = [Mark("check", float(v[mine["set"]]), 0.0, number(float(v[mine["set"]])))] if mine else []
                rows.append(Row(o["column"], (o.get("direction") or "max") == "min", v, ok, limits_of(q, o["column"]), [*m, star(float(v[best]), 0.0)]))
                rows[-1].marks[-1].text = tick * (not mine) + number(float(v[best]))
        return Shown(lambda w, h: draw_rows(rows, w, h, t), "rows")
    pic = c.get("picture") or {}
    params = [m["name"] for m in a["columns"] if m["group"] == "param"]
    several = [n for n in params if pd.api.types.is_numeric_dtype(pd.Series(d[n])) and pd.Series(d[n]).nunique() > 1]
    along = (pic.get("chosen_input") if mine else None) or pic.get("input") or next(iter(several), None) or next(iter(params), None)
    if not along or along not in d:
        return None
    x, labels = _axis(d[along])
    place = (lambda v: float(labels.index(str(v))) if str(v) in labels else math.nan) if labels is not None else (lambda v: float(v))

    def line(points: Sequence[Dict[str, Any]], **k: Any) -> Line:
        return Line([(place(p["x"]), float(p["goal"]) if p["run"] and p["goal"] is not None else None) for p in points], **k)
    # sent, the picture is about the chosen one: its line, the star a mark beside it; what may be chance has no line to follow
    lines = []
    if not grey and places:
        if mine and (pic.get("chosen") or {}).get(along):
            lines = [line(pic["chosen"][along], check=True)]
        elif not mine:
            own = next((z["points"] for z in (pic.get("lines") or {}).get(along) or [] if z["n"] == 1), None)
            lines = [line(own, star=True, plain=open_ and not now)] if own else []
    marks = [star(float(x[places[0]["set"]]), float(y[places[0]["set"]]))] if places else []
    if mine and np.isfinite(y[mine["set"]]):
        marks.append(Mark("check", float(x[mine["set"]]), float(y[mine["set"]]), under[mine["set"]]["text"] if mine["set"] in under else number(float(y[mine["set"]]))))
    if none and c.get("closest"):
        marks.append(star(float(x[c["closest"]["set"]]), float(y[c["closest"]["set"]])))
    marks += [Mark("bound", float(x[i]), float(y[i]), k["text"] if len(under) <= BOUNDS_SAID else "") for i, k in under.items() if not mine or mine["set"] != i]
    # a value that was asked and has no result at all: "did not come back", not a gap nobody sees
    has = np.unique(x[np.isfinite(y)])
    lost = [float(v) for v in np.unique(x[np.isfinite(x)]) if v not in has]
    p = XY(along, ytext, _ticks(x, labels), x, y, ok, lines, marks, limits_of(q, other or goal), [], lost, legend=legend, blank=(a.get("computed_on") or {}).get("sent") is None or bool((a.get("computed_on") or {}).get("waiting")))      # (nor "yet": more are to come)
    follows = any(sum(v is not None for _, v in z.pts) > 1 for z in lines)
    return Shown(lambda w, h: draw_xy(p, w, h, t), "xy", along if follows else "")


# ------------------------------------------------------------------ the drawing

class _Pen:
    def __init__(self, k: float) -> None:
        self.k, self.out = k, []                                    # type: Tuple[float, List[str]]

    def text(self, x: float, y: float, s: str, anchor: str = "start", ink: str = "muted", bold: bool = False, halo: bool = False, big: bool = False) -> None:
        he = bool(HE.search(s))
        a = {"start": "end", "end": "start"}.get(anchor, anchor) if he else anchor
        self.out.append(f'<text x="{n1(x)}" y="{n1(y)}" text-anchor="{a}"{" direction=" + chr(34) + "rtl" + chr(34) if he else ""} fill="{INK[ink]}" font-size="{n1((13 if big else 11) * self.k)}"'
                        + (' font-weight="600"' if bold else "") + (f' paint-order="stroke" stroke="{INK["panel"]}" stroke-width="4" stroke-linejoin="round"' if halo else "")
                        + f">{html.escape(s)}</text>")

    def line(self, x1: float, y1: float, x2: float, y2: float, ink: str, w: float = 1) -> None:
        self.out.append(f'<line x1="{n1(x1)}" y1="{n1(y1)}" x2="{n1(x2)}" y2="{n1(y2)}" stroke="{INK[ink]}" stroke-width="{w:g}"/>')

    def rect(self, x: float, y: float, w: float, h: float, ink: str, more: str = "") -> None:
        self.out.append(f'<rect{more} x="{n1(x)}" y="{n1(y)}" width="{n1(max(0.0, w))}" height="{n1(max(0.0, h))}" fill="{INK[ink]}"/>')

    def mark(self, x: float, y: float, m: Mark) -> None:
        k = self.k
        if m.kind == "star":
            pts = []
            for i in range(10):
                r, w = 13 * k * (0.43 if i % 2 else 1), -math.pi / 2 + i * math.pi / 5
                pts.append(f"{'L' if i else 'M'}{n1(x + r * math.cos(w))} {n1(y + r * math.sin(w))}")
            self.out.append(f'<path data-mark="star" d="{"".join(pts)}z" fill="{INK["muted" if m.grey else "ok"]}" stroke="{INK["panel"]}" stroke-width="2.5" paint-order="stroke"/>')
        elif m.kind == "open":
            self.out.append(f'<circle data-mark="open" cx="{n1(x)}" cy="{n1(y)}" r="{n1(9 * k)}" fill="none" stroke="{INK["ink-strong"]}" stroke-width="2"/>')
        elif m.kind == "bound":
            self.out.append(f'<circle data-mark="bound" cx="{n1(x)}" cy="{n1(y)}" r="{n1(6 * k)}" fill="{INK["panel"]}" stroke="{INK["muted"]}" stroke-width="1.5" stroke-dasharray="3 2"/>')
        else:
            r = 10.5 * k
            c = r * 0.45
            self.out += [f'<circle data-mark="check" cx="{n1(x)}" cy="{n1(y)}" r="{n1(r)}" fill="{INK["ink-strong"]}" stroke="{INK["panel"]}" stroke-width="2"/>',
                         f'<path d="M{n1(x - c)} {n1(y)}L{n1(x - c * 0.2)} {n1(y + c * 0.8)}L{n1(x + c)} {n1(y - c * 0.7)}" fill="none" stroke="{INK["panel"]}" stroke-width="{n1(2.2 * k)}" stroke-linecap="round" stroke-linejoin="round"/>']

    def svg(self, w: int, h: int, points: int, dense: bool) -> str:
        return f'<svg xmlns="http://www.w3.org/2000/svg" font-family="{FONT}" width="{w}" height="{h}" viewBox="0 0 {w} {h}" data-points="{points}" data-dense="{int(dense)}">{"".join(self.out)}</svg>'


@dataclass
class _Scales:
    x: Callable[[Any], Any]
    y: Callable[[Any], Any]
    ticks: List[float]
    left: float
    right: float
    top: float
    bottom: float


def _scales(p: XY, w: int, h: int, k: float) -> _Scales:
    on = np.isfinite(p.dx) & np.isfinite(p.dy)
    xs = [*p.dx[on], *(q[0] for z in p.lines for q in z.pts), *(m.x for m in p.marks), *p.lost, *(v for _, v in p.x_limits)] if on.any() or p.marks or p.lines else [v for v, _ in p.ticks]
    ys = [*p.dy[on], *(q[1] for z in p.lines for q in z.pts if q[1] is not None), *(m.y for m in p.marks), *(v for _, v in p.limits)]
    fx, fy = [v for v in xs if math.isfinite(v)], [v for v in ys if math.isfinite(v)]
    xlo, xhi = (min(fx), max(fx)) if fx else (0.0, 1.0)
    ylo, yhi = (min(fy), max(fy)) if fy else (0.0, 1.0)
    if xhi == xlo:
        xlo, xhi = xlo - 1, xhi + 1
    if 0 < ylo < 0.6 * yhi:                    # from zero where zero is near: a value reads as its height
        ylo = 0.0
    elif 0 > yhi > 0.6 * ylo:
        yhi = 0.0
    if yhi == ylo:
        ylo, yhi = ylo - (abs(ylo) / 10 or 1), yhi + (abs(yhi) / 10 or 1)
    step = nice_ticks(ylo, yhi, 5)
    d = step[1] - step[0] if len(step) > 1 else yhi - ylo
    lo, hi = math.floor(ylo / d + 1e-9) * d, math.ceil(yhi / d - 1e-9) * d
    ticks = [float(f"{lo + i * d:.12g}") for i in range(int(round((hi - lo) / d)) + 1)]
    left, right, top, bottom, pad = max(L, 12 + 7.4 * max(len(number(float(v))) for v in [*ticks, *(float(c) for _, c in p.limits)])) * k, w - R * k, T * k, h - B * k, PAD * k
    return _Scales(lambda v: left + pad + ((v - xlo) / (xhi - xlo)) * (right - left - 2 * pad), lambda v: bottom - ((v - lo) / (hi - lo)) * (bottom - top), ticks, left, right, top, bottom)


def draw_xy(p: XY, w: int, h: int, t: Callable[..., str]) -> str:
    k = 1.0
    s, e = _scales(p, w, h, k), _Pen(k)
    up = lambda op: op.startswith(">")                                                                  # noqa: E731
    for op, v in p.limits:
        y = s.y(v)
        e.rect(s.left, s.top if up(op) else y, s.right - s.left, y - s.top if up(op) else s.bottom - y, "ok-soft")
    for v in s.ticks:
        e.line(s.left, s.y(v), s.right, s.y(v), "line")
        if not any(abs(s.y(c) - s.y(v)) < 11 * k for _, c in p.limits):
            e.text(s.left - 8 * k, s.y(v) + 4 * k, number(float(v)), "end")
    last = -math.inf
    for v, name in p.ticks:
        x, half = s.x(v), (len(name) * 3.4 + 4) * k
        if x - half >= last:
            last = x + half
            e.text(x, s.bottom + 18 * k, name, "middle", "warn" if v in p.lost else "muted")
    e.text(0, 14 * k, p.y)
    e.text(s.right, h - 5 * k, p.x, "end")
    for v in p.lost:
        x, m = s.x(v), (s.top + s.bottom) / 2
        e.out.append(f'<rect data-lost="{plain(v)}" x="{n1(x - 13 * k)}" y="{n1(s.top)}" width="{n1(26 * k)}" height="{n1(s.bottom - s.top)}" fill="{INK["warn-soft"]}" stroke="{INK["warn"]}" stroke-dasharray="3 3"/>')
        e.out.append(f'<g transform="rotate(-90 {n1(x + 4 * k)} {n1(m)})">')
        e.text(x + 4 * k, m, t("rvBlank" if p.blank else "rvLost"), "middle", "ink")
        e.out.append("</g>")
    points, dense = _dots(p, s, e)
    for _, v in p.x_limits:
        e.line(s.x(v), s.top, s.x(v), s.bottom, "ink", 1.5)
    for _, v in p.limits:
        y = s.y(v)
        e.line(s.left, y, s.right, y, "ink", 1.5)
        e.text(s.left - 8 * k, y + 4 * k, number(v), "end", "ink")
        e.text((s.x(p.ticks[0][0]) + s.x(p.ticks[1][0])) / 2 if len(p.ticks) > 1 else s.left + 30 * k, y - 7 * k, t("rvLimitLine"), "middle", "ink", halo=True)
    if p.legend:                               # only the kinds the picture has, under the axis at its start
        x, has = 0.0, set(np.asarray(p.ok).tolist())
        for there, hollow, words in ((1 in has, False, p.legend[0]), (0 in has, True, p.legend[1])):
            if not there:
                continue
            y, he, wide = h - 5 * k, bool(HE.search(words)), len(words) * 6 * k
            e.out.append(f'<circle data-legend="{"breaks" if hollow else "holds"}" cx="{n1(x + 5 * k)}" cy="{n1(y - 4 * k)}" r="{n1(3.6 * k)}" '
                         + (f'fill="none" stroke="{INK["muted"]}" stroke-width="{n1(1.4 * k)}"/>' if hollow else f'fill="{INK["ok"]}"/>'))
            e.text(x + 13 * k + (wide if he else 0), y, words, "end" if he else "start")
            x += 13 * k + wide + 16 * k
    for z in p.lines:                          # broken where a run is missing (T3.4)
        path, on = "", False
        for a, b in z.pts:
            if b is None or not math.isfinite(b) or not math.isfinite(a):
                on = False
                continue
            path += f"{'L' if on else 'M'}{n1(s.x(a))} {n1(s.y(b))}"
            on = True
        if path:
            ink = INK["ink-strong" if z.plain or not z.star else "ok"]
            e.out += [f'<path d="{path}" fill="none" stroke="{INK["panel"]}" stroke-width="5" opacity="0.8"/>',
                      f'<path data-line="{"star" if z.star else "check"}" d="{path}" fill="none" stroke="{ink}" stroke-width="2.5" stroke-linejoin="round"/>']
    taken: List[Tuple[float, float]] = []
    at = [(s.x(m.x), s.y(m.y)) for m in p.marks]
    for i in range(len(p.marks) - 1, -1, -1):                                                           # the star last: on top
        one, (x, y) = p.marks[i], at[i]
        if not (math.isfinite(x) and math.isfinite(y)):
            continue
        before = sum(abs(q[0] - x) < 4 * k and abs(q[1] - y) < 4 * k for q in at[:i])                   # at one point: side by side, the value once
        e.mark(x + before * 22 * k * (-1 if x > s.right - 60 * k else 1), y, one)
        if not one.text or before:
            continue
        near = next((q for j, q in enumerate(at) if j != i and p.marks[j].text and abs(q[0] - x) < 34 * k and abs(q[1] - y) < 44 * k), None)
        ty = y - 15 * k if near and near[1] > y else y + 29 * k
        if ty > s.bottom - 2 or any(abs(s.y(v) - (ty - 4 * k)) < 11 * k for _, v in p.limits) or any(abs(q[0] - x) < 34 * k and abs(q[1] - ty) < 13 * k for q in taken):
            ty = y - 17 * k
        taken.append((x, ty))
        e.text(x, ty, one.text, "middle", "ink-strong", bold=True, halo=True, big=True)
    return e.svg(w, h, points, dense)


def _dots(p: XY, s: _Scales, e: _Pen) -> Tuple[int, bool]:
    """The points: each a circle, or - when they are many - how many fall in a cell, a lone one a dot. Every one is counted."""
    on = np.isfinite(p.dx) & np.isfinite(p.dy)
    x, y, ok = s.x(p.dx[on]), s.y(p.dy[on]), p.ok[on]
    if len(p.dx) <= EACH_DOT:
        for a, b, h in zip(x, y, ok):
            if h == 0:                                        # one that breaks a limit is hollow: told apart without a colour
                e.out.append(f'<circle data-hollow="1" cx="{n1(a)}" cy="{n1(b)}" r="{n1(3.4 * e.k)}" fill="none" stroke="{INK["muted"]}" stroke-width="{n1(1.4 * e.k)}" opacity="0.8"/>')
            else:
                e.out.append(f'<circle cx="{n1(a)}" cy="{n1(b)}" r="{n1(3.2 * e.k)}" fill="{INK["ok" if h == 1 else "muted"]}" opacity="0.5"/>')
        return int(on.sum()), False
    cells = pd.DataFrame({"h": ok.astype(int), "x": np.floor(x / CELL).astype(int), "y": np.floor(y / CELL).astype(int)}).value_counts(sort=False).reset_index(name="n")
    top = math.log(max(int(cells["n"].max()), 2)) if len(cells) else 1.0
    cells["d"] = [0 if n == 1 else min(8, 1 + math.floor(7 * math.log(n) / top + 1e-9)) for n in cells["n"]]
    for (h, d), g in cells.groupby(["h", "d"]):                                                         # (what holds is drawn last)
        path = "".join(f"M{a * CELL} {b * CELL}h{CELL}v{CELL}h-{CELL}z" if d else f"M{a * CELL} {b * CELL + 1.5}a1.7 1.7 0 1 0 3.4 0a1.7 1.7 0 1 0 -3.4 0z" for a, b in zip(g["x"], g["y"]))
        ink = INK["ok" if h == 1 else "muted"]
        paint = f'fill="none" stroke="{ink}" stroke-width="1.2"' if not d and h == 0 else f'fill="{ink}"'
        e.out.append(f'<path d="{path}" {paint} opacity="{0.9 if not d else n1(0.15 + 0.7 * d / 8)}"/>')
    return int(cells["n"].sum()), True


def draw_rows(rows: List[Row], w: int, h: int, t: Callable[..., str]) -> str:
    """Three goals or more: a line for each, every combination a stroke on it, left is better."""
    k = 1.0
    e, left, right, each, points = _Pen(k), 110 * k, w - 24 * k, (h - 20 * k) / max(1, len(rows)), 0
    for j, r in enumerate(rows):
        y = 10 * k + each * (j + 0.42)
        v = r.values[np.isfinite(r.values)]
        ends = [*v[:0], *([v.min(), v.max()] if len(v) else []), *(c for _, c in r.limits)]
        lo, hi = (float(min(ends)), float(max(ends))) if ends else (0.0, 1.0)
        hi = hi if hi > lo else lo + 1
        at = lambda q, lo=lo, hi=hi, down=r.down: left + ((q - lo) / (hi - lo) if down else 1 - (q - lo) / (hi - lo)) * (right - left)      # noqa: E731
        for _, c in r.limits:
            e.rect(left, y - 14 * k, at(c) - left, 28 * k, "ok-soft")
        e.line(left, y, right, y, "line")
        px = pd.DataFrame({"h": (r.ok[np.isfinite(r.values)] == 1).astype(int), "x": np.floor(at(v) + 0.5).astype(int)}).value_counts(sort=False).reset_index(name="n")
        points += int(px["n"].sum()) if not j else 0
        most = int(px["n"].max()) if len(px) else 1
        for q in px.itertuples():
            e.out.append(f'<rect x="{q.x}" y="{n1(y - 7 * k)}" width="1.4" height="{n1(14 * k)}" fill="{INK["ok" if q.h else "muted"]}" opacity="{n1(0.45 + 0.5 * math.log(q.n + 1) / math.log(most + 1))}"/>')
        for _, c in r.limits:
            e.line(at(c), y - 14 * k, at(c), y + 14 * k, "ink-strong", 2)
            e.text(at(c) + 4 * k, y - 16 * k, f"{t('rvLimitLine')} {number(c)}", ink="ink")
        e.text(left - 12 * k, y + 4 * k, r.name, "end", "ink-strong", bold=True)
        below: List[float] = []
        for m in r.marks:
            if not math.isfinite(m.x):
                continue
            x, close = at(m.x), any(abs(q - at(m.x)) < 44 * k for q in below)
            below.append(x)
            e.mark(x, y + (13 * k if close else 0), m)
            if m.text:
                e.text(x, y + (42 if close else 28) * k, m.text, "middle", "ink-strong", bold=m.kind != "check", halo=True)
    return e.svg(w, h, points, False)
