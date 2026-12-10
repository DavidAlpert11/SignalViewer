"""REV A5 (review of 1.51.0): on a report's plot of a state, the names at its steps overlapped ("ALT_HOLD" under
"LOITER", 12 s apart on a 220 s plot). Each name now stays over its own stretch - cut with "…" or left out - and the
legend names the state at the cursor in full. The page alone (no app): made by report.build_plot_html."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
from app import report as R  # noqa: E402
from app.store import Store  # noqa: E402

pw = pytest.importorskip("playwright.sync_api")

# every text the plot's canvas draws, with where it starts and how wide it is
RECORD = """(() => { const f = CanvasRenderingContext2D.prototype.fillText; window.__drawn = [];
  CanvasRenderingContext2D.prototype.fillText = function (t, x, y) {
    window.__drawn.push({ t: String(t), x: x, w: this.measureText(t).width }); return f.apply(this, arguments); }; })()"""


@pytest.fixture()
def page_file(tmp_path):
    t = np.arange(0, 220, 0.1)
    mode = np.select([t < 34, t < 46, t < 60, t < 177], ["STABILIZE", "ALT_HOLD", "LOITER", "AUTO"], "RTL")
    with open(tmp_path / "modes.csv", "w") as f:
        f.write("Time,Mode\n" + "".join(f"{a:.1f},{m}\n" for a, m in zip(t, mode)))
    s = Store()
    rid = s.open_file(str(tmp_path / "modes.csv")).id
    spec = {"title": "Modes", "mode": "time", "range": None,
            "signals": [{"id": f"{rid}/Mode", "label": "Mode", "color": "#3D8BFD", "width": 1.5, "scale": 1, "offset": 0, "state": True, "tOffset": 0}]}
    p = tmp_path / "modes.html"
    p.write_text(R.build_plot_html(s, spec), encoding="utf-8")
    return p


def test_state_names_keep_to_their_stretch_and_the_legend_names_the_state(page_file):
    with pw.sync_playwright() as p:
        exe = os.environ.get("SV_CHROMIUM")
        b = p.chromium.launch(**({"executable_path": exe} if exe else {}))
        pg = b.new_page(viewport={"width": 1000, "height": 700})
        pg.add_init_script(RECORD)
        pg.goto(page_file.as_uri())
        pg.wait_for_function("window.__svPage && window.__svPage.plots()[0] && window.__svPage.plots()[0].u")
        pg.wait_for_function("window.__drawn.some(d => d.t === 'STABILIZE')")
        names = pg.evaluate("""() => { const seen = {}; return window.__drawn.filter(d => /^(STABILIZE|ALT|LOI|AUTO|RTL)/.test(d.t))
          .filter(d => (seen[d.t + d.x] ? false : (seen[d.t + d.x] = true))); }""")
        last = {}
        for d in names:                          # the last frame drawn: one of each start
            last[round(d["x"])] = d
        drawn = sorted(last.values(), key=lambda d: d["x"])
        texts = [d["t"] for d in drawn]
        assert "STABILIZE" in texts and "LOITER" in texts and "AUTO" in texts, texts
        assert "ALT_HOLD" not in texts and any(t.startswith("ALT") and t.endswith("…") for t in texts), texts
        assert all(a["x"] + a["w"] <= b2["x"] for a, b2 in zip(drawn, drawn[1:])), drawn
        # a click at 40 s (inside ALT_HOLD): the legend names it in full
        box = pg.locator(".plot .u-over").first.bounding_box()
        u = pg.evaluate("() => { const u = window.__svPage.plots()[0].u; return [u.scales.x.min, u.scales.x.max]; }")
        pg.mouse.click(box["x"] + box["width"] * (40 - u[0]) / (u[1] - u[0]), box["y"] + box["height"] / 2)
        pg.wait_for_function("document.querySelector('.plot .legend .val') && document.querySelector('.plot .legend .val').textContent === 'ALT_HOLD'")
        b.close()


def test_notes_are_drawn_on_the_html_plots(tmp_path):
    """B1 (limitations.md said: the HTML report lists the notes, it does not draw them): a note at a time is a dashed
    line with its text on the plot, a note over a range is shaded - as in the PDF and Word pictures."""
    t = np.arange(0, 100, 0.1)
    np.savetxt(tmp_path / "a.csv", np.c_[t, np.sin(t / 5)], delimiter=",", header="Time,A", comments="", fmt="%.4f")
    s = Store()
    rid = s.open_file(str(tmp_path / "a.csv")).id
    spec = {"title": "A", "mode": "time", "range": None, "notes": [{"t": 30, "text": "Gust here"}, {"t": 60, "t2": 80, "text": "Climb"}],
            "signals": [{"id": f"{rid}/A", "label": "A", "color": "#3D8BFD", "width": 1.5, "scale": 1, "offset": 0, "state": False, "tOffset": 0}]}
    page = tmp_path / "notes.html"
    page.write_text(R.build_plot_html(s, spec), encoding="utf-8")
    with pw.sync_playwright() as p:
        exe = os.environ.get("SV_CHROMIUM")
        b = p.chromium.launch(**({"executable_path": exe} if exe else {}))
        pg = b.new_page(viewport={"width": 1000, "height": 700})
        pg.add_init_script(RECORD)
        pg.goto(page.as_uri())
        pg.wait_for_function("window.__drawn.some(d => d.t === 'Gust here') && window.__drawn.some(d => d.t === 'Climb')")
        b.close()
