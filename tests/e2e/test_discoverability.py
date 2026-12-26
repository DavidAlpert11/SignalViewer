"""DS1 (owner, 2026-12-16: "although there are many abilities, it must be clear to the user how to find them - no hidden
abilities"): Ctrl+K finds a command by what you want to do, in English and in Hebrew (and English words in the Hebrew
app); two Ctrl+clicked chips show a segment in the stage bar whose Operations ▾ gives the same items as their
right-click; a menu's group title is a title; What's new opens once after an update. The tips shown once and What's
new never appear by themselves under automation (navigator.webdriver, as the tour) - here they are called directly.
DS2: the chip / plot / span / file / row menus are groups with headings and a dozen top rows at most, each row names its
command (data-cmd), a greyed row says why, and the round's abilities are found by their words in both languages."""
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

# DS2: the round's abilities - typed in either language, the command among the first three rows
EN2 = [("frequency response", "sel-frf"), ("delay", "sel-delay"), ("cross product", "vec-cross"), ("compare attitudes", "vec-compare"),
       ("unwrap", "fn-unwrap"), ("band-pass", "fn-bandpass"), ("dead band", "fn-deadband"), ("go to time", "goto-time"),
       ("copy image", "plot-copyimg"), ("same signal", "line-samefrom"), ("instead", "plot-instead"), ("new plot beside", "line-tonewplot")]
HE2 = [("תגובת תדר", "sel-frf"), ("השהיה", "sel-delay"), ("מכפלה וקטורית", "vec-cross"), ("השוואת זוויות מצב", "vec-compare"),
       ("unwrap", "fn-unwrap"), ("מעביר פס", "fn-bandpass"), ("אזור מת", "fn-deadband"), ("מעבר לזמן", "goto-time"),
       ("העתקת תמונה", "plot-copyimg"), ("אותו סיגנל", "line-samefrom"), ("במקום", "plot-instead"), ("גרף חדש ליד", "line-tonewplot")]

# the open menu's top rows (not a submenu's), its headings, and the rows without a command
TOP = """(() => { const m = document.querySelector('.menu.ctx:not(.sub)');
  const rows = [...m.querySelectorAll('[role^=menuitem]')].filter((e) => !e.closest('.menu.sub'));
  return { n: rows.filter((e) => !e.disabled).length, all: rows.length, heads: m.querySelectorAll('.menu-head').length,
           nocmd: rows.filter((e) => !e.dataset.cmd).map((e) => e.innerText) }; })()"""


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
    assert "Ctrl-click two signals" in row.inner_text()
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
    # the right-click shows the first of them and the rest under More with these ▸ (DS2: a dozen top rows)
    first = from_right[:next(i for i, x in enumerate(from_right) if x.startswith("More with these"))]
    assert from_seg and len(first) >= 2 and from_seg[:len(first)] == first, (from_seg, from_right)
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


def test_the_rounds_abilities_are_found_in_both_languages(pg):
    _two_lines(pg)
    pg.wait_for_function("window.__sv.state().heLoaded === true", timeout=20000)
    for q, want in EN2 + HE2:
        assert want in _top3(pg, q), (q, want)
    set_language(pg, "he")
    for q, want in HE2 + EN2:
        assert want in _top3(pg, q), (q, want)
    set_language(pg, "en")


def _menu(pg, open_it):
    open_it()
    pg.locator(".menu.ctx").first.wait_for()
    got = pg.evaluate(TOP)
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".menu.ctx", state="detached")
    return got


def test_menus_have_headings_a_dozen_rows_and_a_command_on_each_row(pg):
    _two_lines(pg)
    plot = pg.locator(".plot").first
    chip = plot.locator(".chip").first
    menus = {
        "chip": lambda: chip.click(button="right"),
        "plot": lambda: plot.locator(".plot-more").click(),
        "file": lambda: pg.locator(".run-head").first.click(button="right"),
        "row": lambda: sig(pg, "Speed").click(button="right"),
    }
    seen = {k: _menu(pg, f) for k, f in menus.items()}
    pg.evaluate("window.__sv.setState({ cursor: { on: true, dual: true, t1: 3, t2: 9, active: 1 } })")
    seen["span"] = _menu(pg, lambda: plot.locator(".plot-more").click())
    chips = plot.locator(".chip")
    chips.nth(0).click(); chips.nth(1).click(modifiers=["Control"])
    seen["two chips"] = _menu(pg, lambda: chips.nth(0).click(button="right"))
    for k, m in seen.items():
        assert m["n"] <= 12, (k, m)
        assert m["heads"] >= 1 or m["n"] <= 6, (k, m)          # (a short menu of submenus needs no heading)
        assert not m["nocmd"], (k, m)


def test_a_greyed_row_says_why_and_remove_takes_every_selected_line(pg):
    _two_lines(pg)
    chips = pg.locator(".plot").first.locator(".chip")
    chips.nth(0).click(button="right")
    row = pg.locator(".menu.ctx [data-cmd='sel-sub'][disabled]")
    assert "Ctrl+click" in row.locator(".menu-why").inner_text()
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".menu.ctx", state="detached")
    # the span's teaching row: no span yet
    pg.locator(".plot").first.locator(".plot-more").click()
    assert pg.locator(".menu.ctx [data-cmd='dual'][disabled] .menu-why").count() == 1
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".menu.ctx", state="detached")
    # several selected: Remove says how many and takes them all, one Undo
    chips.nth(0).click(); chips.nth(1).click(modifiers=["Control"])
    chips.nth(0).click(button="right")
    pg.locator(".menu.ctx [data-cmd='line-remove']", has_text="Remove the 2 selected").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 0")
    pg.keyboard.press("Control+z")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 2")


def test_ticked_rows_have_their_operations_button(pg):
    open_files(pg, "run_a.csv")
    for name in ("Speed", "RPM"):
        sig(pg, name).click(modifiers=["Control"])
    ops = pg.locator(".pick-actions .pick-ops")
    ops.click()
    pg.locator(".menu.ctx [data-cmd='sel-sub']").first.click()
    pg.wait_for_function("(window.__sv.state().runs.find((r) => r.format === 'derived')?.signals || []).length === 1", timeout=20000)


def test_a_selected_chip_has_its_menu_button(pg):
    """DS2 / FX2: the chip's menu without knowing the right-click - ▾ takes its room on every chip (the chip never
    changes width), faint on the active plot's chips, whole on hover / selection, hidden on another plot's until
    hovered; Tab reaches it and Enter opens the menu."""
    _two_lines(pg)
    pg.wait_for_function("document.querySelector('.plot.active .chip')")
    chip = pg.locator(".plot.active .chip").first
    more = chip.locator(".chip-more")
    opacity = "(e) => +getComputedStyle(e).opacity"
    assert more.is_visible() and more.evaluate(opacity) < 0.9          # a sign without hovering: faint
    width = chip.evaluate("(e) => e.getBoundingClientRect().width")
    chip.hover()
    pg.wait_for_function("+getComputedStyle(document.querySelector('.plot.active .chip .chip-more')).opacity > 0.9")
    assert chip.evaluate("(e) => e.getBoundingClientRect().width") == width   # nothing moves under the pointer
    chip.click()
    assert chip.evaluate("(e) => e.getBoundingClientRect().width") == width
    more.click()
    pg.locator(".menu.ctx [data-cmd='line-props']").wait_for()
    pg.keyboard.press("Escape")
    pg.wait_for_function("!document.querySelector('.menu.ctx')")
    # the keyboard: the chip, Tab to its ▾, Enter
    chip.focus()
    pg.keyboard.press("Tab")
    assert pg.evaluate("document.activeElement.classList.contains('chip-more')")
    pg.keyboard.press("Enter")
    pg.locator(".menu.ctx [data-cmd='line-props']").wait_for()
    pg.keyboard.press("Escape")
    # another plot's chips: hidden until hovered, their room kept
    pg.locator(".chip").first.wait_for()
    pg.evaluate("""window.__sv.state().commit((ws) => { const t = ws.tabs[0]; t.rows = 1; t.cols = 2;
      while (t.plots.length < 2) t.plots.push({ id: 'fx2b', title: '', signals: [] });
      t.plots[1].signals = [{ ...t.plots[0].signals[0] }]; t.active = 0; return ws; })""")
    other = pg.locator(".plot:not(.active) .chip").first
    other.wait_for()
    assert not other.locator(".chip-more").is_visible()
    assert other.locator(".chip-more").evaluate("(e) => e.getBoundingClientRect().width") >= 10
