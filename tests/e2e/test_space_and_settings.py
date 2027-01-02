"""RV11 (review B7, B9): Space after a click on a toolbar button is still the plots' key (it used to press the focused
button again); the camera's following lives under Map in Settings, beside the camera of a new Map.
KB-1: Space fits the view (as MATLAB's SDI) and C is the cursor; Settings can give Space back to the cursor; the keys
work on a Hebrew layout; Space presses a button the keyboard reached; no key acts through a dialog or a menu."""
import pytest

pytest.importorskip("playwright.sync_api")
from conftest import settings_section, until  # noqa: E402
from test_features import env, open_files, pg, sig  # noqa: E402,F401

LINKED = "(() => { const s = window.__sv.state(); return s.ws.tabs.find((t) => t.id === s.ws.activeTab).linkX !== false; })()"
ZOOMED = "Object.values(window.__sv.state().ranges).some((r) => r)"


def _plot(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .chip")
    pg.wait_for_selector(".plot .u-over")


def _zoom(pg):
    pg.evaluate("(() => { const s = window.__sv.state(); s.set({ ranges: { [s.ws.activeTab]: [5, 10] } }); })()")
    pg.wait_for_function(ZOOMED)


def test_space_after_a_toolbar_click_is_the_plots_key(pg):
    _plot(pg)
    pg.evaluate("window.__sv.state().commit((ws) => { const p = ws.tabs[0].plots[0]; ws.tabs[0].rows = 2; ws.tabs[0].plots.push({ ...structuredClone(p), id: 'px2' }); return ws; })")   # (two plots: a link to switch)
    linked = pg.evaluate(LINKED)
    pg.locator(".stage-bar .link-x").click()                                   # the button keeps the focus
    after = pg.evaluate(LINKED)
    assert after != linked
    _zoom(pg)
    pg.keyboard.press("Space")
    pg.wait_for_function(f"!({ZOOMED})")                                        # Space fitted the view
    assert pg.evaluate(LINKED) == after                                        # the button was not pressed again
    assert not pg.evaluate("window.__sv.state().cursor.on")                    # and Space is not the cursor any more


def test_space_fits_c_is_the_cursor_and_the_change_is_said_once(pg):
    _plot(pg)
    _zoom(pg)
    pg.locator(".plot.active .u-over").click(position={"x": 60, "y": 40})      # the focus on the plot (a focus stop)
    assert pg.evaluate("document.activeElement.classList.contains('plot')")
    pg.keyboard.press("Space")
    pg.wait_for_function(f"!({ZOOMED})")
    toast = pg.locator(".toast", has_text="Space now fits the view")
    toast.wait_for()                                                           # said the first time only
    pg.keyboard.press("Escape")
    toast.wait_for(state="detached")
    _zoom(pg)
    pg.keyboard.press("Space")
    pg.wait_for_function(f"!({ZOOMED})")
    assert pg.locator(".toast", has_text="Space now fits the view").count() == 0
    on = pg.evaluate("window.__sv.state().cursor.on")
    pg.keyboard.press("c")
    pg.wait_for_function(f"window.__sv.state().cursor.on === {'false' if on else 'true'}")
    # Settings: Space is the cursor again, as before
    settings_section(pg, "keys")
    pg.locator(".key-list li[data-key=cursor] .key-now").click()                # (KB-2: a key like the others; it was Fit's: swapped)
    pg.keyboard.press("Space"); pg.locator(".key-swap").click()
    pg.locator(".key-list li[data-key=cursor] .kbd", has_text="Space").wait_for()
    pg.keyboard.press("Escape")
    pg.wait_for_function("!window.__sv.state().settingsOpen")
    now = pg.evaluate("window.__sv.state().cursor.on")
    _zoom(pg)
    pg.locator(".plot.active .u-over").click(position={"x": 60, "y": 40})
    pg.keyboard.press("Space")
    pg.wait_for_function(f"window.__sv.state().cursor.on === {'false' if now else 'true'}")
    assert pg.evaluate(ZOOMED)
    pg.evaluate("window.__sv.setState({ keymap: { set: 'own', keys: {} } })")


def test_keys_on_a_hebrew_layout(pg):
    _plot(pg)
    # what a Hebrew layout sends: the layout's character in `key`, the key's place in `code`
    send = """([key, code, ctrl]) => document.body.dispatchEvent(new KeyboardEvent('keydown', { key, code, ctrlKey: !!ctrl, bubbles: true, cancelable: true }))"""
    pg.evaluate(send, ["ב", "KeyC"])
    pg.wait_for_function("window.__sv.state().cursor.on")
    pg.evaluate(send, ["ג", "KeyD"])
    pg.wait_for_function("window.__sv.state().cursor.dual")
    _zoom(pg)
    pg.evaluate(send, ["ר", "KeyR"])
    pg.wait_for_function(f"!({ZOOMED})")
    n = pg.evaluate("window.__sv.state().ws.tabs[0].plots[0].signals.length")
    pg.evaluate(send, ["ז", "KeyZ", True])                                      # Ctrl+Z
    pg.wait_for_function(f"window.__sv.state().ws.tabs[0].plots[0].signals.length === {n - 1}")
    pg.evaluate(send, ["ל", "KeyK", True])                                      # Ctrl+K
    pg.wait_for_selector(".palette-input")
    assert pg.evaluate("window.__sv.state().paletteOpen")
    pg.keyboard.press("Escape")
    pg.keyboard.press("KeyR")                                                  # the key by its place, as Playwright sends it


def test_space_presses_a_button_the_keyboard_reached(pg):
    _plot(pg)
    _zoom(pg)
    pg.evaluate("document.querySelector('.topbar [aria-label=\"Settings\"]').focus()")
    pg.keyboard.press("Shift+Tab")                                             # the keyboard moves the focus ...
    pg.keyboard.press("Tab")                                                   # ... and comes back to Settings
    assert pg.evaluate("document.activeElement.getAttribute('aria-label')") == "Settings"
    pg.keyboard.press("Space")
    pg.wait_for_function("window.__sv.state().settingsOpen")                   # the button was pressed
    assert pg.evaluate(ZOOMED)                                                 # the plots were left alone
    assert not pg.evaluate("window.__sv.state().cursor.on")
    assert pg.evaluate("document.querySelector('.dialog.settings').getAttribute('aria-modal')") == "true"
    pg.keyboard.press("Escape")
    pg.wait_for_function("!window.__sv.state().settingsOpen")
    # the focus is back on what opened the dialog
    pg.wait_for_function("document.activeElement.getAttribute('aria-label') === 'Settings'")


def test_no_key_acts_through_a_dialog_or_a_menu(pg):
    _plot(pg)
    _zoom(pg)
    pg.evaluate("window.__sv.setState({ helpOpen: false, settingsOpen: true })")
    pg.wait_for_selector(".dialog.settings")
    pg.evaluate("document.querySelector('.dialog.settings').focus()")
    for k in ["c", "d", "p", "m", "r", "l", "i", "1", "PageDown"]:
        pg.keyboard.press(k)
    st = pg.evaluate("(() => { const s = window.__sv.state(); return [s.cursor.on, s.cursor.dual, !!s.playing, s.soloPlot] })()")
    assert st == [False, False, False, False], st
    assert pg.evaluate(ZOOMED) and pg.evaluate(LINKED)
    pg.keyboard.press("Escape")                    # LK-1: Settings' search has the focus - the first Esc empties what was typed
    if pg.evaluate("window.__sv.state().settingsOpen"):
        pg.keyboard.press("Escape")
    pg.wait_for_function("!window.__sv.state().settingsOpen")
    # a menu: the stage bar's More
    pg.locator(".stage-bar .stage-more").click()
    pg.wait_for_selector(".menu.ctx")
    for k in ["c", "d", "p", "r"]:
        pg.keyboard.press(k)
    st = pg.evaluate("(() => { const s = window.__sv.state(); return [s.cursor.on, s.cursor.dual, !!s.playing] })()")
    assert st == [False, False, False], st
    assert pg.evaluate(ZOOMED)
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".menu.ctx", state="detached")
    pg.wait_for_function("document.activeElement.classList.contains('stage-more')")   # the focus back on its opener


def test_the_time_axis_from_the_keyboard(pg):
    _plot(pg)
    pg.locator(".plot.active .u-over").click(position={"x": 60, "y": 40})
    pg.keyboard.press("+")
    pg.wait_for_function(ZOOMED)
    a = pg.evaluate("Object.values(window.__sv.state().ranges).find((r) => r)")
    pg.keyboard.press("Control+ArrowRight")
    pg.wait_for_function(f"Object.values(window.__sv.state().ranges).find((r) => r)[0] > {a[0]}")
    pg.keyboard.press("t")
    pg.wait_for_function(f"!({ZOOMED})")
    pg.keyboard.press("Control+b")
    pg.wait_for_function("window.__sv.state().panel !== 'data'")
    pg.keyboard.press("Control+b")
    pg.wait_for_function("window.__sv.state().panel === 'data'")
    # Ctrl+K finds the empty plot's *Automatic report* by its name (KB-1 item 7)
    pg.keyboard.press("Control+k")
    pg.keyboard.type("Automatic report")
    pg.locator("[role=option]", has_text="Automatic report").first.wait_for()
    pg.keyboard.press("Escape")


def test_camera_following_is_under_map(pg):
    settings_section(pg, "map")
    row = pg.locator(".set-map .set-row", has_text="Camera following an object")
    row.wait_for()
    assert row.count() == 1
    assert pg.locator(".set-row", has_text="Camera following an object").count() == 1   # one place


OUTSIDE = """() => { const out = []; const W = innerWidth, H = innerHeight;
  for (const el of document.querySelectorAll('button, select, input, [role=button]')) {
    if (el.offsetParent === null) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || (r.right <= W + 1 && r.bottom <= H + 1 && r.left >= -1 && r.top >= -1)) continue;
    let p = el.parentElement, reach = false;                 // outside the window: a scroller must lead to it
    while (p && !reach) { const cs = getComputedStyle(p); reach = /(auto|scroll)/.test(cs.overflowX + cs.overflowY); p = p.parentElement; }
    if (!reach) out.push(el.getAttribute('aria-label') || el.textContent || el.className);
  } return out; }"""


def test_text_size_reaches_200_and_every_control_stays_reachable(pg):
    _plot(pg)
    pg.keyboard.press("c")
    for _ in range(5):
        pg.keyboard.press("Control+=")
    pg.wait_for_function("window.__sv.state().uiScale === 2")
    pg.wait_for_function("getComputedStyle(document.documentElement).fontSize === '26px'")
    assert pg.evaluate(OUTSIDE) == []
    pg.set_viewport_size({"width": 1100, "height": 700})
    pg.wait_for_timeout(600)
    assert pg.evaluate(OUTSIDE) == []
    pg.keyboard.press("Control+0")
    pg.wait_for_function("window.__sv.state().uiScale === 1")
    assert not pg.evaluate(ZOOMED)                                              # Ctrl+Plus never zoomed the plot


def test_sweeps_steps_from_the_keyboard(pg):
    """KB-1: Alt+1 - 4 are the steps (never a bare digit: 7bc7384c), PgDn / PgUp the step's views, Ctrl+Enter its main button - the control on screen is
    pressed, so each key does what its click does."""
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_selector(".sw-welcome, .sw-study-wrap")
    if pg.locator(".sw-welcome").count():
        pg.locator(".sw-examples").click()
        pg.locator(".menu.ctx button", has_text="two sweeps, merged").click()
    pg.wait_for_selector(".sw-flow")
    flow = "document.querySelector('.sw-flow').dataset.flow"
    pg.evaluate("document.activeElement.blur()")
    for key, step in (("Digit1", "columns"), ("Digit3", "results"), ("Digit2", "data"), ("Digit3", "results")):
        pg.keyboard.press(f"Alt+{key}")
        pg.wait_for_function(f"{flow} === '{step}'")
    # Results is one picture (1372b569: its views' tabs went under More); its charts have a row, a point per combination / run
    pg.locator(".fr-more", has_text="More").click()
    pg.locator(".menu.ctx button", has_text="Charts and maps").click()
    tabs = ".sw-flow [role=tablist] [role=tab]"
    pg.wait_for_selector(tabs)
    first = pg.evaluate(f"[...document.querySelectorAll('{tabs}')].findIndex((t) => t.getAttribute('aria-selected') === 'true')")
    pg.keyboard.press("PageDown")
    pg.wait_for_function(f"[...document.querySelectorAll('{tabs}')].findIndex((t) => t.getAttribute('aria-selected') === 'true') !== {first}")
    pg.keyboard.press("PageUp")
    pg.wait_for_function(f"[...document.querySelectorAll('{tabs}')].findIndex((t) => t.getAttribute('aria-selected') === 'true') === {first}")
    # a digit alone goes nowhere, beside a field or in one: a number typed never takes the page away
    for d in "123":
        pg.keyboard.press(d)
    pg.wait_for_timeout(300)
    assert pg.evaluate(flow) == "results"
    pg.keyboard.press("Alt+Digit1")
    pg.wait_for_function(f"{flow} === 'columns'")
    box = pg.locator(".gw-inline input[data-op='<=']").first                        # Good when: a number is typed here
    box.click(); pg.keyboard.press("3")
    pg.wait_for_timeout(300)
    assert pg.evaluate(flow) == "columns" and box.input_value() == "3"


def test_a_table_that_joins_leaves_the_charts_their_choice(pg):
    """The moment the test above fell on: while the answer for a table that had just joined was on its way, Charts and maps was an empty page that said
    "Reading..." - no way back, no row to choose what a point is, and PgUp went nowhere."""
    combine, answer = [], []
    # the joined table waits until the charts are on the screen. Its preview (what the merge would give) is asked at the same address, now before it
    # and now after it: held as well, the one let go was sometimes the preview, and the merge stayed here for ever
    pg.route("**/api/sweep/combine", lambda r: r.continue_() if r.request.post_data_json.get("preview") else combine.append(r))
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.locator(".sw-examples").click()
    with pg.expect_request(lambda r: r.url.endswith("/api/sweep/combine") and not r.post_data_json.get("preview")):
        pg.locator(".menu.ctx button", has_text="two sweeps, merged").click()
    until(pg, here="window.__svSweeps.state().studies[0]?.tables.length === 2", answered="window.__svSweeps.state().studies[0]?.answer")
    pg.evaluate("document.activeElement.blur()")
    pg.keyboard.press("Alt+Digit3")
    pg.locator(".fr-more", has_text="More").click()
    pg.locator(".menu.ctx button", has_text="Charts and maps").click()
    on = "document.querySelector('.sw-flow .sw-line-per [role=tab][aria-selected=true]')?.dataset.tab"
    until(pg, sets=f"{on} === 'sets'")
    pg.keyboard.press("PageDown")
    until(pg, runs=f"{on} === 'runs'", answered="window.__svSweeps.idle()")
    pg.route("**/api/sweep/evaluate", answer.append)                            # ... and its answer until PgUp was pressed
    held, = combine
    held.continue_()
    until(pg, joined="window.__svSweeps.state().studies[0].tables.length === 3 && !window.__svSweeps.state().studies[0].answer",
          reading="document.querySelector('.fr-answer').textContent.startsWith('Reading')")
    assert pg.evaluate(on) == "runs"                                             # what was chosen stands
    pg.keyboard.press("PageUp")
    until(pg, back=f"{on} === 'sets'")
    assert pg.locator(".fr-back").is_visible()
    pg.unroute("**/api/sweep/evaluate")
    for r in answer:
        r.continue_()
    until(pg, drawn="document.querySelector('.sw-flow .sw-desk')", idle="window.__svSweeps.idle()")
    assert pg.evaluate(on) == "sets"
