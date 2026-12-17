"""What can it do? (owner, 2026-12-08: "the app has many abilities but it is not clear how a user gets to know them
all"): the welcome screen's two cards (prepare your recording, the map of abilities), the map itself (by task, where
each lives, Show me), Help and Ctrl+K.

    python -m pytest tests/e2e/test_capabilities.py -q
"""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, pg  # noqa: E402,F401


def test_the_welcome_cards_and_the_map_of_abilities(pg):
    pg.evaluate("window.__sv.setState({ startOpen: true })")
    # prepare your recording: the naming guide from the welcome screen, not only from Help
    pg.locator(".know-naming").click()
    pg.locator(".dialog.naming").wait_for()
    pg.keyboard.press("Escape")
    pg.wait_for_function("!window.__sv.state().namingOpen")
    # the map: every ability, grouped by task, each with where it lives
    pg.locator(".know-caps").click()
    dlg = pg.locator(".dialog.caps")
    dlg.wait_for()
    total = dlg.locator(".cap-card").count()
    assert total >= 20, total
    assert dlg.locator(".cap-card .cap-where").count() == total               # every ability says where it is
    assert dlg.locator(".caps-group").count() == 7
    # the search narrows it (the attitude view the owner looked for)
    dlg.locator(".caps-search").fill("attitude")
    pg.wait_for_function("document.querySelectorAll('.dialog.caps .cap-card').length < 4")
    card = dlg.locator(".cap-card[data-cap='attitude']")
    assert "Attitude" in card.locator(".cap-where").inner_text()
    dlg.locator(".caps-search").fill("zzzz nothing")
    dlg.locator(".caps-none").wait_for()
    # a side panel's Open waits for a file; Show me opens the ability's example and closes the map
    dlg.locator(".caps-search").fill("")
    assert dlg.locator(".cap-card[data-cap='compare'] .cap-open").is_disabled()
    dlg.locator(".cap-card[data-cap='map'] .cap-show").click()
    pg.wait_for_function("!window.__sv.state().capsOpen")
    pg.wait_for_function("window.__sv.state().runs.some(r => r.name.includes('flight'))", timeout=30000)


def test_help_and_the_command_palette_lead_to_it(pg):
    pg.locator(".topbar button", has_text="Help").click()
    pg.locator(".menu button, .menu [role=menuitem]", has_text="What can it do?").first.click()
    pg.locator(".dialog.caps").wait_for()
    pg.keyboard.press("Escape")
    pg.wait_for_function("!window.__sv.state().capsOpen")
    # Ctrl+K finds an ability by its words and opens the map at it
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", "Attitudes in one place")
    # DS2: the command of the same name (greyed: it needs a map) comes first; the ability's row opens the map at it
    pg.locator(".pal-item[data-cmd='cap-attitude']").click()
    pg.locator(".dialog.caps").wait_for()
    assert pg.locator(".dialog.caps .caps-search").input_value() == "Attitudes in one place"
    assert pg.locator(".dialog.caps .cap-card[data-cap='attitude']").count() == 1
    assert S(pg, "window.__sv.state().capsOpen") == "Attitudes in one place"
