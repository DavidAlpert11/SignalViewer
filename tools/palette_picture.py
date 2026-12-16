"""
MR1: a picture of the line / recording palette on the light and the dark plot - for the owner to look at.

    python tools/palette_picture.py [--out docs/dev]

Reads the palette from backend/app/store.py (FILE_COLORS - the same list as frontend store/model.ts TRACE_COLORS) and
writes palette_light.png and palette_dark.png: per colour its recording tag (A, B, ...), its hex, a line 2 px wide
as the plots draw it, and the same line dotted / dash-dot / long-dashed (the styles of a plot of several recordings).
The backgrounds and axis colours are the plots' (frontend components/chartUtil.ts PLOT_THEME). A colour is drawn as
the app draws it: chartUtil.ink() keeps 3:1 against the background, repeated here.
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "backend"))

THEMES = {"light": {"bg": "#ffffff", "axis": "#5a6979", "text": "#1f2a36"},
          "dark": {"bg": "#0b1016", "axis": "#8796a8", "text": "#d9e1ea"}}
STYLES = [("solid", "-"), ("dot", (0, (1.5, 3))), ("dash-dot", (0, (6, 3, 1.5, 3))), ("long dash", (0, (8, 2.5)))]


def _lum(h: str) -> float:
    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def ink(color: str, bg: str) -> str:
    """chartUtil.ink(): mixed toward white (dark plot) or black (light plot) until 3:1 against the plot."""
    toward = "#ffffff" if _lum(bg) < 0.5 else "#000000"
    out, f = color, 0.08
    while contrast(out, bg) < 3 and f <= 1:
        c = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
        t = [int(toward[i:i + 2], 16) for i in (1, 3, 5)]
        out = "#" + "".join("%02x" % round(x + (y - x) * f) for x, y in zip(c, t))
        f += 0.08
    return out


def draw(colors, theme: str, path: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from app.store import _tags_upto
    th = THEMES[theme]
    tags = _tags_upto(len(colors))
    fig, ax = plt.subplots(figsize=(9, 0.5 * len(colors) + 0.9), dpi=110)
    fig.patch.set_facecolor(th["bg"])
    ax.set_facecolor(th["bg"])
    x = np.linspace(0, 1, 200)
    for i, c in enumerate(colors):
        y = len(colors) - i
        shown = ink(c, th["bg"])
        ax.text(-0.02, y, tags[i], ha="right", va="center", color=th["text"], fontsize=10, fontweight="bold")
        ax.add_patch(plt.Rectangle((0.0, y - 0.18), 0.05, 0.36, color=shown))
        ax.text(0.07, y, c, ha="left", va="center", color=th["text"], fontsize=9, family="monospace")
        for k, (_, ls) in enumerate(STYLES):
            x0 = 0.25 + k * 0.19
            ax.plot(x0 + 0.16 * x, y + 0.22 * np.sin(x * 9 + i), color=shown, linewidth=2, linestyle=ls)
    for k, (name, _) in enumerate(STYLES):
        ax.text(0.33 + k * 0.19, len(colors) + 0.75, name, ha="center", va="center", color=th["axis"], fontsize=9)
    ax.set_xlim(-0.06, 1.02)
    ax.set_ylim(0.4, len(colors) + 1.1)
    ax.axis("off")
    ax.set_title("Signal Viewer palette - %s plot (recording A, B, ... / a new signal name in this order)" % theme,
                 color=th["text"], fontsize=10, loc="left")
    fig.savefig(path, facecolor=th["bg"], bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=os.path.join(HERE, "..", "docs", "dev"))
    a = ap.parse_args()
    from app.store import FILE_COLORS
    for theme in THEMES:
        p = os.path.join(a.out, "palette_%s.png" % theme)
        draw(FILE_COLORS, theme, p)
        print(p)


if __name__ == "__main__":
    main()
