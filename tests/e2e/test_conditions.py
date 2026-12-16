"""Investigation step 2: named conditions - written, found from a selection, edited with a live
count, stepped through, combined, hidden, deleted with undo.

    python -m pytest tests/e2e/test_conditions.py -q
"""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, span_action, env, menu_item, open_files, pg, sig  # noqa: E402,F401


def _panel(pg):
    pg.click("nav.rail button[aria-label='Investigate']")
    pg.wait_for_selector(".investigate")


def _new(pg, name, text):
    pg.click(".cond-new")
    pg.fill(".cond-name-in", name)
    pg.fill(".cond-editor [aria-label='When']", text)
    pg.wait_for_function("/stretch/.test(document.querySelector('.cond-preview').textContent)")


def test_write_a_condition_and_step_to_it(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    _panel(pg)
    _new(pg, "Fast", "Speed > 30")
    assert "1 stretch" in pg.inner_text(".cond-preview")
    pg.click(".cond-save")
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).length === 1")
    pg.wait_for_function("Object.values(window.__sv.state().condResults).length === 1")
    assert pg.inner_text(".cond-count").strip() == "1"
    pg.click(".cond-name")                                             # the next stretch: cursors on it
    pg.wait_for_function("window.__sv.state().cursor.dual && window.__sv.state().condFocus !== null")
    c = S(pg, "s.cursor")
    assert 3 < c["t1"] < 7 and 17 < c["t2"] < 22


def test_find_similar_from_the_selection(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 1")
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, dual: true, t1: 8, t2: 12, active: 1 } })")
    span_action(pg, "Find similar")
    pg.wait_for_selector(".cond-editor")
    text = pg.input_value(".cond-editor [aria-label='When']")
    assert text.startswith("Speed > ")
    pg.wait_for_function("/stretch/.test(document.querySelector('.cond-preview').textContent)")
    pg.click(".cond-save")
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).length === 1")


def test_edit_shows_the_change_and_why_it_never_holds(pg):
    open_files(pg, "run_a.csv")
    _panel(pg)
    _new(pg, "Fast", "Speed > 30")
    pg.click(".cond-save")
    pg.wait_for_function("Object.values(window.__sv.state().condResults).length === 1")
    pg.click(".cond-more"); menu_item(pg, "Edit")
    pg.fill(".cond-editor [aria-label='When']", "Speed > 99")
    pg.wait_for_function("/1 → 0/.test(document.querySelector('.cond-preview').textContent)")
    assert "Never holds" in pg.inner_text(".cond-preview") and "Speed" in pg.inner_text(".cond-preview")


def test_combine_hide_and_delete_with_undo(pg):
    open_files(pg, "run_a.csv")
    _panel(pg)
    _new(pg, "Fast", "Speed > 30"); pg.click(".cond-save")
    _new(pg, "High gear", "Gear >= 2"); pg.click(".cond-save")
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).length === 2")
    pg.locator(".cond-more").first.click(); menu_item(pg, "And with: High gear")
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).length === 3")
    pg.wait_for_function("(() => { const s = window.__sv.state(); const c = s.ws.conditions[2]; const r = s.condResults[c.id]; return r && Object.values(r)[0].count >= 1; })()")
    pg.locator(".cond-eye").first.click()
    pg.wait_for_function("window.__sv.state().ws.conditions[0].visible === false")
    pg.locator(".cond-more").first.click(); menu_item(pg, "Delete (and the 1 combined from it)")
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).length === 1")
    pg.locator(".toast", has_text="Condition deleted").locator("button", has_text="Undo").click()
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).length === 3")


def test_a_number_with_an_exponent_in_a_condition(pg):
    """Speed > 3e1 used to look for a signal called e3 / e1 ("missing")."""
    open_files(pg, "run_a.csv")
    _panel(pg)
    _new(pg, "Fast", "Speed > 3e1")
    assert "1 stretch." in pg.inner_text(".cond-preview")


def test_my_conditions_saved_and_added_back(pg):
    """REV-S2: a condition saved to My conditions (the app's folder) is offered on another session and added back."""
    open_files(pg, "run_a.csv")
    _panel(pg)
    _new(pg, "Fast", "Speed > 30")
    pg.click(".cond-save")
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).length === 1")
    pg.click(".cond-more"); menu_item(pg, "Save to my conditions")
    pg.locator(".toast", has_text="saved to my conditions").wait_for(timeout=10000)
    pg.evaluate("window.__sv.setState({ ws: { ...window.__sv.state().ws, conditions: [] } })")   # a new session
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).length === 0")
    pg.click("[data-testid=cond-mine]")
    menu_item(pg, "Fast")
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).map(c => c.text).join() === 'Speed > 30'")


def test_ana_find_above_on_a_line_and_step(pg):
    """ANA F7: Find ▸ Above <the value at the cursor> on a line's chip makes a condition (the server's, on all the
    data), focuses it and shows its first stretch; ] steps to the next. Rises / largest in view too."""
    open_files(pg, "run_a.csv")
    sig(pg, "Gear").click()                                 # 0..4, a step every 6 s: Above 2.5 holds from 18 s on
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 1")
    pg.evaluate("window.__sv.setState({ cursor: { on: true, dual: false, t1: 3, t2: null, active: 1 } })")
    pg.wait_for_function("Object.values(window.__sv.state().cvals).some(v => v && v[0] === 0)")
    pg.locator(".plot .chip").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Find").first.hover()
    pg.locator(".menu.ctx button", has_text="Each change").first.click()
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).some(c => c.text.startsWith('changes('))")
    pg.wait_for_function("window.__sv.state().condFocus !== null && window.__sv.state().cursor.dual")
    first = S(pg, "s.cursor.t1")
    assert 5.9 < first < 6.1
    pg.locator(".plot .u-over").first.hover()
    pg.keyboard.press("]")
    pg.wait_for_function(f"window.__sv.state().cursor.t1 > {first + 1}")
    assert 11.9 < S(pg, "s.cursor.t1") < 12.1


def test_ana_find_above_the_cursor_value(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("document.querySelectorAll('.plot .chip').length === 1")
    pg.evaluate("window.__sv.setState({ cursor: { on: true, dual: false, t1: 25, t2: null, active: 1 } })")
    pg.wait_for_function("Object.values(window.__sv.state().cvals).some(v => v && v[0] !== null)")
    pg.locator(".plot .chip").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Find").first.hover()
    pg.locator(".menu.ctx button", has_text="Above").first.click()
    pg.wait_for_function("(window.__sv.state().ws.conditions || []).some(c => /^\\{Speed\\} > /.test(c.text))")
    pg.wait_for_function("window.__sv.state().condFocus !== null && window.__sv.state().cursor.dual")
    c = S(pg, "s.cursor")
    assert 2 < c["t1"] < 6 and c["t2"] > 20                  # Speed is above its value at 25 s (about 22) from ~4 s to ~22 s
    assert len(S(pg, "s.zoomHistory")) >= 1
    # Largest in view: the cursor on the max
    pg.locator(".plot .chip").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Find").first.hover()
    pg.locator(".menu.ctx button", has_text="Largest in view").first.click()
    pg.wait_for_function("!window.__sv.state().cursor.dual || window.__sv.state().cursor.t1 > 6")
    pg.wait_for_function("window.__sv.state().cursor.t1 > 6 && window.__sv.state().cursor.t1 < 20")
