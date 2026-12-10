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
    """TB6 / EX: Help -> Examples -> an engine on a dyno: a tab of four contours (fuel per kWh, power, vibration, the
    exhaust over RPM x throttle), the run-up at 2 kHz (its spectrogram), the spectra of the steady hold, a tab of
    histograms. The line goes from the map to the run-up, then to the hold's spectra (two cursors on 14.5 - 20 s, the
    engine's orders marked on the vibration's spectrum)."""
    from test_features import open_example
    open_example(pg, "engineMap")
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.mode === 'contour'))", timeout=30000)
    assert S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots.map(p => p.mode).join()") == "contour,contour,contour,contour"
    pg.wait_for_function(PAINTED, arg=".plot .contour-wrap canvas")
    pg.locator(".demo-guide .btn", has_text="Show the run-up").click()
    pg.wait_for_function("window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots[0].mode === 'spec'")
    pg.locator(".demo-guide .btn", has_text="Spectra of the hold").click()
    pg.wait_for_selector(".demo-guide[data-step='3'] .demo-next")
    got = S(pg, "(() => { const t = s.ws.tabs.find(x => x.id === s.ws.activeTab); return [t.name, t.plots.map(p => p.mode || 'time').join(), s.cursor.dual, s.cursor.t1, s.cursor.t2,"
                " t.plots.filter(p => p.mode === 'fft' && p.fftOrders).map(p => p.fftOrders.unit)]; })()")
    assert got == ["Spectrum and envelope", "fft,fft,time,spec", True, 14.5, 20, ["rpm"]], got
    pg.locator(".stage-bar .tab", has_text="Spread").click()            # the histograms: the sweep's spread
    pg.wait_for_function("window.__sv.state().ws.tabs.find(t => t.id === window.__sv.state().ws.activeTab).plots.every(p => p.mode === 'hist')")
    pg.wait_for_function(PAINTED, arg=".plot .hist-canvas canvas")
