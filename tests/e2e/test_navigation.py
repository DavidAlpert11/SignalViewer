"""
U9 (owner, 2026-11-07, option A of the navigation sketch - in git: 7b16eef:docs/dev/NAVIGATION.md): the areas are a switch - Recordings,
Sweeps (the Fleet area was dropped in FL1, 2026-11-16); the rail keeps the same tools, Log disabled while no
flight log is open; one views menu ("+ ▾") beside the tabs: new, from a template, the tabs a
template left out.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from test_template_tabs import open_ardupilot_example, pg  # noqa: E402,F401


def test_areas_rail_and_views_menu(pg):
    assert pg.locator(".areas .area-btn").all_inner_texts() == ["Recordings", "Sweeps", "Report"]   # TR5: the Report beside the areas
    log = pg.locator("nav.rail .rail-log")
    assert log.is_disabled() and "Open a file to check it" in log.get_attribute("title")     # D7: Checks, once a file is open
    # UR5: an empty start has no plots' bar; with a file, the views menu with nothing left out: new tab, open a template
    assert pg.locator(".more-tabs").count() == 0
    open_ardupilot_example(pg)
    pg.evaluate("window.__sv.setState({ ws: { ...window.__sv.state().ws, moreTabs: [] } })")   # nothing left out
    pg.locator(".more-tabs").click()
    items = pg.locator(".menu.ctx button").all_inner_texts()
    assert items[:2] == ["New tab", "Open a template or collection…"]
    pg.keyboard.press("Escape")
