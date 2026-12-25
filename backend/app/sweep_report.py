"""A Sweeps study as a report - the question, how the answer was reached, the best parameter sets
and the figures - in four formats:

  html  one self-contained page, interactive: the parallel plot (drag on an axis to keep a range,
        click an axis's name to colour by it), the table follows; works offline, no app needed
  docx  Word, with the figures as images and the tables as tables
  pdf   the same, page by page
  csv   the answer table itself: every parameter set with everything computed for it

The page sends what only it knows, already in the user's language: the sections (the question and
the process - filters, keep / exclude steps, merged tables, runs left out), the labels of the
columns, the axes on screen and the sets shown. The numbers and the figures are made here from the
study's answer. Figures need matplotlib (the "reports" extra); without it HTML and CSV still work.
"""
import base64
import csv
import io
import json
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np

from app.report import ReportNeedsExtra, _bidi, _pyplot, missing
from app.sweep_transfer import GRID, INK, INK2          # R48-Z5: ink and grid are defined once, in the Across report
from svcore import sweep

# R48-C3: the app's colours for the same meanings (frontend/src/sweeps/colors.ts HOLDS / FAILS) and the Across
# report's ink and grid (app/sweep_transfer.py), so a set that holds is green on screen and on paper
HOLDS, FAILS, FAINT = "#2f9e68", "#7f8b9a", "#d5dbe3"


def _style(ax) -> None:
    """The Across report's look (sweep_transfer._style): no box, a light grid, grey ticks."""
    for k in ("top", "right"):
        ax.spines[k].set_visible(False)
    for k in ("left", "bottom"):
        ax.spines[k].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=8)
    ax.set_axisbelow(True)


# ----------------------------------------------------------------------------- the content
def _fmt(v) -> str:
    if v is None:
        return "–"
    if isinstance(v, (float, np.floating)):
        if not np.isfinite(v):
            return "–"
        a = abs(float(v))
        return f"{v:.3g}" if (a and (a >= 1e6 or a < 1e-3)) else f"{float(v):.6g}"
    return str(v)


def _order(a: Dict) -> List[int]:
    """The sets best first: ranked ones by rank, then holding, then the rest."""
    d = a["data"]
    rank, holds = d["#rank"], d["#holds"]
    idx = list(range(len(holds)))
    return sorted(idx, key=lambda i: (rank[i] if np.isfinite(rank[i]) else np.inf, -holds[i], i))


def _value(a: Dict, name: str, i: int):
    v = a["data"][name][i]
    return v.item() if hasattr(v, "item") else v


def _shown(a: Dict, name: str, i: int):
    """... as a person reads it: a table by its own name, as everywhere (design_A)."""
    from svcore.sweep.boss_page import stem
    v = _value(a, name, i)
    return stem(v) if name == sweep.SOURCE and isinstance(v, str) else v


def rows_of(a: Dict, req: Dict) -> List[int]:
    """The sets of the report's table: those of the table on screen, in its order (`rows`, S04),
    else every set, best first."""
    rows = req.get("rows")
    if rows is None:
        return _order(a)
    n = len(a["data"]["#holds"])
    return [int(i) for i in rows if 0 <= int(i) < n]


def table(a: Dict, columns: List[str], labels: Dict[str, str], top: Optional[int], order: Optional[List[int]] = None,
          merge: Optional[str] = None):
    """The best-sets table. `merge` (the words for "worst (margin)"): a limit's worst and margin columns as one -
    "4.13 (0.87)" under "roll_error_deg ≤ 5 · worst (margin)" - so its headers do not wrap to four lines (R48-C4)."""
    from app.reportparts_base import fmt_column
    cols = [c for c in columns if c in a["data"]]
    idx = list((order if order is not None else _order(a))[: top or None])
    # a set that lacks a scenario, or a result, does not fail: nobody knows
    known = a["data"]["#judged"] == 1 if "#judged" in a["data"] else np.ones(len(a["data"]["#holds"]), bool)
    # R48-C5: each column formatted as one (the same decimals down a column); the CSV keeps every digit
    text = {c: (["✓" if a["data"][c][i] == 1 else "✗" if known[i] else "–" for i in idx] if c == "#holds" else fmt_column([_shown(a, c, i) for i in idx]))
            for c in cols}
    head = {c: labels.get(c, c) for c in cols}
    if merge:
        conds = a.get("conditions") or []
        for c in [c for c in cols if c.endswith(".worst")]:
            m = c[:-len(".worst")] + ".margin"
            k = int(c[2:-len(".worst")]) if c[2:-len(".worst")].isdigit() else -1
            if m not in cols or not 0 <= k < len(conds):
                continue
            text[c] = [f"{w} ({g})" for w, g in zip(text[c], text[m])]
            head[c] = "%s · %s" % (conds[k]["label"].replace("<=", "≤").replace(">=", "≥"), merge)
            cols.remove(m)
    return [head[c] for c in cols], [[text[c][k] for c in cols] for k in range(len(idx))]


def cell(a: Dict, name: str, i: int, among: Optional[List[int]] = None) -> str:
    """One value as the table writes it: formatted with its column (`among`: the rows of that table, else all sets)."""
    from app.reportparts_base import fmt_column
    rows = among if among is not None and i in among else list(range(len(a["data"][name])))
    return fmt_column([_shown(a, name, j) for j in rows])[rows.index(i)]


# ----------------------------------------------------------------------------- figures
def _norm(values) -> np.ndarray:
    v = np.asarray(values)
    if v.dtype.kind in "fiu":
        v = v.astype(float)
        lo, hi = np.nanmin(v) if np.isfinite(v).any() else 0, np.nanmax(v) if np.isfinite(v).any() else 1
        return (v - lo) / (hi - lo) if hi > lo else np.full(len(v), 0.5)
    labels = sorted({str(x) for x in v})
    at = {x: i for i, x in enumerate(labels)}
    return np.array([(at[str(x)] + 0.5) / len(labels) for x in v])


def fig_parallel(a: Dict, axes: List[str], labels: Dict[str, str], shown: Optional[List[int]]):
    """The sets as lines through every axis (each axis min..max). Owner, 2026-12-07 (every chart readable): the names
    over the axes, shortened and on two rows when they would touch; each axis's least and largest value beside it, on
    a light box over the lines; the sets that hold drawn last, on top."""
    plt = _pyplot()
    axes = [x for x in axes if x in a["data"]][:12]
    n = len(axes)
    fig, ax = plt.subplots(figsize=(8.6, 4.8), dpi=150)    # the page shows it at its column: wider = smaller words
    if n < 2:
        ax.axis("off"); return fig
    ys = np.vstack([_norm(a["data"][x]) for x in axes])
    xs = np.arange(n)
    holds = a["data"]["#holds"] == 1
    show = np.zeros(ys.shape[1], bool)
    show[list(shown) if shown is not None else slice(None)] = True
    alpha = 0.25 if ys.shape[1] > 2000 else 0.6
    for i in np.where(~show)[0]:
        ax.plot(xs, ys[:, i], color=FAINT, lw=0.6, alpha=0.5, zorder=1)
    for i in np.where(show & ~holds)[0]:
        ax.plot(xs, ys[:, i], color=FAILS, lw=0.8, alpha=alpha, zorder=2)
    for i in np.where(show & holds)[0]:
        ax.plot(xs, ys[:, i], color=HOLDS, lw=1.2, alpha=min(1.0, alpha + 0.3), zorder=3)
    for x in xs:
        ax.plot([x, x], [0, 1], color=INK2, lw=0.8, zorder=4)          # the axis from its least to its largest
    from app.reportparts_base import axis_names, fmt_column, nice_ticks
    box = {"fc": "white", "ec": "none", "alpha": 0.85, "boxstyle": "round,pad=0.15"}
    for k, name in enumerate(axes):
        v = np.asarray(a["data"][name])
        if v.dtype.kind in "fiu" and np.isfinite(v.astype(float)).any():
            lo, hi = float(np.nanmin(v.astype(float))), float(np.nanmax(v.astype(float)))
            tk = nice_ticks(lo, hi) if hi > lo else [lo]          # R48-C6: round numbers along the axis
            for t_, txt in zip(tk, fmt_column(tk)):
                ax.text(k + 0.05, (t_ - lo) / ((hi - lo) or 1.0) if hi > lo else 0.5, txt, ha="left", va="center", fontsize=7.5,
                        color=INK2, bbox=box, zorder=6)
    # R48-C3: every name whole - broken into lines, every other one lifted when they would touch
    room = (fig.get_size_inches()[0] * 72 * 0.9 / n) / 4.6           # about how many characters fit over one axis
    names = axis_names([labels.get(x, x) for x in axes], room)
    for k, t in enumerate(names):
        ax.text(k, 1.06, "\n".join(_bidi(x) for x in t.split("\n")), ha="center", va="bottom", fontsize=8, color=INK, linespacing=1.15)
    tall = max(t.count("\n") for t in names) + 1
    ax.set_xticks([])
    ax.set_yticks([]); ax.set_ylim(-0.06, 1.12 + 0.075 * tall); ax.set_xlim(-0.3, n - 0.3)
    for s_ in ax.spines.values():
        s_.set_visible(False)
    fig.tight_layout()
    return fig


# the page's colour maps (sweeps/colors.ts) by their matplotlib names; "greys" runs dark to light there
MPL_CMAP = {"viridis": "viridis", "plasma": "plasma", "cividis": "cividis", "turbo": "turbo", "greys": "gray"}


def style_of(req: Dict) -> Dict:
    """The plots' style from the page (S12), with the page's defaults."""
    st = req.get("style") or {}
    return {"cmap": MPL_CMAP.get(st.get("cmap") or "viridis", "viridis"), "size": float(st.get("size") or 4),
            "opacity": st.get("opacity"), "grid": st.get("grid", True), "minor": bool(st.get("minor")), "numbers": st.get("numbers", True)}


def _grid(ax, st: Dict):
    if st["grid"]:
        ax.grid(True, which="major", color=GRID, lw=0.6)
        if st["minor"]:
            ax.minorticks_on()
            ax.grid(True, which="minor", alpha=0.18, lw=0.4, ls=":")
        ax.set_axisbelow(True)


def _positions(v):
    """A column's values as numbers for an axis: a text column's categories become 0..n-1 (as the page's
    Points chart does), with the names for the ticks; (numbers, None) for a numeric column."""
    arr = np.asarray(v)
    try:
        return np.asarray(arr, dtype=float), None
    except (TypeError, ValueError):
        cats = sorted({str(t) for t in arr})
        pos = {c: i for i, c in enumerate(cats)}
        return np.array([pos[str(t)] for t in arr], dtype=float), cats


def fig_scatter(a: Dict, x: str, y: str, labels: Dict[str, str], st: Dict, color_by: Optional[str] = None):
    """A point plot as on screen (S11): a point per parameter set, holds / the others (or the colour
    column, with the colour map), its axes' titles, the grid."""
    plt = _pyplot()
    d = a["data"]
    fig, ax = plt.subplots(figsize=(8.6, 3.8), dpi=150)       # R48-C3: the column's width, as the Across charts
    xs, xcats = _positions(d[x])
    ys, ycats = _positions(d[y])
    size = st["size"] ** 2
    alpha = st["opacity"] if st["opacity"] is not None else 0.85
    c = d.get(color_by) if color_by and color_by != "#holds" else None
    if c is not None and np.issubdtype(np.asarray(c).dtype, np.number):
        sc = ax.scatter(xs, ys, c=np.asarray(c, dtype=float), cmap=st["cmap"], s=size, alpha=alpha, lw=0)
        fig.colorbar(sc, ax=ax, fraction=0.05, pad=0.02).set_label(_bidi(labels.get(color_by or "", color_by or "")), fontsize=7)
    else:
        h, open_ = np.asarray(d["#holds"]) == 1, np.asarray(d["#unknown"]) == 1 if "#unknown" in d else np.zeros(len(xs), bool)
        judged = bool(a.get("conditions"))                    # (no limit: nothing is within one, and nothing past it - one colour, no legend)
        h, open_ = (h, open_) if judged else (np.ones(len(xs), bool), np.zeros(len(xs), bool))
        # a thin white ring: two sets on almost the same spot are both seen
        if judged:
            ax.scatter(xs[~h & ~open_], ys[~h & ~open_], s=size, alpha=alpha, lw=0.6, edgecolors="white", color=FAILS, label=_bidi(labels.get("#others", "the others")))
        if open_.any():
            ax.scatter(xs[open_], ys[open_], s=size, alpha=alpha, lw=0.9, edgecolors=FAILS, color="none", label=_bidi(labels.get("#notKnown", "not known")))
        ax.scatter(xs[h], ys[h], s=size, alpha=alpha, lw=0.6, edgecolors="white", color=HOLDS, label=_bidi(labels.get("#holdsKey", "holds")))
        if judged:
            ax.legend(fontsize=8, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.01), ncol=3, borderaxespad=0)   # above the data
    ax.set_xlabel(_bidi(labels.get(x, x)), fontsize=9, color=INK2); ax.set_ylabel(_bidi(labels.get(y, y)), fontsize=9, color=INK2)
    if xcats:
        ax.set_xticks(range(len(xcats))); ax.set_xticklabels([_bidi(str(v)) for v in xcats], fontsize=8)
    if ycats:
        ax.set_yticks(range(len(ycats))); ax.set_yticklabels([_bidi(str(v)) for v in ycats], fontsize=8)
    _style(ax)
    _grid(ax, st)
    fig.tight_layout()
    return fig


def contour_slice(d: Dict, hold: Optional[Dict]) -> np.ndarray:
    """WP-D2: the sets of a contour's slice - each held parameter at its value (a number as the page's float32 column
    holds it, a text by its text); every set without `hold`."""
    keep = np.ones(len(d["#holds"]), bool)
    for c, v in (hold or {}).items():
        if c not in d:
            continue
        col = np.asarray(d[c])
        if isinstance(v, str):
            keep &= col.astype(str) == v
        else:
            with np.errstate(invalid="ignore"):
                keep &= np.asarray(col, dtype=float).astype(np.float32) == np.float32(v)
    return keep


def fig_contour(a: Dict, spec: Dict, labels: Dict[str, str], params: List[str]):
    """A contour chart as on screen (WP-D2): z over x and y as filled bands (`levels`, the colour map) from every set of
    its slice (svcore/plotgrid.py xyz_grid, as the page), the conditions' boundary dashed, the best set starred, the
    other parameters held said above it."""
    from svcore.plotgrid import xyz_grid
    plt = _pyplot()
    d = a["data"]
    x, y, z = spec["x"], spec["y"], spec["z"]
    hold = spec.get("hold") or None
    keep = contour_slice(d, hold)
    num = lambda c: np.asarray(d[c], dtype=float)[keep]           # noqa: E731
    g = xyz_grid(num(x), num(y), num(z))
    lv = int(min(40, max(2, spec.get("levels") or 10)))
    gx, gy = np.linspace(g["x0"], g["x1"], g["nx"]), np.linspace(g["y0"], g["y1"], g["ny"])
    Z = np.asarray(g["z"], dtype=float).reshape(g["ny"], g["nx"])
    zhi = g["zhi"] if g["zhi"] > g["zlo"] else g["zlo"] + 1
    fig, ax = plt.subplots(figsize=(8.6, 4.2), dpi=150)
    cf = ax.contourf(gx, gy, Z, levels=np.linspace(g["zlo"], zhi, lv + 1), cmap="viridis")
    ax.contour(gx, gy, Z, levels=np.linspace(g["zlo"], zhi, lv + 1), colors="white", linewidths=0.3, alpha=0.6)
    fig.colorbar(cf, ax=ax, fraction=0.05, pad=0.02).set_label(_bidi(labels.get(z, z)), fontsize=8)
    h = np.asarray(d["#holds"], dtype=float)[keep]
    if np.isin(h, [0, 1]).all() and len(np.unique(h)) > 1:            # the conditions' boundary: holds gridded, its half
        e = xyz_grid(num(x), num(y), h)
        E = np.asarray(e["z"], dtype=float).reshape(e["ny"], e["nx"])
        ex, ey = np.linspace(e["x0"], e["x1"], e["nx"]), np.linspace(e["y0"], e["y1"], e["ny"])
        ax.contour(ex, ey, E, levels=[0.5], colors=INK, linewidths=1.2, linestyles="--")
        ax.plot([], [], color=INK, ls="--", lw=1.2, label=_bidi(labels.get("#contourEdge", "conditions' boundary")))
    from svcore.sweep.analysis import star_set
    if len(rank := np.asarray(d.get("#rank", []), dtype=float)) and np.isfinite(rank).any():      # the best set, when it is in the slice
        b = star_set(a)
        if b is not None and keep[b]:
            ax.plot([float(d[x][b])], [float(d[y][b])], marker="*", ms=14, color="#f2a93b", mec=INK, mew=0.8, ls="",
                    label=_bidi(labels.get("#contourBest", "best")))
    if ax.get_legend_handles_labels()[0]:
        ax.legend(fontsize=8, frameon=False, loc="lower right", bbox_to_anchor=(1, 1.01), ncol=2, borderaxespad=0)
    others = [c for c in params if c not in (x, y)]
    if hold:
        note = (labels.get("#contourHeld") or "Held: {list}").replace("{list}", ", ".join(f"{c} = {_fmt(v)}" for c, v in hold.items()))
    else:
        note = labels.get("#contourAll", "") if others else ""
    if note:
        ax.set_title(_bidi(note), fontsize=8, color=INK2, loc="left")
    ax.set_xlabel(_bidi(labels.get(x, x)), fontsize=9, color=INK2); ax.set_ylabel(_bidi(labels.get(y, y)), fontsize=9, color=INK2)
    _style(ax)
    fig.tight_layout()
    return fig


def fig_iterations(its: List[Dict], labels: Dict[str, str]):
    """How the study converged (S08): per iteration (each table merged in), the sets that hold and
    the best goal."""
    plt = _pyplot()
    x = list(range(1, len(its) + 1))
    fig, ax = plt.subplots(figsize=(7, 3.2), dpi=150)
    ax.plot(x, [i.get("holding") or 0 for i in its], marker="o", color=HOLDS, label=_bidi(labels.get("#itHolding", "sets that meet the limits")))
    ax.set_xticks(x, [_bidi(str(i.get("label") or n)) for n, i in zip(x, its)], fontsize=8)
    ax.set_ylabel(_bidi(labels.get("#itHolding", "sets that meet the limits")))
    best = [i.get("best") for i in its]
    if any(b is not None for b in best):
        ax2 = ax.twinx()
        ax2.plot(x, [np.nan if b is None else b for b in best], marker="s", color="#e08a00", label=_bidi(labels.get("#itBest", "best goal")))
        ax2.set_ylabel(_bidi(labels.get("#itBest", "best goal")))
    ax.grid(color=GRID, lw=0.6)
    _style(ax)
    fig.tight_layout()
    return fig


def fig_map(m: Dict, color: str = "share", labels: Optional[Dict[str, str]] = None, st: Optional[Dict] = None):
    """A map as on screen (S10): coloured by the share of sets that hold, or by the best goal of
    each cell (better = the bright end, whether the goal is maximized or minimized); the numbers are
    the best goal; the best set's cell has a star."""
    plt = _pyplot()
    L = labels or {}
    share = np.array([[np.nan if v is None else v for v in r] for r in m["share"]], dtype=float)
    best = np.array([[np.nan if v is None else v for v in r] for r in m["best"]], dtype=float)
    # R48-C3: the column's width, as every chart of the report (the page draws it at that width: its words the same size)
    fig, ax = plt.subplots(figsize=(8.6, min(5.5, max(2.6, 1.2 + 0.55 * len(m["ys"])))), dpi=150)
    by_goal = color == "goal" and m.get("goal") and np.isfinite(best).any()
    base = (st or {}).get("cmap", "viridis")
    if by_goal:
        cmap = base + "_r" if m.get("direction") == "min" else base
        im = ax.imshow(best, origin="lower", cmap=cmap, aspect="auto")
        cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
        cb.set_label(_bidi(L.get("#mapGoalKey", "best goal")), fontsize=8, color=INK2)
    else:
        im = ax.imshow(share, origin="lower", cmap=base, vmin=0, vmax=1, aspect="auto")
        cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
        cb.set_label(_bidi(L.get("#mapShareKey", "share that meets the limits")), fontsize=8, color=INK2)
    cb.ax.tick_params(labelsize=7.5, colors=INK2)
    cb.outline.set_visible(False)
    fits = len(m["xs"]) <= 16 and len(m["ys"]) <= 24
    for j, r in enumerate(m["best"]):
        for i, b in enumerate(r):
            if b is not None and (st or {}).get("numbers", True) and fits:      # a number wider than its cell covers its neighbours
                rgba = im.cmap(im.norm(best[j, i] if by_goal else share[j, i]))      # dark on a light cell
                lum = 0.2126 * rgba[0] + 0.7152 * rgba[1] + 0.0722 * rgba[2]
                ax.text(i, j, _fmt(b), ha="center", va="center", fontsize=8, fontweight="bold",
                        color="#111" if lum > 0.55 else "white")
    if m.get("bestAt"):
        bi, bj = m["bestAt"]
        ax.text(bi + 0.42, bj + 0.38, "★", ha="right", va="top", fontsize=9, color="#ffb000")
    # SF-1: 224 values of Kp under one axis were a black smear - as many names as there is room for, the first and evenly on
    wide, tall = fig.get_size_inches()
    for vals, put, room in ((m["xs"], ax.set_xticks, wide * 0.8 * 72 / 34), (m["ys"], ax.set_yticks, tall * 0.75 * 72 / 14)):
        step = max(1, int(np.ceil(len(vals) / max(room, 1))))
        at = list(range(0, len(vals), step))
        put(at, [_fmt(vals[i]) for i in at], fontsize=8)
    ax.set_xlabel(_bidi(m["x"]), fontsize=9, color=INK2); ax.set_ylabel(_bidi(m["y"]), fontsize=9, color=INK2)
    for k in ax.spines.values():                     # R48-C3: no heavy frame - the Across charts' look
        k.set_visible(False)
    ax.tick_params(colors=INK2, length=0)
    fig.tight_layout()
    return fig


def _png(fig) -> bytes:
    from app import live_figure
    if live_figure.capturing():                  # R48-C3: the page's live copy, as the Across charts (live_figure)
        return live_figure.capture(fig)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor="white")
    _pyplot().close(fig)
    return buf.getvalue()


def _live(png: bytes, make) -> bytes:
    """The picture for PDF and Word; the report page draws `make` live in its place (app/live_figure.py)."""
    from app import live_figure
    live_figure.register(png, lambda: _png(make()))
    return png


def maps_of(p, req: Dict) -> List[Dict]:
    """The maps of the report: `maps` [{x, y, rest}] (S05: every map on screen), else mapX / mapY."""
    maps = req.get("maps")
    if maps is None:
        maps = [{"x": req.get("mapX"), "y": req.get("mapY"), "rest": "all"}]
    return [m for m in maps if isinstance(m.get("x"), str) and isinstance(m.get("y"), str)
            and m["x"] in p.params and m["y"] in p.params and m["x"] != m["y"]]


def figures(p, q: Dict, a: Dict, req: Dict) -> List[Tuple[str, str, bytes]]:
    """The figures asked for, in order, as (key, title, PNG); none (and no error) without matplotlib. A chart that
    cannot be drawn comes as (key, the sentence saying so, b"") - the formats write the line where the picture would be."""
    inc = req.get("include") or {}
    out: List[Tuple[str, str, bytes]] = []
    labels = req.get("labels") or {}
    st = style_of(req)
    try:
        if inc.get("plot", True):
            par = _png(fig_parallel(a, req.get("axes") or [], labels, req.get("shown")))
            if len(a["data"]["#holds"]) <= 3000:         # a line per set in the page: past that the picture only
                par = _live(par, lambda: fig_parallel(a, req.get("axes") or [], labels, req.get("shown")))
            out.append(("plot", labels.get("#plot", ""), par))
        its = req.get("iterations") or []
        if inc.get("iterations", True) and len(its) >= 2:
            out.append(("iterations", labels.get("#itTitle", ""), _live(_png(fig_iterations(its, labels)), lambda: fig_iterations(its, labels))))
        if inc.get("map", True):
            for k, mp in enumerate(maps_of(p, req)):
                m = sweep.map_for(p, a, q, mp["x"], mp["y"], mp.get("rest") or "all")
                color = "goal" if m.get("goal") and not q.get("conditions") else mp.get("color") or "share"            # (no limit: no share within one)
                if color == "share" and not q.get("conditions"):
                    continue
                at = ", ".join(f"{c} = {_fmt(v)}" for c, v in (m.get("fixed") or {}).items())
                title = f"{labels.get('#mapTitle', '')}: {mp['x']} × {mp['y']}" + (f" ({labels.get('#mapAt', 'at')} {at})" if at else "")
                out.append((f"map{k}", title, _live(_png(fig_map(m, color, labels, st)), lambda m=m, color=color: fig_map(m, color, labels, st))))
        if inc.get("points", True):
            for k, sp in enumerate(req.get("scatters") or []):
                x, y = sp.get("x"), sp.get("y")
                if x in a["data"] and y in a["data"]:
                    title = f"{labels.get('#pointsTitle', '')}: {labels.get(y, y)} / {labels.get(x, x)}"
                    try:                                  # one chart that cannot be drawn must not take the report down
                        out.append((f"points{k}", title, _live(_png(fig_scatter(a, x, y, labels, st, req.get("colorBy"))),
                                                                lambda x=x, y=y: fig_scatter(a, x, y, labels, st, req.get("colorBy")))))
                    except ReportNeedsExtra:
                        raise
                    except Exception as e:                # said in the report, in its place: nothing is left out silently
                        msg = (labels.get("#pointsFailed") or "This chart could not be drawn: {cols} ({why})") \
                            .replace("{cols}", f"{labels.get(y, y)} / {labels.get(x, x)}").replace("{why}", str(e) or type(e).__name__)
                        out.append((f"points{k}", msg, b""))            # no picture: the line is the title
        if inc.get("contour", True):
            for k, cs in enumerate(req.get("contours") or []):
                x, y, z = cs.get("x"), cs.get("y"), cs.get("z")
                if not all(c in a["data"] for c in (x, y, z)):
                    continue
                title = (labels.get("#contourTitle") or "Contours: {z} over {x} and {y}") \
                    .replace("{z}", labels.get(z, z)).replace("{x}", labels.get(x, x)).replace("{y}", labels.get(y, y))
                try:                                      # as the points: one chart that cannot be drawn is said in its place
                    out.append((f"contour{k}", title, _live(_png(fig_contour(a, cs, labels, list(p.params))),
                                                             lambda cs=cs: fig_contour(a, cs, labels, list(p.params)))))
                except ReportNeedsExtra:
                    raise
                except Exception as e:
                    msg = (labels.get("#pointsFailed") or "This chart could not be drawn: {cols} ({why})") \
                        .replace("{cols}", title).replace("{why}", str(e) or type(e).__name__)
                    out.append((f"contour{k}", msg, b""))
    except ReportNeedsExtra:
        if req.get("format") in ("docx", "pdf"):
            raise
    return out


# ----------------------------------------------------------------------------- formats
def build(p, q: Dict, a: Dict, req: Dict) -> str:
    fmt, path = req["format"], req["path"]
    if fmt == "csv":
        return _csv(a, req, path)
    if fmt == "plot":                                  # the parallel plot alone, to play with
        if req.get("only") is not None:                # S14: only these sets (the table's, those that hold...)
            n = len(a["data"]["#holds"])
            keep = [int(i) for i in req["only"] if 0 <= int(i) < n]
            a = {**a, "data": {k: np.asarray(v)[keep] for k, v in a["data"].items()}}
        with open(path, "w", encoding="utf-8") as f:
            f.write(_html(a, {**req, "sections": [], "summary": [], "notes": "", "plotOnly": True}, []))
        return path
    figs = figures(p, q, a, req)
    if fmt == "html":
        with open(path, "w", encoding="utf-8") as f:
            f.write(_html(a, req, figs))
    elif fmt == "docx":
        _docx(a, req, figs, path)
    elif fmt == "pdf":
        _pdf(a, req, figs, path)
    else:
        raise ValueError(f"Unknown format: {fmt}")
    return path


def _csv(a: Dict, req: Dict, path: str) -> str:
    labels = req.get("labels") or {}
    names = [m["name"] for m in a["columns"] if m["name"] not in ("#complete",)]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow([labels.get(n, n) for n in names])
        for i in rows_of(a, req):
            w.writerow(["" if (isinstance(v := _value(a, n, i), float) and not np.isfinite(v)) else v for n in names])
    return path


def _sections(req: Dict) -> List[Dict]:
    return [s for s in (req.get("sections") or []) if s.get("items") or s.get("text")]


def _docx(a: Dict, req: Dict, figs: List[Tuple[str, str, bytes]], path: str):
    try:
        import docx  # noqa: F401
    except ImportError:
        raise ReportNeedsExtra(missing("Word reports", "reports")) from None
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches
    rtl = req.get("lang") == "he"
    L = req.get("labels") or {}
    doc = Document()

    def r(par):
        if rtl:
            ppr = par._p.get_or_add_pPr()
            b = OxmlElement("w:bidi"); b.set(qn("w:val"), "1"); ppr.append(b)
            par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            for run in par.runs:
                rt = OxmlElement("w:rtl"); rt.set(qn("w:val"), "1"); run._r.get_or_add_rPr().append(rt)
        return par

    def tbl(head, rows):
        t = doc.add_table(rows=1, cols=max(1, len(head)))
        t.style = "Light Grid Accent 1"
        if rtl:
            tp = t._tbl.tblPr; bv = OxmlElement("w:bidiVisual"); bv.set(qn("w:val"), "1"); tp.append(bv)
        for c, h in enumerate(head):
            t.rows[0].cells[c].text = str(h)
        for row in rows:
            cells = t.add_row().cells
            for c, v in enumerate(row):
                cells[c].text = str(v)

    r(doc.add_heading(req.get("title") or "Sweeps", 0))
    r(doc.add_paragraph(f"{req.get('subtitle', '')} · {datetime.now().strftime('%Y-%m-%d %H:%M')}"))
    for para in (req.get("notes") or "").split("\n"):
        if para.strip():
            r(doc.add_paragraph(para))
    r(doc.add_heading(L.get("#answer", "Answer"), 1))
    tbl([L.get("#what", ""), L.get("#value", "")], req.get("summary") or [])
    for sec in _sections(req):
        r(doc.add_heading(str(sec.get("title") or ""), 1))
        for it in sec.get("items") or []:
            r(doc.add_paragraph(str(it), style="List Bullet"))
    for _key, title, png in figs:
        if not png:
            r(doc.add_paragraph(title)); continue
        r(doc.add_heading(title, 1))
        doc.add_picture(io.BytesIO(png), width=Inches(6.5))
    if (req.get("include") or {}).get("table", True):
        head, rows = table(a, req.get("columns") or [], L, req.get("top") or 25, rows_of(a, req))
        r(doc.add_heading(L.get("#best", "Best"), 1))
        tbl(head, rows)
    doc.save(path)


def _pdf(a: Dict, req: Dict, figs: List[Tuple[str, str, bytes]], path: str):
    plt = _pyplot()
    from matplotlib.backends.backend_pdf import PdfPages
    import matplotlib.image as mpimg
    rtl = req.get("lang") == "he"
    L = req.get("labels") or {}
    X, ha = (0.92, "right") if rtl else (0.08, "left")

    def text_page(lines: List[tuple]):
        fig = plt.figure(figsize=(8.27, 11.69))
        y = 0.94
        for size, s in lines:
            if y < 0.06:
                pdf.savefig(fig); plt.close(fig); fig = plt.figure(figsize=(8.27, 11.69)); y = 0.94
            fig.text(X, y, _bidi(s), ha=ha, va="top", fontsize=size, wrap=True)
            y -= 0.012 * size / 6 + 0.012
        pdf.savefig(fig); plt.close(fig)

    with PdfPages(path) as pdf:
        lines: List[Tuple[float, str]] = [(18, req.get("title") or "Sweeps"), (9, f"{req.get('subtitle', '')} · {datetime.now().strftime('%Y-%m-%d %H:%M')}")]
        lines += [(10, x) for x in (req.get("notes") or "").split("\n") if x.strip()]
        lines += [(13, L.get("#answer", "Answer"))] + [(10, f"{k}: {v}") for k, v in (req.get("summary") or [])]
        for sec in _sections(req):
            lines += [(13, str(sec.get("title") or ""))] + [(9.5, f"•  {it}") for it in sec.get("items") or []]
        text_page(lines)
        for _key, title, png in figs:
            fig = plt.figure(figsize=(11.69, 8.27))
            fig.text(X, 0.95, _bidi(title), ha=ha, fontsize=14 if png else 11)
            if not png:
                pdf.savefig(fig); plt.close(fig); continue
            ax = fig.add_axes([0.04, 0.05, 0.92, 0.85]); ax.axis("off")
            ax.imshow(mpimg.imread(io.BytesIO(png), format="png"))
            pdf.savefig(fig); plt.close(fig)
        if (req.get("include") or {}).get("table", True):
            head, rows = table(a, req.get("columns") or [], L, req.get("top") or 25, rows_of(a, req))
            for start in range(0, max(1, len(rows)), 30):
                fig = plt.figure(figsize=(11.69, 8.27))
                fig.text(X, 0.95, _bidi(L.get("#best", "Best")), ha=ha, fontsize=14)
                ax = fig.add_axes([0.03, 0.04, 0.94, 0.86]); ax.axis("off")
                part = rows[start:start + 30] or [["–"] * len(head)]
                t = ax.table(cellText=part, colLabels=[_bidi(h) for h in head], loc="upper center", cellLoc="center")
                t.auto_set_font_size(False); t.set_fontsize(7); t.scale(1, 1.25)
                pdf.savefig(fig); plt.close(fig)


# ----------------------------------------------------------------------------- interactive HTML
def _col_json(a: Dict, name: str) -> Dict:
    v = np.asarray(a["data"][name])
    if v.dtype.kind in "fiu":
        f = v.astype(float)
        return {"kind": "num", "v": [None if not np.isfinite(x) else round(float(x), 6) for x in f]}
    labels = sorted({str(x) for x in v})
    try:
        labels = sorted(labels, key=float)
    except ValueError:
        pass
    at = {x: i for i, x in enumerate(labels)}
    return {"kind": "cat", "labels": labels, "v": [at[str(x)] for x in v]}


def init_view(a: Dict, view: Dict) -> Dict:
    """The plot as it was on screen, for the page to start from: the colour column, the filters (a
    category's values as its labels' places) and the zoom."""
    view = view or {}
    filters: Dict[str, List[List[float]]] = {}
    for name, f in (view.get("filters") or {}).items():
        if name not in a["data"] or not isinstance(f, dict):
            continue
        c = _col_json(a, name)
        if f.get("kind") == "ranges":
            filters[name] = [[float(lo), float(hi)] for lo, hi in f.get("ranges") or []]
        elif f.get("kind") == "values":
            if c["kind"] == "cat":
                at = {x: i for i, x in enumerate(c["labels"])}
                filters[name] = [[at[str(v)], at[str(v)]] for v in f.get("values") or [] if str(v) in at]
            else:
                filters[name] = [[float(v), float(v)] for v in f.get("values") or [] if isinstance(v, (int, float))]
    color = view.get("colorBy")
    z = view.get("zoom") or {}
    return {"filters": filters, "colorBy": color if color in a["data"] else None,
            "zoom": {"k": float(z.get("k", 1)), "x": float(z.get("x", 0)), "y": float(z.get("y", 0))}}


def _esc(s: str) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def plot_data(df, names: List[str]) -> Dict:
    """Runs (rows of the table) in the shape `_html` draws: for the plot of the raw results."""
    import pandas as pd
    d = {n: df[n].to_numpy() if pd.api.types.is_numeric_dtype(df[n]) else df[n].astype(str).to_numpy() for n in names}
    n = len(df)
    d["#holds"] = np.ones(n); d["#rank"] = np.full(n, np.nan)
    return {"columns": [{"name": x} for x in names + ["#holds", "#rank"]], "data": d}


def _html(a: Dict, req: Dict, figs: List[Tuple[str, str, bytes]]) -> str:
    L = req.get("labels") or {}
    lang = req.get("lang", "en")
    names = [m["name"] for m in a["columns"] if m["name"] not in ("#complete", "#partial")]
    data = {"cols": {n: {**_col_json(a, n), "label": L.get(n, n)} for n in names},
            "axes": [x for x in (req.get("axes") or []) if x in a["data"]],
            "table": [c for c in (req.get("columns") or []) if c in a["data"]],
            "rows": rows_of(a, req) if req.get("rows") is not None else None,
            "n": int(len(a["data"]["#holds"])), "ui": {k: L.get(k, k) for k in ("#shown", "#clear", "#hint", "#best", "#colour", "#holdsKey", "#resetZoom")},
            "init": req.get("init") or {}}
    sec = "".join(f"<h2>{_esc(s.get('title', ''))}</h2><ul>{''.join(f'<li>{_esc(x)}</li>' for x in s.get('items') or [])}</ul>"
                  for s in _sections(req))
    summary = "".join(f"<tr><td>{_esc(k)}</td><td>{_esc(v)}</td></tr>" for k, v in (req.get("summary") or []))
    imgs = "".join(f"<h2>{_esc(title)}</h2><img alt='' src='data:image/png;base64,{base64.b64encode(png).decode()}'>" if png else f"<p>{_esc(title)}</p>"
                   for k, title, png in figs if k != "plot")          # the plot itself is interactive
    notes = "".join(f"<p>{_esc(x)}</p>" for x in (req.get("notes") or "").split("\n") if x.strip())
    if req.get("plotOnly"):
        data["table"] = []
    page = _PAGE
    if req.get("plotOnly"):                            # no answer, no table: the plot and its filters
        page = page.replace("<h2>{{answer}}</h2><table>{{summary}}</table>", "").replace("<h2>{{best}}</h2><div id=\"tw\"><table id=\"tb\"></table></div>", "<table id=\"tb\" hidden></table>")
    return (page.replace("{{lang}}", lang).replace("{{dir}}", "rtl" if lang == "he" else "ltr")
            .replace("{{title}}", _esc(req.get("title") or "Sweeps"))
            .replace("{{subtitle}}", _esc(f"{req.get('subtitle', '')} · {datetime.now().strftime('%Y-%m-%d %H:%M')}"))
            .replace("{{notes}}", notes).replace("{{answer}}", _esc(L.get("#answer", "Answer"))).replace("{{summary}}", summary)
            .replace("{{plotTitle}}", _esc(L.get("#plot", ""))).replace("{{sections}}", sec).replace("{{images}}", imgs)
            .replace("{{best}}", _esc(L.get("#best", "")))
            .replace("{{data}}", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))


_PAGE = r"""<!doctype html><html lang="{{lang}}" dir="{{dir}}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{title}}</title><style>
body{font-family:system-ui,"Segoe UI",sans-serif;margin:28px auto;max-width:1200px;padding:0 20px;color:#1f2328}
h1{margin:0 0 4px}h2{margin:28px 0 8px;font-size:1.15rem}.muted{color:#667}
table{border-collapse:collapse;font-size:13px}th,td{border-bottom:1px solid #e3e6ea;padding:5px 9px;text-align:start;white-space:nowrap}
th{background:#f4f6f8;position:sticky;top:0}td.n{text-align:end;font-variant-numeric:tabular-nums}
.ok{color:#1a7f37}.bad{color:#c62828}img{max-width:100%;border:1px solid #e3e6ea;border-radius:8px}
#wrap{position:relative;border:1px solid #e3e6ea;border-radius:8px}canvas{display:block;width:100%;cursor:crosshair}
.ax{position:absolute;top:6px;transform:translateX(-50%);font-size:12px;border:1px solid transparent;border-radius:5px;background:#fff;
padding:1px 6px;cursor:pointer;max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;unicode-bidi:plaintext}
.ax:hover{border-color:#ccd}.ax.on{color:#e8961e}.bar{display:flex;gap:12px;align-items:center;margin:8px 0;flex-wrap:wrap}
button.b{border:1px solid #ccd;background:#fff;border-radius:6px;padding:4px 10px;cursor:pointer}
#tw{max-height:460px;overflow:auto;border:1px solid #e3e6ea;border-radius:8px}
</style></head><body>
<h1>{{title}}</h1><p class="muted">{{subtitle}}</p>{{notes}}
<h2>{{answer}}</h2><table>{{summary}}</table>
{{sections}}
<h2>{{plotTitle}}</h2>
<div class="bar"><span id="count" class="muted"></span><button class="b" id="clear"></button><span class="muted" id="hint"></span><span id="key"></span>
<span style="flex:1"></span><button class="b" id="zin" aria-label="+">+</button><button class="b" id="zout" aria-label="-">&minus;</button><button class="b" id="zreset"></button></div>
<div id="wrap"><canvas id="cv" height="420"></canvas></div>
<h2>{{best}}</h2><div id="tw"><table id="tb"></table></div>
{{images}}
<script>
const D={{data}};
const cv=document.getElementById('cv'),wrap=document.getElementById('wrap'),ctx=cv.getContext('2d');
const T=40,B=34,PX=60,H=420,N=D.n;let W=900,filters={},colorBy='#holds',brush=null,pan=null;
const I=D.init||{};if(I.filters)filters=JSON.parse(JSON.stringify(I.filters));if('colorBy' in I&&I.colorBy)colorBy=I.colorBy;
let Z=Object.assign({k:1,x:0,y:0},I.zoom||{});
const rtl=document.dir==='rtl';
document.getElementById('clear').textContent=D.ui['#clear'];document.getElementById('hint').textContent=D.ui['#hint'];
document.getElementById('zreset').textContent=D.ui['#resetZoom']||'Reset zoom';
function toPlot(x,y){return[(x-Z.x)/Z.k,(y-Z.y)/Z.k]}
function zoomAt(f,x,y){const k=Math.max(1,Math.min(40,Z.k*f));Z.x=x-(x-Z.x)*k/Z.k;Z.y=y-(y-Z.y)*k/Z.k;Z.k=k;if(k===1){Z.x=0;Z.y=0}draw()}
function col(n){return D.cols[n]}
const RG={};function range(n){if(RG[n])return RG[n];let lo=Infinity,hi=-Infinity;for(const v of col(n).v)if(v!=null){if(v<lo)lo=v;if(v>hi)hi=v}if(!(hi>lo)){lo-=1;hi+=1}return RG[n]=[lo,hi]}
function scale(n){const c=col(n);if(c.kind==='cat'){const k=c.labels.length;return v=>v==null?NaN:(v+.5)/k}const[lo,hi]=range(n);return v=>v==null?NaN:(v-lo)/(hi-lo)}
function inv(n,t){const[lo,hi]=range(n);return lo+t*(hi-lo)}
function keeps(i){for(const n in filters){const v=col(n).v[i];if(v==null)return false;if(!filters[n].some(([a,b])=>v>=a&&v<=b))return false}return true}
function ax(i){const k=D.axes.length;return k<2?W/2:PX+i*(W-2*PX)/(k-1)}
function ramp(t){const S=[[68,1,84],[59,82,139],[33,145,140],[94,201,98],[253,231,37]];if(!isFinite(t))return'#999';const x=Math.max(0,Math.min(1,t))*4,i=Math.min(3,Math.floor(x)),f=x-i;return'rgb('+S[i].map((a,k)=>Math.round(a+(S[i+1][k]-a)*f)).join(',')+')'}
const PAL=['#2f6fd0','#e8961e','#8e5cd9','#1a9e6a','#d64550','#2bb0b8','#b08a2e'];
function colour(i){if(!colorBy)return'#e8961e';const c=col(colorBy),v=c.v[i];if(colorBy==='#holds'||colorBy==='#pareto')return v===1?'#e8961e':'#8a96a6';
 if(c.kind==='cat')return v==null?'#999':PAL[v%PAL.length];return ramp(scale(colorBy)(v))}
// the lines in two layers (left out, kept) drawn a few ms a frame in a shuffled order, put together under the
// axes, filters and the brush - which alone are redrawn while a brush is dragged (1.29, as in the app)
const ORD=new Int32Array(N);for(let i=0;i<N;i++)ORD[i]=i;{let s=1;for(let i=N-1;i>0;i--){s=(Math.imul(s,1664525)+1013904223)>>>0;const j=s%(i+1),t=ORD[i];ORD[i]=ORD[j];ORD[j]=t}}
let keep=new Uint8Array(N),shown=0,lay=[],job=0;
function refilter(){shown=0;for(let i=0;i<N;i++){keep[i]=keeps(i)?1:0;shown+=keep[i]}
 document.getElementById('count').textContent=D.ui['#shown'].replace('{n}',shown).replace('{of}',N);rows(keep);layers()}
function layers(){const my=++job;W=wrap.clientWidth;const LD=N>20000?1:(window.devicePixelRatio||1),h=H-T-B;
 const mk=()=>{const c=document.createElement('canvas');c.width=Math.round(W*LD);c.height=Math.round(H*LD);const x=c.getContext('2d');x.setTransform(LD*Z.k,0,0,LD*Z.k,LD*Z.x,LD*Z.y);return[c,x]};
 const[bc,bx]=mk(),[fc,fx]=mk();lay=[bc,fc];
 const sc=D.axes.map(scale),xs=D.axes.map((_,k)=>ax(k)),vs=D.axes.map(n=>col(n).v);
 const yy=(k,i)=>{const t=sc[k](vs[k][i]);return isFinite(t)?T+(1-t)*h:H-10};
 bx.globalAlpha=N-shown>60000?.07:.15;fx.globalAlpha=shown>100000?.06:shown>20000?.12:shown>3000?.3:shown>300?.55:.85;
 const bk=new Map(),out=[];for(const i of ORD){if(keep[i]){const c=colour(i);let b=bk.get(c);if(!b)bk.set(c,b=[]);b.push(i)}else out.push(i)}
 const ps=[[bx,'#ccd',out],...[...bk].map(([c,r])=>[fx,c,r])];let p=0,at=0;cv.dataset.drawing='1';
 const step=()=>{if(my!==job)return;const t0=performance.now();
  while(p<ps.length){const[x,c,r]=ps[p];if(at>=r.length){p++;at=0;continue}x.strokeStyle=c;x.beginPath();const e=Math.min(r.length,at+500);
   for(let j=at;j<e;j++){const i=r[j];x.moveTo(xs[0],yy(0,i));for(let k=1;k<xs.length;k++)x.lineTo(xs[k],yy(k,i))}
   x.stroke();x.getImageData(0,0,1,1);at=e;if(performance.now()-t0>8)break}
  if(p>=ps.length)cv.dataset.drawing='0';show();if(p<ps.length)requestAnimationFrame(step)};
 if(D.axes.length>1)step();else{cv.dataset.drawing='0';show()}}
function show(){const dpr=window.devicePixelRatio||1,w=Math.round(W*dpr),hh=Math.round(H*dpr);if(cv.width!==w||cv.height!==hh){cv.width=w;cv.height=hh}cv.style.height=H+'px';
 ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,w,hh);for(const l of lay)ctx.drawImage(l,0,0,w,hh);
 ctx.setTransform(dpr*Z.k,0,0,dpr*Z.k,dpr*Z.x,dpr*Z.y);
 const h=H-T-B,sc=D.axes.map(scale);
 ctx.globalAlpha=1;ctx.font='11px system-ui';ctx.fillStyle='#667';
 D.axes.forEach((n,k)=>{const x=ax(k);ctx.strokeStyle='#889';ctx.beginPath();ctx.moveTo(x,T);ctx.lineTo(x,T+h);ctx.stroke();const c=col(n);ctx.textAlign='right';
  if(c.kind==='cat')c.labels.forEach((l,j)=>ctx.fillText(l,x-4,T+(1-(j+.5)/c.labels.length)*h+4));else{ctx.fillText(fmt(inv(n,1)),x-4,T+8);ctx.fillText(fmt(inv(n,0)),x-4,T+h)}
  (filters[n]||[]).forEach(([a,b])=>{const s=sc[k];const y1=T+(1-s(a))*h,y2=T+(1-s(b))*h;ctx.fillStyle='rgba(232,150,30,.25)';ctx.fillRect(x-6,Math.min(y1,y2),12,Math.abs(y2-y1)||2);ctx.fillStyle='#667'});
  if(brush&&brush.k===k){ctx.fillStyle='rgba(47,111,208,.25)';ctx.fillRect(x-7,Math.min(brush.y0,brush.y1),14,Math.abs(brush.y1-brush.y0));ctx.fillStyle='#667'}});
 names()}
const draw=layers;
function fmt(v){if(v==null||!isFinite(v))return'–';const a=Math.abs(v);return a&&(a>=1e6||a<1e-3)?v.toExponential(2):String(+v.toPrecision(4))}
function names(){wrap.querySelectorAll('.ax').forEach(e=>e.remove());D.axes.forEach((n,k)=>{const b=document.createElement('button');b.className='ax'+(colorBy===n?' on':'');b.textContent=col(n).label;b.title=D.ui['#colour'];
 b.style.left=(Z.x+ax(k)*Z.k)+'px';b.onclick=()=>{colorBy=colorBy===n?'#holds':n;layers()};wrap.appendChild(b)})}
function cell(n,i){const c=col(n),v=c.v[i];if(n==='#holds')return v===1?'<td class="ok">✓</td>':'<td class="bad">✗</td>';if(c.kind==='cat')return'<td>'+(v==null?'–':c.labels[v])+'</td>';return'<td class="n">'+fmt(v)+'</td>'}
function rows(keep){const r=D.cols['#rank'].v;let idx=[];
 if(D.rows)idx=D.rows.filter(i=>keep[i]);else{for(let i=0;i<N;i++)if(keep[i])idx.push(i);
 idx.sort((a,b)=>(r[a]??1e18)-(r[b]??1e18)||D.cols['#holds'].v[b]-D.cols['#holds'].v[a])}
 const cols=D.table.includes('#holds')?D.table:[...D.table,'#holds'];document.getElementById('tb').innerHTML='<tr>'+cols.map(n=>'<th>'+col(n).label+'</th>').join('')+'</tr>'+idx.slice(0,300).map(i=>'<tr>'+cols.map(n=>cell(n,i)).join('')+'</tr>').join('')}
cv.onpointerdown=e=>{const r=cv.getBoundingClientRect(),[x,y]=toPlot(e.clientX-r.left,e.clientY-r.top);for(let k=0;k<D.axes.length;k++)if(Math.abs(x-ax(k))<12/Z.k){brush={k,y0:y,y1:y,add:e.shiftKey};cv.setPointerCapture(e.pointerId);return}
 if(Z.k>1){pan={x0:e.clientX,y0:e.clientY,zx:Z.x,zy:Z.y};cv.setPointerCapture(e.pointerId)}};
cv.onpointermove=e=>{if(pan){Z.x=pan.zx+e.clientX-pan.x0;Z.y=pan.zy+e.clientY-pan.y0;draw();return}if(!brush)return;const r=cv.getBoundingClientRect();brush.y1=Math.max(T,Math.min(H-B,toPlot(0,e.clientY-r.top)[1]));show()};
cv.onpointerup=()=>{if(pan){pan=null;return}if(!brush)return;const b=brush;brush=null;const n=D.axes[b.k],h=H-T-B;if(Math.abs(b.y1-b.y0)<3){delete filters[n];refilter();return}
 const t0=1-(Math.min(b.y0,b.y1)-T)/h,t1=1-(Math.max(b.y0,b.y1)-T)/h,c=col(n);let rg;
 if(c.kind==='cat'){const k=c.labels.length;const lo=Math.ceil(t1*k-.5),hi=Math.floor(t0*k-.5);rg=[lo,hi]}else rg=[inv(n,t1),inv(n,t0)];
 filters[n]=b.add&&filters[n]?[...filters[n],rg]:[rg];refilter()};
document.getElementById('clear').onclick=()=>{filters={};refilter()};window.onresize=layers;
cv.addEventListener('wheel',e=>{e.preventDefault();const r=cv.getBoundingClientRect();zoomAt(e.deltaY<0?1.2:1/1.2,e.clientX-r.left,e.clientY-r.top)},{passive:false});
document.getElementById('zin').onclick=()=>zoomAt(1.25,W/2,H/2);document.getElementById('zout').onclick=()=>zoomAt(0.8,W/2,H/2);
document.getElementById('zreset').onclick=()=>{Z={k:1,x:0,y:0};layers()};refilter();
</script></body></html>"""
