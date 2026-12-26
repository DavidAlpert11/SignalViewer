"""T49 items 2 + 13, F26, F35, TB1 (Refresh, Clear ▾): the top bar's buttons (sessions, Clear, settings, day / night - no File
menu since F35) and its Help menu; the shortcuts dialog describes the wheel as it works (Shift =
values, Ctrl = both, Alt = time; double-click = everything)."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, pg, set_language  # noqa: E402,F401


def close_dialog(pg):
    """Esc closes a dialog. On a slow runner an Esc pressed in the same instant the dialog appears
    was sometimes lost (a scrim stayed and blocked the next click for 30 s): wait until the scrim is
    gone, pressing Esc again if it is not - a dialog that never closes still fails."""
    for _ in range(3):
        pg.keyboard.press("Escape")
        try:
            pg.wait_for_selector(".scrim", state="detached", timeout=3000)
            return
        except Exception:
            pass
    raise AssertionError("the dialog did not close on Escape")


def test_file_and_help_menus(pg):
    # CC1 (owner, 2026-11-26: calm and clear): the top row is the name, the areas, search, the area's File ▾, its
    # views, live, undo / redo, ⚙ and Help - language and theme are in Settings, the Inspector in the stage bar
    assert pg.locator(".topbar [aria-label='Settings']").count() == 1
    for gone in ("Theme", "Save session", "Clear", "Live links and settings", "Export recording…"):
        assert pg.locator(f".topbar [aria-label='{gone}']").count() == 0, gone
    assert pg.get_by_role("button", name="עברית").count() == 0
    # File ▾: data files first, then a session, the recent files; save, export, the live links (TB1: Clear ▾ is a
    # button of its own, shown with files open - below)
    opener = pg.locator(".area-tools .file-menu-btn")
    assert opener.inner_text().strip().startswith("File")
    opener.click()
    pg.locator(".menu.ctx button", has_text="Live links and settings").wait_for()   # the END state: the whole menu is open
    items = [x.strip() for x in pg.locator(".menu.ctx button").all_inner_texts()]
    assert items[0].startswith("Open files…") and items[1].startswith("Open session…") and items[2].startswith("Recent files"), items
    for want in ("Save session", "Export recording…", "Live links and settings…"):
        assert any(i.startswith(want) for i in items), (want, items)
    # H (2026-12-25): refresh, follow and clear are here - greyed with nothing open
    assert all(any(i.startswith(x) for i in items) for x in ("Refresh all files", "Live: follow", "Clear")), items
    assert pg.locator(".menu.ctx button", has_text="Clear").first.get_attribute("aria-disabled") == "true" or pg.locator(".menu.ctx button", has_text="Clear").first.is_disabled()
    pg.locator(".menu.ctx button", has_text="Open files…").click()
    pg.wait_for_function("window.__sv.state().browserOpen === true")
    close_dialog(pg)
    # Live follows the open files: with none open there is nothing to follow (the links are in File ▾)
    assert pg.locator(".topbar .live-btn").count() == 0
    # TB1: Refresh and Clear ▾ follow the open files too
    assert pg.locator(".topbar .refresh-btn").count() == 0 and pg.locator(".topbar .clear-menu-btn").count() == 0
    # language and theme: in Settings (the first group), changed at once
    before = pg.evaluate("window.__sv.state().theme")
    pg.click(".topbar [aria-label='Settings']")
    pg.wait_for_function("window.__sv.state().settingsOpen === true")
    other = "Light" if before == "dark" else "Dark"
    pg.locator(".dialog.settings [role='radiogroup'][aria-label='Theme'] [role='radio']", has_text=other).click()
    pg.wait_for_function(f"window.__sv.state().theme !== '{before}'")
    assert pg.evaluate("document.documentElement.dataset.theme") != before
    assert pg.locator(".dialog.settings [role='radiogroup'][aria-label='Language'] [role='radio']", has_text="עברית").count() == 1
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".scrim", state="detached")

    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="Keyboard shortcuts").click()
    body = pg.locator(".dialog.help").inner_text()
    assert "Shift / Ctrl / Alt + wheel" in body and "values only / both / time only" in body
    assert "Show everything (time and values)" in body
    # DS1: the keys the sheet missed, and a filter over it
    for want in ("Home / End", "Backspace · Alt+←", "Ctrl + click legend chips"):
        assert want in body, want
    assert pg.locator(".dialog.help .kbd", has_text="N").count() >= 1
    pg.fill(".dialog.help .help-filter", "note")
    pg.wait_for_function("document.querySelectorAll('.dialog.help table.keys tr').length <= 3")
    assert pg.locator(".dialog.help .kbd").first.inner_text().strip() == "N"
    close_dialog(pg)

    # DS1: How do I…? and What's new - the same dialog's tabs. FD-1: Help has ONE row for that dialog (it was three),
    # and the menu is ten rows, not fourteen
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="About Signal Viewer").wait_for()
    rows = [x.strip() for x in pg.locator(".menu.ctx:not(.sub) button").all_inner_texts()]
    assert len(rows) <= 10 and sum("pdate" in r for r in rows) == 1, rows
    assert pg.locator(".menu.ctx button[data-cmd='howto'], .menu.ctx button[data-cmd='whatsnew']").count() == 0
    pg.locator(".menu.ctx button[data-cmd='caps']", has_text="How do I…?").click()
    pg.locator(".dialog.caps .caps-tab-abilities[aria-selected=true], .dialog.caps [role=tab][aria-selected=true]").first.wait_for()
    pg.locator(".dialog.caps .caps-tab-how").click()
    pg.locator(".dialog.caps .caps-tab-how[aria-selected=true]").wait_for()
    assert pg.locator(".dialog.caps .how-item").count() >= 30
    pg.fill(".dialog.caps .caps-search", "remove a plot")
    pg.wait_for_function("document.querySelectorAll('.dialog.caps .how-item').length >= 1")
    item = pg.locator(".dialog.caps .how-item[data-how='remove-plot']")
    assert "Remove this plot" in item.inner_text() and item.locator(".how-do").get_attribute("data-cmd") == "ly-remove-plot"
    pg.locator(".dialog.caps .caps-tab-new").click()
    pg.locator(".dialog.caps .new-version[data-version='1.58.0'] .new-item").first.wait_for()
    assert pg.locator(".dialog.caps .new-version").count() >= 2
    close_dialog(pg)
    # ... and Ctrl+K keeps a command for each tab
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "What's new")
    pg.locator(".pal-item[data-cmd='whatsnew']").first.click()
    pg.locator(".dialog.caps .caps-tab-new[aria-selected=true]").wait_for()
    close_dialog(pg)

    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="Examples").click()
    pg.locator(".menu.ctx.sub button", has_text="a fault in one of three flights").click()   # EX: the six cards are in the menu too
    pg.wait_for_function("window.__sv.state().runs.filter(r => r.format !== 'derived').length >= 3", timeout=20000)
    # H: with files open and nothing changed on the disk the row has none of the three (test_fewer_controls: when they come)
    assert pg.locator(".area-tools .live-btn, .area-tools .refresh-btn, .area-tools .clear-menu-btn").count() == 0
    assert pg.locator(".side-head [aria-label='Refresh all files']").count() == 0
    from test_features import open_clear_menu
    open_clear_menu(pg)
    pg.locator(".menu.ctx button", has_text="Clear everything").wait_for()
    items = [x.strip() for x in pg.locator(".menu.ctx button").all_inner_texts()]
    for want in ("This tab's plots", "The other tabs", "All tabs", "Clear everything"):
        assert any(i.startswith(want) for i in items), items
    assert "danger" in pg.locator(".menu.ctx button", has_text="Clear everything").get_attribute("class")
    pg.keyboard.press("Escape")
    pg.keyboard.press("Escape")

    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    # T66: next to Copy error details (not clicked here: it would open the PC's own browser)
    pg.wait_for_selector(".menu.ctx button:has-text('Report a problem')")     # the menu opens after a request
    # REV (owner, 2026-12-11): no update check - a link to the Releases page (not clicked: it opens the PC's browser)
    # FD-1: what is about updates is one row, Updates ▸
    pg.locator(".menu.ctx:not(.sub) button", has_text="Updates").click()
    pg.wait_for_selector(".menu.ctx.sub button:has-text('Newer versions (Releases page)')")
    assert pg.locator(".menu.ctx.sub button[data-cmd='upg-check']").count() == 1 and pg.locator(".menu.ctx.sub button[data-cmd='upg-guide']").count() == 1
    # UG: About is a dialog - the version, the kind of installation, where it is, how it looks for updates
    pg.locator(".menu.ctx button", has_text="About Signal Viewer").click()
    pg.wait_for_selector(".dialog.about:has-text('github.com/DavidAlpert11/SignalViewer')")
    pg.locator(".dialog.about .about-app-dir code").wait_for()
    assert pg.locator(".dialog.about .about-version").inner_text().startswith("v")
    assert pg.locator(".dialog.about .about-kind").count() == 1 and pg.locator(".dialog.about .about-how").count() == 1
    # its link opens the page on how updates work, in place of About
    pg.locator(".dialog.about .about-guide").click()
    pg.wait_for_selector(".dialog.guide-updates h2:has-text('Managing versions and updates')")
    assert pg.locator(".dialog.about").count() == 0
    close_dialog(pg)


def test_updates_page_in_the_app(pg):
    """UG: Help ▸ Updates ▸ Updates and versions - how it works… shows docs/updates.md, in Hebrew docs/updates.he.md (bundled,
    offline); Settings ▸ Updates links to it; closing it leaves F1 on the user guide."""
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx:not(.sub) button", has_text="Updates").click()
    pg.locator(".menu.ctx.sub button", has_text="Updates and versions - how it works").click()
    pg.wait_for_selector(".dialog.guide-updates h2:has-text('Managing versions and updates')")
    pg.locator(".dialog.guide-updates h3", has_text="When something goes wrong").wait_for()
    body = pg.locator(".dialog.guide .guide-body")
    assert body.locator("ol").count() >= 3 and body.locator(".guide-table").count() >= 5
    assert "SignalViewer-Setup-X.Y.Z.exe" in body.inner_text()
    assert "<!--" not in body.inner_text() and "description:" not in body.inner_text()
    close_dialog(pg)
    pg.keyboard.press("F1")                                  # the guide again, not the updates page
    pg.wait_for_selector(".dialog.guide-guide h2:has-text('user guide')")
    close_dialog(pg)
    set_language(pg, "he")
    pg.locator(".topbar .menubar-btn", has_text="עזרה").click()
    pg.locator(".menu.ctx:not(.sub) button", has_text="עדכונים").click()
    pg.locator(".menu.ctx.sub button", has_text="עדכונים וגרסאות").click()
    pg.wait_for_selector(".dialog.guide-updates h2:has-text('ניהול גרסאות ועדכונים')")
    pg.locator(".dialog.guide-updates h3", has_text="כשמשהו לא עובד").wait_for()
    close_dialog(pg)
    # Settings ▸ Updates: a small link to the same page
    pg.evaluate("window.__sv.setState({ settingsOpen: true, settingsSection: 'updates' })")
    pg.locator(".upg-guide-link button").click()
    pg.wait_for_selector(".dialog.guide-updates h2:has-text('ניהול גרסאות ועדכונים')")
    close_dialog(pg)
    set_language(pg, "en")


def test_user_guide_in_the_app(pg):
    """T55: Help > User guide (F1) shows docs/GUIDE.md, in Hebrew docs/GUIDE.he.md."""
    pg.locator(".topbar .menubar-btn", has_text="Help").click()
    pg.locator(".menu.ctx button", has_text="User guide").click()
    pg.wait_for_selector(".dialog.guide h2:has-text('user guide')")
    # the dialog's own title is that h2 too, shown before the guide's text arrives (a lazy chunk,
    # GuideDialog.tsx): wait for the text itself - on a slow CI runner it came after the count
    pg.locator(".dialog.guide h3").nth(9).wait_for()
    assert pg.locator(".dialog.guide h3").count() >= 10
    assert pg.locator(".dialog.guide .guide-table td", has_text="Backspace").count() == 1
    assert pg.locator(".dialog.guide code").count() > 5
    assert "description:" not in pg.locator(".dialog.guide .guide-body").inner_text()   # R2: the site's front matter
    # DS1: the guide's search - the parts that hold the words, under their headings
    all_h3 = pg.locator(".dialog.guide h3").count()
    pg.fill(".dialog.guide .guide-search", "Ctrl+K")
    pg.wait_for_function(f"document.querySelectorAll('.dialog.guide h3').length < {all_h3}")
    assert "Ctrl+K" in pg.locator(".dialog.guide .guide-body").inner_text()
    pg.fill(".dialog.guide .guide-search", "zzqqxx")
    pg.locator(".dialog.guide .guide-none").wait_for()
    close_dialog(pg)
    set_language(pg, "he")
    pg.keyboard.press("F1")
    pg.wait_for_selector(".dialog.guide h2:has-text('מדריך למשתמש')")
    pg.locator(".dialog.guide h3").nth(9).wait_for()                   # the Hebrew text, not just the title
    close_dialog(pg)
    set_language(pg, "en")
