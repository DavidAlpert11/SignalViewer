"""TB3 / TB4 (owner, 2026-12-02: "plots like contourf with x-y-z, and a histogram - in Recordings too"): a histogram
plot of the signals' spread (bins, %, mean ± std in the legend) and filled contours of three signals; the Sweeps
pane of the same contours."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import PAINTED, S, env, open_files, pg, sig  # noqa: E402,F401


def _mode(pg, name):
    pg.locator(".plot.active .mode-btn").first.click()
    pg.locator(".menu.ctx button", has_text=name).first.click()


def test_histogram_plot(pg):
    open_files(pg, "run_a.csv")
    for n in ("Speed", "RPM"):
        sig(pg, n).click()
    _mode(pg, "Histogram")
    pg.wait_for_selector(".plot.active .hist-canvas[data-bins]")
    assert S(pg, "s.ws.tabs[0].plots[0].mode") == "hist"
    chip = pg.locator(".plot.active .legend .val").first                 # mean ± std · n= (every sample counted)
    pg.wait_for_function("(() => { const v = document.querySelector('.plot.active .val'); return v && v.textContent.includes('n='); })()")
    assert "±" in chip.inner_text()
    pg.locator(".plot.active select.hist-bins").select_option("20")
    pg.wait_for_selector(".plot.active .hist-canvas[data-bins='20']")
    pct = pg.locator(".plot.active .hist-pct")
    pct.click()
    assert pct.get_attribute("aria-pressed") == "true" and S(pg, "s.ws.tabs[0].plots[0].histNorm") == "pct"
    pg.wait_for_function(PAINTED, arg=".plot.active .hist-canvas canvas")
    pg.keyboard.press("Control+z")                                       # one step back: counts again
    pg.wait_for_function("!window.__sv.state().ws.tabs[0].plots[0].histNorm")


def test_contour_plot(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    _mode(pg, "Contours")
    pg.wait_for_selector(".plot.active .plot-empty:has-text('Add three signals')")   # X, Y, Z: two are not enough
    for n in ("RPM", "Gear"):
        sig(pg, n).click()
    pg.wait_for_function(PAINTED, arg=".plot.active .contour-wrap canvas")
    box = pg.locator(".plot.active .contour-wrap canvas").bounding_box()
    pg.mouse.move(box["x"] + box["width"] * 0.4, box["y"] + box["height"] * 0.5)
    pg.wait_for_selector(".plot.active .contour-hover")
    assert "Gear" in pg.locator(".plot.active .contour-hover").inner_text()
    pg.locator(".plot.active select.contour-levels").select_option("5")
    assert S(pg, "s.ws.tabs[0].plots[0].contourLevels") == 5


def test_engine_map_example(pg):
    """TB6: Help -> Examples -> the engine map: a tab of contours (fuel per kWh, the exhaust over RPM x throttle), a tab of
    histograms; the demo's line goes from the map to the spread."""
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="Examples").click()
    pg.locator(".menu.ctx.sub button", has_text="engine map").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.mode === 'contour'))", timeout=30000)
    assert S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots.map(p => p.mode).join()") == "contour,contour"
    pg.wait_for_function(PAINTED, arg=".plot .contour-wrap canvas")
    pg.locator(".demo-guide .btn", has_text="Show the spread").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots.every(p => p.mode === 'hist')")
    pg.wait_for_selector(".plot .hist-canvas[data-bins='50']")
