"""W10 (2026-11-13): ask before closing with unsaved changes - the browser's own prompt in a tab, the app's
Save / Don't save / Cancel for the window (the pywebview close itself needs a manual check), the setting.
W8: the command palette with nothing typed - recent commands first, group headers, keys, an icon per row."""
import pytest

pytest.importorskip("playwright.sync_api")
from conftest import settings_section  # noqa: E402
from test_features import S, env, open_files, pg, save_as, sig  # noqa: E402,F401


def _close_and_catch(pg):
    """Close the tab as a user would; the beforeunload question, if any (dismissed: the tab stays)."""
    seen = []
    pg.on("dialog", lambda d: (seen.append(d.type), d.dismiss()))
    pg.close(run_before_unload=True)
    for _ in range(30):                                   # the question, or the tab gone
        if seen or pg.is_closed():
            break
        try:
            pg.wait_for_timeout(100)                      # (a Playwright call: it delivers the dialog event)
        except Exception:                                 # closed meanwhile: no question was asked
            break
    return seen


def test_the_browser_asks_when_the_work_is_unsaved(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.wsRev !== s.savedRev; })()")
    assert _close_and_catch(pg) == ["beforeunload"]


def test_saved_work_closes_without_asking(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("Control+s")
    save_as(pg, "w10.svsession")
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.wsRev === s.savedRev; })()")
    sig(pg, "RPM").click()                                            # a change after the save: unsaved again
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.wsRev !== s.savedRev; })()")
    pg.keyboard.press("Control+z")                                    # undone back to what was saved: saved
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.wsRev === s.savedRev; })()")
    assert _close_and_catch(pg) == []


def test_the_window_close_offers_save_dont_save_cancel(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.wsRev !== s.savedRev; })()")
    assert pg.evaluate("window.__svCloseRequest()") is False          # what run.py asks the page
    dlg = pg.locator(".unsaved-dialog")
    dlg.wait_for()
    assert [b.strip() for b in dlg.locator(".dialog-foot .btn").all_inner_texts()] == ["Don't save", "Cancel", "Save…"]
    dlg.locator(".btn", has_text="Cancel").click()
    pg.wait_for_selector(".unsaved-dialog", state="detached")
    assert pg.evaluate("window.__svCloseRequest()") is False
    with pg.expect_response("**/api/window/close") as r:
        pg.locator(".unsaved-dialog .btn", has_text="Don't save").click()
    assert r.value.json()["ok"] is True
    assert pg.evaluate("window.__svCloseRequest()") is True           # chosen: nothing asks again


def test_the_setting_turns_it_off(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.click(".topbar [aria-label='Settings']")
    settings_section(pg, "work")
    pg.locator(".dialog.settings button[role=radio]", has_text="Don't ask").click()
    pg.keyboard.press("Escape")
    pg.wait_for_function("window.__sv.state().askBeforeClose === false")
    # the window asks whether a round runs first (U2), then closes by itself - with no question about unsaved work
    with pg.expect_request("**/api/window/close"):
        assert pg.evaluate("window.__svCloseRequest()") is False
    assert pg.locator(".dialog").count() == 0
    assert _close_and_catch(pg) == []


def test_palette_recent_first_groups_keys_and_icons(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("Control+k")
    pg.wait_for_selector(".pal-head")
    assert "Recent" not in pg.locator(".pal-head").all_inner_texts()
    items = pg.locator(".pal-item")
    n = items.count()
    assert n > 10 and pg.locator(".pal-item svg").count() == n           # every row has its icon
    assert pg.locator(".pal-item[data-cmd='reset'] .pal-keys .kbd").inner_text() == "Space · R"
    pg.locator(".pal-item[data-cmd='reset']").click()
    pg.keyboard.press("Control+k")
    pg.wait_for_selector(".pal-head")
    assert pg.locator(".pal-head").first.inner_text().strip().lower() == "recent"
    assert pg.locator(".pal-item").first.get_attribute("data-cmd") == "reset"
    pg.fill(".palette-input", "zoom")                                  # typing: no headers, the group shown
    pg.wait_for_function("!document.querySelector('.pal-head')")
    pg.keyboard.press("Escape")


def _open_session_dialog(pg, name):
    from test_features import goto_folder
    pg.keyboard.press("Control+Shift+O")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .dialog-body .fs-row", has_text=name).click()
    pg.click(".dialog-foot .btn.primary")


_UNSAVED = "(() => { const s = window.__sv.state(); return s.wsRev !== s.savedRev; })()"


def test_opening_a_session_over_unsaved_work_asks_first(pg):
    """Opening a session replaces the work on screen: unsaved changes are asked about first (Cancel keeps them)."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("Control+s")
    save_as(pg, "ask1.svsession")
    pg.wait_for_function("!" + _UNSAVED)
    _open_session_dialog(pg, "ask1.svsession")                        # saved work: no question
    pg.wait_for_selector(".toast:has-text('Session opened')")
    sig(pg, "RPM").click()                                            # unsaved now
    pg.wait_for_function(_UNSAVED)
    _open_session_dialog(pg, "ask1.svsession")
    pg.locator(".dialog .btn", has_text="Open anyway").wait_for()
    pg.locator(".dialog .btn", has_text="Cancel").click()
    assert pg.evaluate(_UNSAVED)                                      # still unsaved, untouched
    _open_session_dialog(pg, "ask1.svsession")
    pg.locator(".dialog .btn", has_text="Open anyway").click()
    pg.wait_for_function("!" + _UNSAVED)


def test_a_reload_keeps_the_session_name_and_the_unsaved_mark(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.keyboard.press("Control+s")
    save_as(pg, "keepname.svsession")
    pg.wait_for_function("window.__sv.state().sessionPath")
    sig(pg, "RPM").click()
    pg.wait_for_function(_UNSAVED)
    pg.wait_for_timeout(2500)                                         # the autosave (debounced)
    pg.reload()
    pg.wait_for_selector(".run-head")
    pg.wait_for_function("(window.__sv.state().sessionPath || '').endsWith('keepname.svsession') && " + _UNSAVED)


def test_the_window_close_while_rounds_run_offers_the_background(pg):
    """SWP-1: the rounds are a process of their own - the app can close and leave them going. The default stays *Keep running*."""
    pg.route("**/api/sweeps/rounds-running", lambda route: route.fulfill(json={"rounds": [
        {"study": "s.svstudy.json", "name": "night", "round": 2, "sent": 12, "done": 5, "left": 7, "ends_at": None, "background": True}]}))
    assert pg.evaluate("window.__svCloseRequest()") is False
    dlg = pg.locator(".rounds-close")
    dlg.wait_for()
    assert "5 of 12 done" in dlg.inner_text()
    assert "rounds-keep" in pg.evaluate("document.activeElement.className")
    pg.set_viewport_size({"width": 1024, "height": 640})                   # the window's smallest: every button inside the dialog
    box = dlg.bounding_box()
    for b in dlg.locator(".dialog-foot .btn").all():
        r = b.bounding_box()
        assert box["x"] <= r["x"] and r["x"] + r["width"] <= box["x"] + box["width"]
    with pg.expect_request("**/api/sweeps/rounds-release"), pg.expect_request("**/api/window/close"):
        dlg.locator(".rounds-background").click()
    pg.wait_for_selector(".rounds-close", state="detached")


def test_an_update_says_that_a_study_that_waits_is_taken_back(pg):
    """FIN-1 C2: beside a round that runs, one that only waits has words of its own."""
    run = {"study": "s.svstudy.json", "name": "night", "round": 2, "sent": 12, "done": 5, "left": 7, "ends_at": None, "background": True, "begin": None}
    wait = {**run, "study": "w.svstudy.json", "name": "aim", "round": 0, "sent": 0, "done": 0, "left": 0, "begin": {"after": "x", "name": "night"}}
    pg.route("**/api/sweeps/rounds-running", lambda route: route.fulfill(json={"rounds": [run, wait]}))
    pg.evaluate("window.__svCloseRequest()")
    dlg = pg.locator(".rounds-close")
    dlg.wait_for()
    text = dlg.locator(".rounds-waits").inner_text()
    assert "waits for" in text and "without the app" in text and "0 of 0" not in dlg.inner_text() and "5 of 12 done" in dlg.inner_text()
    dlg.locator(".btn", has_text="Cancel").click()
    dlg.wait_for(state="detached")
