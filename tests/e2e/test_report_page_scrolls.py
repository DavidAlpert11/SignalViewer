"""GEN round 5, D12: the wheel over a plot of a written report goes on down the page - also of a report with a scene and a time bar in it (it zoomed the
plot out and held the page, though the hint says Ctrl + wheel); with Ctrl it zooms.

    python -m pytest tests/e2e/test_report_page_scrolls.py -q
"""
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.join(ROOT, "tools", "recordings"))


def test_the_wheel_over_a_plot_scrolls_the_page_and_with_ctrl_it_zooms(browser, tmp_path):
    import variants
    from app import autoreport, reportdoc
    from app.reportparts import scan
    from app.store import Store
    csv, out = str(tmp_path / "sortie.csv"), str(tmp_path / "r.html")
    variants.faulty(2)[3].iloc[::4].to_csv(csv, index=False, float_format="%.6f")
    s = Store()
    rid = s.open_file(csv).id
    body, items, _ = autoreport.prepare(s, autoreport.ready_text("auto", scan(s, [rid]), "en"), [rid], "en")
    req = {"title": "", "lang": "en", "theme": "light", "text": body, "items": items, "notes": [], "assets": {}, "replay": {"t": 10.0, "extent": [0, 200], "events": [], "compact": False}}      # (as the app saves it)
    with open(out, "w", encoding="utf-8") as f:
        f.write(reportdoc.build_doc(s, req, "html", out))
    pg = browser.new_page(viewport={"width": 1100, "height": 700})
    pg.goto("file://" + out)
    plot = pg.locator(".uplot .u-over").first
    plot.evaluate("(e) => e.scrollIntoView({ block: 'center' })")
    pg.wait_for_timeout(300)
    pg.wait_for_timeout(800)
    text = "() => document.querySelector('.uplot canvas').toDataURL()"
    was, top = pg.evaluate(text), pg.evaluate("scrollY")
    r = plot.bounding_box()
    pg.mouse.move(r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
    pg.mouse.wheel(0, 150)
    pg.wait_for_function("(y) => scrollY > y", arg=top, timeout=5000)
    pg.wait_for_timeout(300)
    assert (pg.evaluate(text) == was) is True, "the wheel alone zoomed the plot"
    plot.evaluate("(e) => e.scrollIntoView({ block: 'center' })")
    pg.wait_for_timeout(300)
    r = plot.bounding_box()
    pg.mouse.move(r["x"] + r["width"] / 2, r["y"] + r["height"] / 2)
    pg.keyboard.down("Control")
    pg.mouse.wheel(0, -150)
    pg.keyboard.up("Control")
    pg.wait_for_timeout(500)
    assert (pg.evaluate(text) != was) is True            # the plot of a finding opens on its own stretch, and was held there
    pg.close()
