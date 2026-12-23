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
    assert log.get_attribute("aria-disabled") == "true" and "Open a file to check it" in log.get_attribute("title")   # D7
    assert not log.evaluate("e => e.disabled")                    # R48-F4: focusable, and pressing it says why
    log.focus()
    assert pg.evaluate("document.activeElement.getAttribute('aria-label')") == "Checks"
    log.click(force=True)                                         # (Playwright treats aria-disabled as not enabled)
    pg.wait_for_selector(".toast:has-text('Open a file to check it')")
    assert pg.evaluate("window.__sv.state().panel") != "log"
    # UR5: an empty start has no plots' bar; with a file, the views menu with nothing left out: new tab, open a template
    assert pg.locator(".more-tabs").count() == 0
    open_ardupilot_example(pg)
    pg.evaluate("window.__sv.setState({ ws: { ...window.__sv.state().ws, moreTabs: [] } })")   # nothing left out
    pg.locator(".more-tabs").click()
    items = pg.locator(".menu.ctx button").all_inner_texts()
    assert items[:2] == ["New tab", "Open a template or collection…"]
    pg.keyboard.press("Escape")


def test_skip_link_is_the_first_tab_stop(pg):
    """R48-F5: the first Tab stop is a link past the top bar; seen only while focused; en + he."""
    link = pg.locator(".skip-link")
    assert link.bounding_box()["y"] + link.bounding_box()["height"] <= 0           # parked off screen
    pg.keyboard.press("Tab")
    assert pg.evaluate("document.activeElement.className") == "skip-link"
    assert link.bounding_box()["y"] >= 0 and link.inner_text() == "Skip to content"
    pg.keyboard.press("Enter")
    assert pg.evaluate("document.activeElement.tagName + '.' + document.activeElement.className") == "MAIN.stage"
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.wait_for_function("document.querySelector('.skip-link').textContent === 'דילוג אל התוכן'")
