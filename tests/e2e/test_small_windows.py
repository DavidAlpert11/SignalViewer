"""REV-S4: small windows - under ~1000 px the side panel and the Inspector take turns (c); a map pane under 480 px
keeps only its "⋯" button, the whole bar inside it (a).

    python -m pytest tests/e2e/test_small_windows.py -q
"""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_welcome_cards import open_example  # noqa: E402


def test_panel_and_inspector_take_turns_in_a_narrow_window(pg):
    pg.set_viewport_size({"width": 900, "height": 700})
    pg.evaluate("window.__sv.setState({ panel: 'data', inspectorOpen: false })")
    pg.evaluate("window.__sv.setState({ inspectorOpen: true })")
    pg.wait_for_function("window.__sv.state().panel === null && window.__sv.state().inspectorOpen")
    pg.wait_for_selector(".toast:has-text('take turns')")
    pg.evaluate("window.__sv.setState({ inspectorOpen: false })")              # the folded panel comes back
    pg.wait_for_function("window.__sv.state().panel === 'data'")


def test_wide_window_keeps_both(pg):
    pg.set_viewport_size({"width": 1400, "height": 800})
    pg.evaluate("window.__sv.setState({ panel: 'data', inspectorOpen: false })")
    pg.evaluate("window.__sv.setState({ inspectorOpen: true })")
    pg.wait_for_timeout(300)
    s = pg.evaluate("window.__sv.state()")
    assert s["panel"] == "data" and s["inspectorOpen"]


def test_a_narrow_map_pane_folds_its_bar(pg):
    pg.set_viewport_size({"width": 900, "height": 700})
    open_example(pg, "ardupilot")
    pg.wait_for_function("window.__sv.state().runs.length > 0", timeout=60000)
    pg.wait_for_selector(".map-bar.map-bar-tiny", timeout=30000)
    bar = pg.locator(".map-bar.map-bar-tiny").first
    assert not bar.locator(".geo-zoom-in").count()                              # only the ⋯ button on the map
    bar.locator(".map-more-btn").click()
    pop = bar.locator(".map-more-pop")
    for sel in (".g3-cam-free", ".g3-cam-object", ".geo-zoom-in", ".geo-fit", ".map-profile"):
        assert pop.locator(sel).first.is_visible(), sel
    pop.locator(".g3-cam-object").click()                                       # the action itself still works
    pg.wait_for_function("!!window.__sv.state().ws.tabs.flatMap(t => t.plots).find(p => p.followObject)")
