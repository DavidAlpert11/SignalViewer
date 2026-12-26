"""W16 / T50 / W13.7 (2026-11-13): a calmer screen - each moved control is still reachable; plots too short to
read say so; every button class shows a focus ring."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, menu_item, open_files, pg, sig  # noqa: E402,F401
from test_sweeps_flow import _to_sweeps  # noqa: E402


def test_moved_controls_are_still_reachable(pg):
    open_files(pg, "run_a.csv")
    assert pg.locator(".status .status-help").count() == 0                  # shortcuts: Help ▾ and the ? key
    pg.keyboard.press("?")
    pg.wait_for_selector(".help")
    pg.keyboard.press("Escape")
    assert pg.locator(".stage-bar .btn", has_text="Link values").count() == 0   # Link value axes: in More, shown while on
    pg.click(".stage-bar .stage-more"); menu_item(pg, "Link value axes")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].linkY === true")
    pg.wait_for_selector(".stage-bar .btn[aria-pressed=true]:has-text('Link values')")   # RV1: a word, not "Y"
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "Link value axes"); pg.keyboard.press("Enter")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].linkY === false")
    pg.click(".topbar [aria-label='Settings']")
    assert not pg.locator(".set-storage").first.is_visible()                 # rarely looked at: in the last section
    pg.locator(".set-sections .set-section", has_text="Files and this computer").click()
    pg.wait_for_selector(".set-storage .btn")
    pg.keyboard.press("Escape")


def test_sweeps_welcome_has_one_way_in(pg):
    _to_sweeps(pg)
    pg.wait_for_selector(".sw-welcome")
    labels = pg.locator(".sw-welcome .btn").all_inner_texts()
    # H1: three ways of equal weight - Run my program (a line pasted), I have results (one dialog for files or a folder),
    # Go on or from a template; a folder of tables or of recordings is recognised, not a button of its own
    assert [x.strip().lower() for x in pg.locator(".sw-welcome .sw-way h2").all_inner_texts()] == ["run my program", "i have results", "go on, or from a template"]
    assert [x.strip() for x in pg.locator(".sw-welcome .sw-start").all_inner_texts()] == ["Paste a line that works", "Open files or a folder…", "Open a saved study…"]
    assert not any("folder of" in x.lower() for x in labels)
    pg.locator(".topbar .file-menu-btn").click()
    pg.wait_for_selector(".menu.ctx button:has-text('Open a folder of tables')")
    pg.keyboard.press("Escape")


def test_too_many_plots_for_the_window(pg):
    pg.set_viewport_size({"width": 1100, "height": 700})
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.evaluate("window.__sv.state().commit((ws) => { ws.tabs[0].rows = 6; ws.tabs[0].cols = 1; "
                "while (ws.tabs[0].plots.length < 6) ws.tabs[0].plots.push({ id: 'p' + ws.tabs[0].plots.length, title: '', signals: [] }); return ws; })")
    hint = pg.locator(".too-many-plots")
    hint.wait_for()
    hint.locator(".linklike").click()
    pg.wait_for_function("window.__sv.state().soloPlot === true")
    pg.wait_for_selector(".too-many-plots", state="detached")


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_focus_ring_on_every_button_class(pg, theme):
    pg.evaluate(f"window.__sv.setState({{ theme: '{theme}' }})")
    open_files(pg, "run_a.csv")
    for sel in (".btn", ".iconbtn", ".search-trigger"):
        el = pg.locator(f"{sel}:visible").first
        el.focus()
        pg.keyboard.press("Shift+Tab"); pg.keyboard.press("Tab")             # a keyboard focus: :focus-visible
        style = pg.evaluate("() => { const e = document.activeElement; const s = getComputedStyle(e); return [s.outlineStyle, s.outlineWidth]; }")
        assert style[0] != "none" and style[1] != "0px", (sel, style)


def test_align_time_from_the_palette(pg):
    """The palette's second way into Align time (the file's right-click menu is the first): one file - it says
    what is needed; two files - the dialog opens on the active plot's file."""
    open_files(pg, "run_a.csv")
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "Align time"); pg.keyboard.press("Enter")
    pg.wait_for_selector(".toast:has-text('needs two open files')")
    assert pg.locator(".sync-dialog").count() == 0
    open_files(pg, "run_b.csv", clear=False)
    sig(pg, "Speed", 1).click()                                              # run_b's Speed in the active plot
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    rid = S(pg, "s.ws.tabs[0].plots[0].signals[0].sig.split('/')[0]")
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "Align time"); pg.keyboard.press("Enter")
    pg.wait_for_selector(".sync-dialog")
    assert S(pg, "s.syncFor") == rid


def test_the_palette_switches_area_and_is_quiet_with_nothing_open(pg):
    """FD-1: Ctrl+K "sweeps" / "recordings" goes to that area, from either one (it could not); with nothing open
    the untyped list does not offer what acts on open files, and typed they say what they need."""
    pg.wait_for_function("window.__sv.state().runs.length === 0")          # a start with nothing open
    pg.keyboard.press("Control+k")
    pg.locator(".pal-item[data-cmd='open']").wait_for()
    shown = pg.locator(".pal-item").evaluate_all("els => els.map((e) => e.dataset.cmd)")
    for gone in ("savesession", "exportrec", "retarget-current", "clearall", "clearwork", "live", "refreshall"):
        assert gone not in shown, gone
    for kept in ("open", "opensession", "area-recordings", "area-sweeps", "report", "settings"):
        assert kept in shown, kept
    pg.fill(".palette-input", "save session")
    row = pg.locator(".pal-item[data-cmd='savesession']")
    assert "pal-unmet" in row.get_attribute("class") and "open a file first" in row.inner_text()
    pg.fill(".palette-input", "theme")
    pg.wait_for_function("document.querySelector('.pal-item')?.dataset.cmd === 'theme'")
    assert pg.locator(".pal-item[data-cmd^='how-']").count() == 0           # no how-to one letter off ("them", "these")
    pg.fill(".palette-input", "sweeps")
    pg.wait_for_function("document.querySelector('.pal-item')?.dataset.cmd === 'area-sweeps'")
    pg.keyboard.press("Enter")
    pg.wait_for_function("window.__sv.state().area === 'sweeps'")
    pg.wait_for_selector(".sw-welcome, .sw-steps, .sw-study-wrap")
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "recordings")
    pg.wait_for_function("document.querySelector('.pal-item')?.dataset.cmd === 'area-recordings'")
    pg.keyboard.press("Enter")
    pg.wait_for_function("window.__sv.state().area === 'recordings'")
    # in Hebrew, by the tab's own name
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "מעטפות ריצה")
    pg.wait_for_function("document.querySelector('.pal-item')?.dataset.cmd === 'area-sweeps'")
    assert pg.locator(".pal-item").first.inner_text().strip().startswith("מעטפות ריצה")
    pg.keyboard.press("Enter")
    pg.wait_for_function("window.__sv.state().area === 'sweeps'")
    pg.evaluate("window.__sv.setState({ lang: 'en', area: 'recordings' })")


def test_the_top_rows_middle_is_the_works_name_and_the_search(pg):
    """UR6 (two reviewers, 2026-11-29): no buttons repeated in the band - the work's name (a dot while unsaved; a click
    saves) and Ctrl+K's search, centred and wide."""
    pg.set_viewport_size({"width": 1920, "height": 1000})
    open_files(pg, "run_a.csv")
    name = pg.locator(".top-center .work-name")
    assert name.inner_text().startswith("Untitled") and "Ctrl+S" in name.get_attribute("title")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".top-center .work-name.unsaved .work-dot")
    box = pg.locator(".top-center").bounding_box()
    assert abs(box["x"] + box["width"] / 2 - 960) < 40, box
    assert pg.locator(".top-center .search-trigger").bounding_box()["width"] >= 500
    name.click()                                                       # Save session: the file dialog
    pg.wait_for_selector(".crumbs input")
    pg.keyboard.press("Escape")


def test_palette_one_confluence_entry_and_shortcuts_on_the_right(pg):
    """UR20: Ctrl+K has one *Confluence…* entry whose four ways open as a second list (Backspace goes back); the
    right column holds the shortcut, not the category; "Clear: the report" goes on in lower case."""
    open_files(pg, "run_a.csv")
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "Confluence")
    assert pg.locator(".pal-item[data-cmd=confluence]").count() == 1
    assert pg.locator(".pal-item[data-cmd=cfplot], .pal-item[data-cmd=cliptab]").count() == 0
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".pal-item[data-cmd=cfplot]")
    assert pg.locator(".pal-item[data-cmd^=c][data-cmd$=tab], .pal-item[data-cmd^=c][data-cmd$=plot]").count() == 4
    assert pg.locator(".pal-head", has_text="Confluence…").count() == 1
    pg.keyboard.press("Backspace")
    pg.wait_for_selector(".pal-item[data-cmd=confluence]")
    pg.fill(".palette-input", "Settings")
    row = pg.locator(".pal-item[data-cmd=settings]")
    assert row.locator(".grp").inner_text().strip() == ""                         # no category beside it
    assert row.locator(".pal-keys").inner_text().strip() == "Ctrl+,"
    pg.fill(".palette-input", "Clear the report")
    assert "Clear: the report" in pg.locator(".pal-item[data-cmd=clearreport]").inner_text()
    pg.keyboard.press("Escape")


@pytest.mark.parametrize("width", [1280, 900, 800])
@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_window_does_not_scroll_sideways_at_900(pg, lang, width):
    """R48-F3: the top bar and the rest fit a 900 px window (with a file open, the side panel and the Inspector);
    REV B5: and an 800 px one - the top row's parts side by side, none over another (the work's name and the search
    covered File before), the playback row inside the stage."""
    open_files(pg, "run_a.csv")
    pg.evaluate(f"window.__sv.setState({{ lang: '{lang}', inspectorOpen: true }})")
    pg.set_viewport_size({"width": width, "height": 700})
    pg.wait_for_function("document.documentElement.scrollWidth <= innerWidth")
    apart = """() => { const r = (s) => document.querySelector(s).getBoundingClientRect();
        const a = r('.top-start'), c = r('.top-center'), e = r('.top-end'), tl = document.querySelector('.timeline');
        const [lo, mid, hi] = [a, c, e].sort((x, y) => x.left - y.left);
        return lo.right <= mid.left + 1 && mid.right <= hi.left + 1 && c.width >= 70
          && (!tl || tl.scrollWidth <= tl.clientWidth + 1); }"""
    for area in ("recordings", "sweeps", "report"):
        pg.evaluate(f"window.__sv.setState({{ area: '{area}' }})")
        pg.wait_for_timeout(400)
        assert pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), area
        if area == "recordings":
            assert pg.evaluate(apart), area
            # C1: the work's name whole ("Untitled" was "U…" at 1280 px)
            assert pg.evaluate("(() => { const e = document.querySelector('.work-name-text'); "
                               "return e.scrollWidth <= e.clientWidth + 1; })()"), area


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_search_in_the_top_bar_is_not_clipped(pg, lang):
    """R48-J1: at 1280 px the search shows its whole word and key ("Comma… Ctrl K" before); at 1000 and 900 it is the
    icon (and key while there is room) with nothing cut; the bar never wraps or scrolls sideways."""
    open_files(pg, "run_a.csv")
    pg.evaluate(f"window.__sv.setState({{ lang: '{lang}' }})")
    for w in (1280, 1000, 900):
        pg.set_viewport_size({"width": w, "height": 700})
        pg.wait_for_timeout(300)
        r = pg.evaluate("""() => { const b = document.querySelector('.search-trigger'), s = b.querySelector('span:not(.kbd)'),
            bar = document.querySelector('.topbar');
          return { btn: b.scrollWidth <= b.clientWidth, text: s.offsetParent === null || s.scrollWidth <= s.clientWidth,
                   bar: bar.scrollWidth <= bar.clientWidth, one_row: bar.clientHeight < 60, doc: document.documentElement.scrollWidth <= innerWidth } }""")
        assert all(r.values()), (w, r)
