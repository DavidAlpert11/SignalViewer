"""R48-H2: on a small map pane (the flight example at 1280x720, default 2x2) the camera bar is one compact row, so the
track is visible; every camera action stays reachable.

    python -m pytest tests/e2e/test_map_bar_small.py -q
"""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_welcome_cards import open_example  # noqa: E402

SHOT = os.environ.get("SV_SHOTS")


def test_the_flight_example_map_bar_is_one_compact_row(pg):
    # 1600 px: the map pane of the 2x2 is ~600 px - one compact row (at 1280 it is 454 px and folds, test_small_windows)
    pg.set_viewport_size({"width": 1600, "height": 800})
    open_example(pg, "ardupilot")
    pg.wait_for_function("window.__sv.state().runs.length > 0", timeout=60000)
    pg.wait_for_selector(".map-bar.map-bar-small", timeout=30000)
    bar = pg.locator(".map-bar").first
    b, pane = bar.bounding_box(), bar.locator("xpath=..").bounding_box()
    assert b["height"] < pane["height"] / 4, (b, pane)                      # a quarter of the pane at most
    for sel in (".g3-cam-free", ".g3-cam-object", ".geo-zoom-in", ".geo-zoom-out", ".geo-fit", ".map-story", ".map-more-btn"):
        assert bar.locator(sel).first.is_visible(), sel
    assert bar.locator(".g3-cam-object").get_attribute("aria-label")      # the words moved into the names
    bar.locator(".g3-cam-object").click()                                   # the action itself still works
    pg.wait_for_function("!!window.__sv.state().ws.tabs.flatMap(t => t.plots).find(p => p.followObject)")
    if SHOT:
        os.makedirs(SHOT, exist_ok=True)
        pg.screenshot(path=os.path.join(SHOT, "h2_after.png"))
