"""T23: a note on the span covers the time between the two cursors (Shift+N: an action of its own name) - a shaded span on the time plots,
"a – b" in the Inspector, and in the report."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg, sig  # noqa: E402,F401


def test_note_over_a_time_range(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    pg.evaluate("window.__sv.setState({ cursor: { on: true, dual: true, t1: 22, t2: 8, active: 2 } })")
    pg.keyboard.press("Shift+N")
    assert "From 8 to 22 s" in pg.locator(".dialog").inner_text()
    pg.locator(".dialog textarea, .dialog input").first.fill("climb")
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_function("(window.__sv.state().ws.notes || []).some(n => n.text === 'climb' && n.t === 8 && n.t2 === 22)")
    pg.evaluate("window.__sv.setState({ inspectorOpen: true })")
    assert "8 – 22" in pg.locator(".notes-list li").first.inner_text().replace("\u2009", " ")
    # the span is shaded: a pixel inside it has the note colour mixed in, one outside does not
    shade = """([f]) => { const u = document.querySelector('.plot .u-over').getBoundingClientRect();
      const c = document.querySelector('.plot canvas'); const r = c.getBoundingClientRect(); const k = c.width / r.width;
      const x = (u.left - r.left + u.width * f) * k, y = (u.top - r.top + 6) * k;
      const d = c.getContext('2d').getImageData(Math.round(x), Math.round(y), 1, 1).data; return [d[0], d[1], d[2]]; }"""
    inside, outside = pg.evaluate(shade, [15 / 30]), pg.evaluate(shade, [27 / 30])
    assert inside != outside and inside[2] >= inside[0], (inside, outside)
    # NC-5: a note at the cursor is at one moment, also with two cursors on screen (it covered half the picture)
    pg.evaluate("window.__sv.setState({ cursor: { on: true, dual: true, t1: 5, t2: 22, active: 1 } })")
    pg.keyboard.press("n")
    assert "At 5 s" in pg.locator(".dialog").inner_text()
    pg.locator(".dialog textarea, .dialog input").first.fill("start")
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_function("(window.__sv.state().ws.notes || []).some(n => n.text === 'start' && n.t === 5 && n.t2 === undefined)")


def test_ana_a_span_note_link_and_notes_stepped(pg):
    """ANA B4: a span note's link brings both cursors and the span back; F11: ] / [ step through the notes."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_selector(".plot .u-over")
    pg.evaluate("""window.__sv.setState({ ws: { ...window.__sv.state().ws, notes: [
        { id: 'n1', t: 8, t2: 12, text: 'span' }, { id: 'n2', t: 25, text: 'late' }] } })""")
    pg.evaluate("window.__sv.setState({ inspectorOpen: true })")
    pg.locator(".notes-list li .pchange").first.click()
    pg.wait_for_function("(() => { const c = window.__sv.state().cursor; return c.on && c.dual && c.t1 === 8 && c.t2 === 12; })()")
    pg.evaluate("window.__sv.setState({ cursor: { on: true, dual: false, t1: 20, t2: null, active: 1 }, condFocus: null })")
    pg.locator(".plot .u-over").first.hover()
    pg.keyboard.press("]")
    pg.wait_for_function("window.__sv.state().cursor.t1 === 25")
    pg.keyboard.press("[")
    pg.wait_for_function("window.__sv.state().cursor.t1 < 25")
