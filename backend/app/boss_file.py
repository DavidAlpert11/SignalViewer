"""The page for the boss (svcore/sweep/boss_page.py) as a file: HTML as it is; PDF - this very page printed by a browser of the
computer (Edge is on every Windows), and with none by the report's engine; Word by the report's engine. The last two take the
picture as a PNG made here from the page's own SVG, so nothing is drawn twice."""
import base64
import functools
import io
import logging
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

from app.common import atomic_path
from svcore.sweep.boss_page import H, W, Page

log = logging.getLogger("signalviewer")
EXTS = (".html", ".htm", ".pdf", ".docx")


def words(lang: str) -> Dict[str, str]:
    from app.report_words import WORDS
    return WORDS.get(lang) or WORDS["en"]


def write(page: Page, path: str) -> str:
    """The page into the file its ending says; how it was made: page | browser | report."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in EXTS:
        raise ValueError("The page is written as .html, .pdf or .docx.")
    with atomic_path(path) as tmp:
        if ext in (".html", ".htm"):
            with open(tmp, "w", encoding="utf-8", newline="\n") as f:
                f.write(page.html())
            return "page"
        if ext == ".pdf" and _printed(page, tmp):
            return "browser"
        from app.reportdoc import build_doc
        svg = page.svg()
        png = "data:image/png;base64," + base64.b64encode(raster(svg)).decode() if svg else ""
        build_doc(None, {"title": page.name, "lang": page.lang, "theme": "light", "text": page.markdown(png), "items": [], "notes": [], "assets": {}, "words": {}, "base": ""}, ext[1:], tmp)
    return "report"


def _printed(page: Page, out: str) -> bool:
    try:
        from signalviewer import browser
        with tempfile.TemporaryDirectory(prefix="sv-page-") as d:
            f, pdf = os.path.join(d, "page.html"), os.path.join(d, "page.pdf")
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(page.html())
            browser.print_pdf(f, pdf)
            with open(pdf, "rb") as a, open(out, "wb") as b:
                b.write(a.read())
        return True
    except (ImportError, OSError) as e:
        log.info("the page for the boss is made by the report's engine: %s", e)
        return False


# ------------------------------------------------------------------ the page's own SVG as a PNG

_RGBA = re.compile(r"rgba?\((\d+),(\d+),(\d+)(?:,([\d.]+))?\)")
_STEP = re.compile(r"([MLhvaz])([^MLhvaz]*)")


def _colour(v: Optional[str], opacity: float = 1.0) -> Any:
    if not v or v == "none":
        return "none"
    from matplotlib.colors import to_rgba
    m = _RGBA.match(v)
    r, g, b, a = (int(m[1]) / 255, int(m[2]) / 255, int(m[3]) / 255, float(m[4] or 1)) if m else to_rgba(v)
    return r, g, b, a * opacity


def _path(d: str) -> Tuple[List[Tuple[float, float]], List[int], List[Tuple[float, float]]]:
    """What boss_picture draws with: straight strokes, small cells, lone dots (their centres apart)."""
    from matplotlib.path import Path
    at, codes, dots = [], [], []                                    # type: Tuple[List[Tuple[float, float]], List[int], List[Tuple[float, float]]]
    x = y = 0.0
    if "a1.7" in d:
        return [], [], [(float(a) + 1.7, float(b)) for a, b in re.findall(r"M(-?[\d.]+) (-?[\d.]+)a", d)]
    for op, rest in _STEP.findall(d):
        v = [float(z) for z in rest.split()]
        if op == "z":
            at.append((x, y))
            codes.append(int(Path.CLOSEPOLY))
            continue
        x, y = (v[0], v[1]) if op in "ML" else (x + v[0], y) if op == "h" else (x, y + v[0])
        at.append((x, y))
        codes.append(int(Path.MOVETO if op == "M" else Path.LINETO))
    return at, codes, dots


@functools.lru_cache(maxsize=8)
def raster(svg: str, scale: int = 2) -> bytes:
    """The picture of the page as a PNG: only the shapes boss_picture writes."""
    from app.report import _bidi, _pyplot
    plt = _pyplot()
    from matplotlib import patheffects
    from matplotlib.patches import Circle, PathPatch, Rectangle
    from matplotlib.path import Path
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100 * scale)
    try:
        ax = fig.add_axes((0, 0, 1, 1))
        ax.set_xlim(0, W)
        ax.set_ylim(H, 0)
        ax.axis("off")
        pt = 0.72                                                      # px of the page -> points at 100 per inch
        z = 0

        def draw(el: ET.Element, turned: bool) -> None:
            nonlocal z
            g = el.attrib
            tag, z, o = el.tag.rsplit("}", 1)[-1], z + 1, float(g.get("opacity", 1))
            n = lambda k: float(g.get(k, 0))                            # noqa: E731
            style = {"facecolor": _colour(g.get("fill"), o), "edgecolor": _colour(g.get("stroke"), o), "linewidth": n("stroke-width") * pt if g.get("stroke") else 0, "zorder": z}
            if g.get("stroke-dasharray"):
                style["linestyle"] = (0, tuple(float(q) for q in g["stroke-dasharray"].split()))
            if tag in ("g", "svg"):
                for x in el:
                    draw(x, turned or "transform" in g)
            elif tag == "rect":
                ax.add_patch(Rectangle((n("x"), n("y")), n("width"), n("height"), **style))
            elif tag == "circle":
                ax.add_patch(Circle((n("cx"), n("cy")), n("r"), **style))
            elif tag == "line":
                ax.plot([n("x1"), n("x2")], [n("y1"), n("y2")], color=_colour(g.get("stroke")), linewidth=n("stroke-width") * pt, zorder=z)
            elif tag == "path":
                at, codes, dots = _path(g["d"])
                for dot in dots:
                    ax.add_patch(Circle(dot, 1.7, **style))
                if at:
                    if g.get("paint-order") == "stroke":                 # the edge under the face, as the page has it
                        ax.add_patch(PathPatch(Path(at, codes), joinstyle="round", **{**style, "facecolor": style["edgecolor"]}))
                        style["linewidth"] = 0
                    ax.add_patch(PathPatch(Path(at, codes), joinstyle="round", capstyle="round" if g.get("stroke-linecap") else "butt", **style))
            elif tag == "text":
                a = g.get("text-anchor", "start")
                a = {"start": "end", "end": "start"}.get(a, a) if g.get("direction") == "rtl" else a
                ax.text(n("x"), n("y"), _bidi(el.text or "", g.get("direction") == "rtl"), color=_colour(g.get("fill")), fontsize=n("font-size") * pt, ha={"start": "left", "end": "right"}.get(a, "center"), va="baseline",
                        fontweight="bold" if g.get("font-weight") else "normal", rotation=90 if turned else 0, zorder=z,
                        path_effects=[patheffects.withStroke(linewidth=4 * pt, foreground="white")] if g.get("stroke") else None)
        draw(ET.fromstring(svg), False)                                 # (our own text, a moment ago: nothing from outside)
        out = io.BytesIO()
        fig.savefig(out, format="png", facecolor="white")
        return out.getvalue()
    finally:
        plt.close(fig)
