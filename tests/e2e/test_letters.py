"""KEY-1 (owner, 2026-12-28: "as much as possible with the keyboard alone"): Ctrl+J puts a letter on every control in sight, typed to press it - in
every area, over a menu and a dialog, from a field, and on a Hebrew keyboard."""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_files, pg, set_language  # noqa: E402,F401


def _letter(pg, sel):
    """The letters drawn on this control: the mark at its corner (it follows a control that moves, within a moment)."""
    return pg.wait_for_function("""(sel) => { const el = [...document.querySelectorAll(sel)].find((e) => e.getClientRects().length), r = el.getBoundingClientRect(), rtl = document.documentElement.dir === 'rtl';
      const x = Math.max(0, Math.min(innerWidth - 18, rtl ? r.right - 12 : r.left - 4)), y = Math.max(0, Math.min(innerHeight - 16, r.top - 5));
      return [...document.querySelectorAll('.letters kbd')].find((k) => Math.abs(parseFloat(k.style.left) - x) < 1 && Math.abs(parseFloat(k.style.top) - y) < 1)?.dataset.letter ?? null; }""", arg=sel, timeout=10000).json_value()


def _show(pg):
    pg.keyboard.press("Control+j")
    pg.wait_for_selector(".letters kbd")


def _type(pg, letters):
    for x in letters:
        pg.keyboard.press(x)
    pg.wait_for_selector(".letters", state="detached")


def test_a_letter_presses_a_button_a_menu_and_a_dialog(pg):
    open_files(pg, "run_a.csv")
    _show(pg)
    letters = pg.evaluate("[...document.querySelectorAll('.letters kbd')].map((k) => k.dataset.letter)")
    assert len(letters) == len(set(letters)) > 10
    _type(pg, _letter(pg, "button[aria-label='Settings'], button[title^='Settings']"))
    pg.wait_for_selector("[role=dialog]")
    # over a dialog: only its own controls
    _show(pg)
    assert pg.evaluate("""[...document.querySelectorAll('.letters kbd')].every((k) => { const d = document.querySelector('[role=dialog]').getBoundingClientRect(), x = parseFloat(k.style.left), y = parseFloat(k.style.top);
      return x > d.left - 10 && x < d.right + 10 && y > d.top - 10 && y < d.bottom + 10; })""")
    pg.keyboard.press("Escape")                                       # the letters go, the dialog stays
    pg.wait_for_selector(".letters", state="detached")
    assert pg.locator("[role=dialog]").count() == 1
    pg.keyboard.press("Escape")
    pg.wait_for_selector("[role=dialog]", state="detached")


def test_from_a_field_and_a_field_gets_the_caret(pg):
    open_files(pg, "run_a.csv")
    box = "input[type=search], .data-search input, input[placeholder*='earch']"
    _show(pg)
    _type(pg, _letter(pg, box))
    assert pg.evaluate("document.activeElement.tagName") == "INPUT"
    pg.keyboard.type("sp")
    _show(pg)                                                           # from inside it: nothing is typed into it
    pg.keyboard.press("Escape")
    assert pg.evaluate("document.activeElement.value") == "sp"


def test_on_a_hebrew_keyboard(pg):
    """The letter is the one printed on the key, whatever the layout types."""
    set_language(pg, "he")
    pg.evaluate("window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ח', code: 'KeyJ', ctrlKey: true, bubbles: true, cancelable: true }))")
    pg.wait_for_selector(".letters kbd")
    pg.evaluate("[...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'מעטפות ריצה').id = 'to-sweeps'")
    for x in _letter(pg, "#to-sweeps"):
        pg.evaluate("c => window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ש', code: 'Key' + c.toUpperCase(), bubbles: true, cancelable: true }))", x)
    pg.wait_for_function("window.__sv.state().area === 'sweeps'")
    assert pg.locator(".letters").count() == 0


def test_a_letter_stays_on_its_control_when_it_moves(pg):
    open_files(pg, "run_a.csv")
    _show(pg)
    sel = "button[aria-label='Settings'], button[title^='Settings']"
    was = _letter(pg, sel)
    pg.evaluate("document.querySelector('.topbar').style.paddingTop = '40px'")
    assert _letter(pg, sel) == was


def test_f6_goes_from_part_to_part_and_back(pg):
    open_files(pg, "run_a.csv")
    part = "(() => { const a = document.activeElement; return a.closest('header, nav, main, aside, footer, [role=region]')?.className ?? ''; })()"
    seen = []
    for _ in range(3):
        pg.keyboard.press("F6")
        seen.append(pg.evaluate(part))
    assert len(set(seen)) == 3, seen
    pg.keyboard.press("Shift+F6")
    assert pg.evaluate(part) == seen[1]
