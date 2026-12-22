"""
U7 (owner, 2026-11-07): less on screen in the ArduPilot example. Measured here as the owner did
(visible <button> and <select>: 107 on 1.21.0) and as controls only (the same without data items:
signal rows, state stretches, flags and event marks). Also: "1 file", the points wording, the
strip's how-to line until first used, automatic flags told from the log's events.
"""
import pytest

pytest.importorskip("playwright.sync_api")
from test_template_tabs import open_ardupilot_example, pg  # noqa: E402,F401
from test_features import S, frames, settled  # noqa: E402

COUNT = """(dataToo) => { const vis = (e) => { const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return false;
  if (r.bottom < 0 || r.right < 0 || r.top > innerHeight || r.left > innerWidth) return false;
  const s = getComputedStyle(e); return s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.05; };
  const data = '.sig, .ov-phase, .band-seg, .ov-flag, .tl-event, .tl-finding, .ov-gl-go';   // D14: the run's numbers are data (a click goes to its time, as a flag's)
  return [...document.querySelectorAll('button, select')].filter(vis).filter((e) => dataToo || !e.matches(data)).length; }"""


def test_fewer_buttons_and_clearer_words(pg):
    open_ardupilot_example(pg)
    pg.wait_for_selector(".findings-dock")
    # UR2: the example opens on Flight (a map, with its own camera controls, beside three plots); U7's count was made
    # on the attitude view - measured there, like for like
    pg.locator(".stage-bar .tab", has_text="Attitude").click()
    pg.wait_for_function("!document.querySelector('.plot .globe3d, .plot .geo')")
    settled(pg)
    pg.evaluate("document.querySelectorAll('.toast button[aria-label]').forEach(b => b.click())")
    # RV5's demo line (what to do next, its button and x) is the demo's, not the screen's: closed like the notices
    pg.evaluate("document.querySelector('.demo-guide .iconbtn')?.click()")
    pg.mouse.move(5, 5)
    pg.wait_for_function("!document.querySelector('.toast')"); frames(pg)
    total, controls = pg.evaluate(COUNT, True), pg.evaluate(COUNT, False)
    print("visible buttons:", total, "controls:", controls)
    assert controls <= 62, controls               # EF (2026-12-16): + the version chip (UP3b), a recording's eye (LY4.7), Link X ▾ (ANB F10): 59 -> 62. N7 / N9 (2026-12-08): + two finds of this log in its Found line (End to end, Check the navigation): 57 -> 59. TB1 (owner, 2026-12-02): + Refresh and Clear ▾ in the top row, - the panel's refresh: 56 -> 57. 26.U3: 58 -> 54 (the folded template strip, the strip's + / hide on hover); E1: + Export recording… (TopBar); MSG3: + Messages (rail, the one home of messages - the dialog it replaced was off screen)
    assert total < 90, total                      # 107 on 1.21.0; the rest is data (see TASKS U7)
    # the count of drawn points comes with the plot's data (after the file's sample count)
    # W6 (2026-11-13): a sentence; the numbers in its tooltip
    pg.wait_for_selector(".status .status-points[data-reduced='1']")
    status = pg.locator(".status").inner_text()
    assert "1 file" in status and "1 files" not in status
    assert "Shown reduced" in status and "Showing" not in status
    assert "drawn for" in pg.locator(".status .status-points").get_attribute("title")
    # the strip's how-to line until it is first used; automatic flags say what they are
    # US-1: the how-to line is the head's tooltip, never a line in the stage bar; a finding says what it is
    assert pg.locator(".ov-hint").count() == 0 and "double-click: zoom" in pg.locator(".ov-head").get_attribute("title")
    assert "Finding (found by the app" in (pg.locator(".ov-flag").first.get_attribute("title") or "")
    pg.locator(".ov-phase", has_text="LOITER").first.click()
    # the stage bar's rare actions are in one menu; RW-1.11: clearing the tab's plots is in Clear ▾ only
    pg.locator(".stage-more").click()
    pg.locator(".menu.ctx button", has_text="Link value axes").wait_for()
    assert pg.locator(".menu.ctx button", has_text="Clear this tab's plots").count() == 0
    assert pg.locator(".menu.ctx button", has_text="Previous zoom (Backspace)").count() == 1
    pg.keyboard.press("Escape")
    pg.locator(".topbar .clear-menu-btn").click()
    assert pg.locator(".menu.ctx button", has_text="This tab's plots").count() == 1


def test_what_does_not_apply_is_hidden(pg):
    """26.U3: the Flight tab (one map since 1.28 - its cameras cover the 3D views): a map whose object draws
    the track has no Lon / Lat pickers or alignment (they come back from Plot options); the 3D view's image
    and remove are in its Plot options, not on the globe."""
    open_ardupilot_example(pg)
    pg.locator(".tab", has_text="Flight").first.click()
    geo = pg.locator(".plot:has(.obj-add)").first
    geo.wait_for()
    assert geo.locator(".picker-btn").count() == 0
    assert geo.locator("select[aria-label='Alignment']").count() == 0
    geo.locator(".plot-more").click()
    pg.locator(".menu.ctx button", has_text="Lat / lon track").click()
    assert geo.locator(".picker-btn").count() == 2
    # P4: the map is drawn in 3D (the 3D view loads lazily: wait for it)
    pg.wait_for_function("document.querySelectorAll('.plot .globe3d').length >= 1", timeout=60000)
    assert pg.locator(".g3-remove").count() == 0
    # the tab's one map is the Map (drawn in 3D), not a separate 3D view: nothing to "Remove the 3D view" from -
    # the item belongs to a 3D plot's Plot options only (PlotView: mode === "3d")
    assert S(pg, "s.ws.tabs.find((x) => x.id === s.ws.activeTab).plots.filter((p) => p.mode === '3d').length") == 0
    found = 0
    for k in range(pg.locator(".plot:has(.globe3d)").count()):
        pg.locator(".plot:has(.globe3d)").nth(k).locator(".plot-more").click()
        found += pg.locator(".menu.ctx button", has_text="Remove the 3D view").count()
        pg.keyboard.press("Escape")
    assert found == 0
