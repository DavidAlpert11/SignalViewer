"""DS1 (owner, 2026-12-16: "although there are many abilities, it must be clear to the user how to find them - no hidden
abilities"): Ctrl+K finds a command by what you want to do, in English and in Hebrew (and English words in the Hebrew
app); two Ctrl+clicked chips show a segment in the stage bar whose Operations ▾ gives the same items as their
right-click; a menu's group title is a title; What's new opens once after an update. The tips shown once and What's
new never appear by themselves under automation (navigator.webdriver, as the tour) - here they are called directly."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, set_language, sig  # noqa: E402,F401

# what a user types -> the command among the first three rows (with one file open, a plot with two lines, nothing selected)
EN = [("difference", "sel-sub"), ("delete plot", "ly-remove-plot"), ("join files", "mrj-join"), ("update", "upg-check"),
      ("what's new", "whatsnew"), ("shortcuts", "help"), ("axis limits", "plot-axis"), ("histogram", "mode-hist"),
      ("data quality", "file-quality"), ("properties", "line-props")]
HE = [("הפרש", "sel-sub"), ("מחק גרף", "ly-remove-plot"), ("איחוד קבצים", "mrj-join"), ("עדכון", "upg-check"),
      ("מה חדש", "whatsnew"), ("קיצורי מקשים", "help"), ("גבולות ציר", "plot-axis"), ("היסטוגרמה", "mode-hist"),
      ("איכות נתונים", "file-quality"), ("מאפיינים", "line-props")]


def _two_lines(pg):
    open_files(pg, "run_a.csv")
    pg.keyboard.press("1"); sig(pg, "Speed").click(); sig(pg, "RPM").click()
    pg.locator(".plot").first.locator(".chip").nth(1).wait_for()


def _top3(pg, q):
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", q)
    pg.wait_for_function("document.querySelectorAll('.pal-item').length > 0")
    got = pg.evaluate("[...document.querySelectorAll('.pal-item')].slice(0, 3).map((e) => e.dataset.cmd)")
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".palette-input", state="detached")
    return got


def test_the_palette_finds_a_command_by_what_you_want(pg):
    _two_lines(pg)
    pg.wait_for_function("window.__sv.state().heLoaded === true", timeout=20000)     # (the Hebrew words: loaded seconds after the start)
    for q, want in EN + HE:                                    # the English app: Hebrew words work too
        assert want in _top3(pg, q), (q, want)
    # a command whose need is not met is listed greyed and says what it needs
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "difference")
    row = pg.locator(".pal-item[data-cmd='sel-sub']")
    assert row.get_attribute("aria-disabled") == "true"
    assert "select two signals" in row.inner_text()
    pg.keyboard.press("Escape")
    set_language(pg, "he")
    for q, want in HE + EN:                                    # the Hebrew app: English words work too
        assert want in _top3(pg, q), (q, want)
    set_language(pg, "en")


def test_two_selected_chips_show_the_segment_with_the_same_items_as_the_right_click(pg):
    _two_lines(pg)
    assert pg.locator(".stage-sel").count() == 0
    chips = pg.locator(".plot").first.locator(".chip")
    chips.nth(0).click()
    chips.nth(1).click(modifiers=["Control"])
    seg = pg.locator(".stage-sel")
    seg.wait_for()
    assert seg.locator(".stage-sel-n").inner_text().strip() == "2 lines selected"
    assert seg.locator(".stage-sel-first").inner_text().strip() == "Speed − RPM"
    seg.locator(".stage-sel-ops").click()
    pg.locator(".menu.ctx").wait_for()
    from_seg = pg.locator(".menu.ctx [role^=menuitem]").all_inner_texts()
    head = pg.locator(".menu.ctx > .menu-group > .menu-head").first.inner_text().strip()
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".menu.ctx", state="detached")
    chips.nth(0).click(button="right")
    pg.locator(".menu.ctx").wait_for()
    from_right = pg.locator(".menu.ctx [role^=menuitem]").all_inner_texts()
    assert head == "With the 2 selected"
    assert from_seg and from_right[:len(from_seg)] == from_seg, (from_seg, from_right)
    pg.keyboard.press("Escape")
    # the first operation, one click: a new signal in the chips' plot
    seg.locator(".stage-sel-first").click()
    pg.wait_for_function("(window.__sv.state().runs.find((r) => r.format === 'derived')?.signals || []).length === 1", timeout=20000)
    # × clears the selection, and the segment goes
    chips.nth(0).click(); chips.nth(1).click(modifiers=["Control"])
    seg.wait_for()
    seg.locator(".stage-sel-clear").click()
    pg.wait_for_function("window.__sv.state().multi.length === 0")
    assert pg.locator(".stage-sel").count() == 0
    # Hebrew: the segment's words, right to left
    set_language(pg, "he")
    chips.nth(0).click(); chips.nth(1).click(modifiers=["Control"])
    assert pg.locator(".stage-sel .stage-sel-n").inner_text().strip() == "2 קווים נבחרו"
    pg.locator(".stage-sel .stage-sel-clear").click()
    set_language(pg, "en")


def test_tips_never_show_by_themselves_under_automation(pg):
    """The tips (hints.ts) are skipped under navigator.webdriver - this test and every other e2e test run with it."""
    assert pg.evaluate("navigator.webdriver") is True
    _two_lines(pg)
    chips = pg.locator(".plot").first.locator(".chip")
    chips.nth(0).click(); chips.nth(1).click(modifiers=["Control"])
    pg.locator(".stage-sel").wait_for()
    assert pg.locator(".toast.hint-toast").count() == 0
    # Settings has the way back to the tips
    pg.click(".topbar [aria-label='Settings']")
    assert pg.locator(".dialog.settings .set-tips-again").count() == 1
    pg.keyboard.press("Escape")


def test_whats_new_opens_once_after_an_update(pg):
    """What's new opens by itself once when the version differs from the one last seen (prefs whatsNewSeen), never for a
    new user (no tour taken); the "Updated to X" message links to it. The start never runs the rule under automation -
    window.__sv.whatsNewCheck runs it here, with the prefs it is given."""
    assert pg.evaluate("window.__sv.whatsNewCheck('1.0.0', true)") is True               # an older version seen
    pg.locator(".dialog.caps .caps-tab-new[aria-selected=true]").wait_for()
    assert pg.locator(".dialog.caps .new-version.current .new-item").count() >= 1
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog.caps", state="detached")
    assert pg.evaluate("window.__sv.whatsNewCheck()") is False                           # once
    assert pg.evaluate("window.__sv.whatsNewCheck(null, false)") is False                # a new user: only remembered
    assert pg.locator(".dialog.caps").count() == 0
    # Updated to X: What's new in the app (offline), not the Releases page
    v = pg.evaluate("window.__sv.state().upgVersion")
    pg.evaluate("v => window.__sv.setState({ upgNotice: { step: 'message', message: { ok: true, version: v } } })", v)
    pg.locator(".upg-notice .upg-msg-whats-new").click()
    pg.locator(".dialog.caps .caps-tab-new[aria-selected=true]").wait_for()
    pg.keyboard.press("Escape")
    pg.evaluate("window.__sv.setState({ upgNotice: null })")
