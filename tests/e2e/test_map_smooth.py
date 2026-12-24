"""N6: an easy map - the time moving the objects without re-rendering the panels. (Its keys, buttons and cameras:
test_globe3d.py, test_no_flat_map.py.)

    python -m pytest tests/e2e/test_map_smooth.py -q
"""
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, map_drawn, open_files, pg  # noqa: E402,F401

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture()
def three(pg):
    shutil.copy(os.path.join(ROOT, "examples", "three_objects.csv"), pg.env["data"])
    open_files(pg, "three_objects.csv")
    pg.locator(".obj-suggest-add").click()
    map_drawn(pg, "phys", "nav", "gps")
    return pg


def test_playback_redraws_the_map_without_the_panels(three):
    """N6: during playback the panels and the plot's head are not rendered again each frame."""
    pg = three
    pg.evaluate("window.__sv.setState({ playSpeed: 10, cursor: { ...window.__sv.state().cursor, on: true } })")
    pg.keyboard.press("Home")
    pg.evaluate("window.__svRenders = {}")
    pg.evaluate("window.__sv.setState({ playing: true })")
    pg.wait_for_function("(window.__svRenders.Timeline || 0) > 20", timeout=30000)
    pg.evaluate("window.__sv.setState({ playing: false })")
    r = pg.evaluate("window.__svRenders")
    pg.evaluate("window.__svRenders = undefined")
    assert r.get("Timeline", 0) > 20                                  # the time did move, every frame
    for k in ("App", "DataPanel", "PlotView", "StageBar", "TemplateStrip", "Inspector"):
        assert r.get(k, 0) <= 3, (k, r)
