"""CO-1 (owner, 2026-12-23: "each time I added a column and pressed Enter, it put it somewhere and I had to look for it
to set the rest"): the Columns table typed as a spreadsheet - the rows stay where they were made, moved by the keyboard,
pasted from Excel; the command of Next runs goes in their order; a column with no values says so."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweeps_workspace import _field, _flow, _study, _to_sweeps  # noqa: E402

ORDER = "[...document.querySelectorAll('.pl-cols tr[data-col]')].map((r) => r.dataset.col).join()"
FOCUS = ("(() => { const e = document.activeElement, r = e.closest('tr[data-col]'); "
         "return (r ? r.dataset.col + ' ' : '') + (e.matches('.pl-new') ? 'new' : e.matches('.pl-text') ? 'values' : e.tagName + '/' + e.closest('td')?.cellIndex) })()")
SHOTS = os.environ.get("SV_SHOTS")


def _nothing(pg):
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector(".pl-cols .pl-new")


def _is(pg, expr, value):
    pg.wait_for_function(f"{expr} === {json.dumps(value)}")


def _type(pg, *lines):
    """The keyboard only, from the empty row: name, Enter, values, Enter."""
    pg.locator(".pl-add").click()
    _is(pg, FOCUS, "new")
    for name, values in lines:
        pg.keyboard.type(name)
        pg.keyboard.press("Enter")
        _is(pg, FOCUS, f"{name} values")
        pg.keyboard.type(values)
        pg.keyboard.press("Enter")
        _is(pg, FOCUS, "new")


def _paste(pg, text):
    pg.evaluate("""t => { const e = document.querySelector('.pl-new'); e.focus(); const d = new DataTransfer(); d.setData('text/plain', t);
        e.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); }""", text)


def _role(pg, name, role):
    pg.locator(f".pl-cols tr[data-col={name}] select.sw-role").select_option(role)
    pg.wait_for_selector(f".pl-cols tr[data-col={name}][data-role={role}]")


def _shot(pg, name):
    if SHOTS:
        pg.screenshot(path=os.path.join(SHOTS, f"{name}.png"))


def test_a_list_is_typed_with_the_keyboard_and_each_row_stays_in_its_place(pg):
    _nothing(pg)
    _type(pg, ("wind", "0, 5"), ("azimuth", "10, 20"), ("miss", ""), ("distance", "1000, 1500"))
    _is(pg, ORDER, "wind,azimuth,miss,distance")
    _role(pg, "wind", "hold")
    _role(pg, "miss", "output")
    _is(pg, ORDER, "wind,azimuth,miss,distance")                               # it jumped below the parameters
    # Tab makes the column too, and goes on cell by cell
    pg.locator(".pl-new").focus()
    pg.keyboard.type("height")
    pg.keyboard.press("Tab")
    _is(pg, FOCUS, "height values")
    pg.keyboard.type("1:1:3")
    pg.keyboard.press("Tab")                                                   # its at least (a parameter has one)
    _is(pg, FOCUS, "height INPUT/4")
    _is(pg, "document.querySelector('.pl-cols tr[data-col=height] .pl-count').innerText", "3")
    # a rename keeps the row and the way of the Tab; a name there already is not taken twice
    pg.locator(".pl-cols tr[data-col=height] .sw-col-name input").focus()
    pg.keyboard.press("Control+a")
    pg.keyboard.type("alt")
    pg.keyboard.press("Tab")
    _is(pg, FOCUS, "alt SELECT/1")
    pg.locator(".pl-new").focus()
    pg.keyboard.type("azimuth")
    pg.keyboard.press("Enter")
    _is(pg, FOCUS, "azimuth values")
    _is(pg, ORDER, "wind,azimuth,miss,distance,alt")
    _field(pg, ".pl-cols tr[data-col=alt] .sw-col-name input", "wind")       # a name taken: said, and the cell as it was
    pg.locator(".toast", has_text="already a column named").first.wait_for()
    assert pg.locator(".pl-cols tr[data-col=alt] .sw-col-name input").input_value() == "alt"
    pg.locator(".pl-cols tr[data-col=azimuth] .pl-text").focus()
    # the study's Undo with nothing typed in the cell: the last edits back, the focus in the table
    pg.keyboard.press("Control+z")
    _is(pg, ORDER, "wind,azimuth,miss,distance,height")
    _is(pg, FOCUS, "azimuth values")


def test_rows_move_by_the_keys_and_the_buttons_and_the_command_follows(pg):
    _nothing(pg)
    _type(pg, ("azimuth", "10, 20"), ("distance", "1000, 1500"), ("wind", "0, 5"))
    _role(pg, "wind", "hold")
    pg.locator(".pl-cols tr[data-col=wind] .pl-text").focus()
    pg.keyboard.press("Control+a")
    pg.keyboard.type("0, 7")                                                  # not left yet: written before the move
    pg.keyboard.press("Alt+ArrowUp")
    _is(pg, ORDER, "azimuth,wind,distance")
    _is(pg, FOCUS, "wind values")
    assert _study(pg, "s.start.scenarios.T1.wind") == [0, 7]
    pg.locator(".pl-cols tr[data-col=wind] select.sw-role").focus()            # anywhere in the row, a list too
    pg.keyboard.press("Alt+ArrowUp")
    _is(pg, ORDER, "wind,azimuth,distance")
    _is(pg, FOCUS, "wind SELECT/1")
    pg.keyboard.press("Alt+ArrowUp")                                          # the first: stays
    _is(pg, FOCUS, "wind SELECT/1")
    pg.locator(".pl-cols tr[data-col=azimuth] [aria-label='Move azimuth down']").click()
    _is(pg, ORDER, "wind,distance,azimuth")
    _is(pg, FOCUS, "azimuth BUTTON/7")
    pg.keyboard.press("Control+z")
    _is(pg, ORDER, "wind,azimuth,distance")
    pg.keyboard.press("Control+y")
    _is(pg, ORDER, "wind,distance,azimuth")
    _flow(pg, "next")
    pg.evaluate("document.querySelector('.rc-how').open = true")
    _field(pg, ".sw-run .su-command", "prog.exe -perdata {{param_count}} {{param_pairs}}")
    pg.wait_for_function("document.querySelector('.sw-run .su-cmd')?.textContent.includes('-perdata 3 wind 0 distance 1000 azimuth 10')")


def test_columns_pasted_from_excel(pg):
    _nothing(pg)
    _type(pg, ("azimuth", "1"),)
    _paste(pg, "distance\t500:250:1500\r\nazimuth\t0:10:180\r\n\t5\r\nwind\t0, 5\tScenario\r\nmiss_m\t\tפלט\r\n")
    _is(pg, ORDER, "azimuth,distance,wind,miss_m")
    pg.locator(".toast", has_text="could not be read: 3").wait_for()
    assert pg.locator(".pl-cols tr[data-col=azimuth] .pl-text").input_value() == "0:10:180"
    assert [pg.locator(".pl-cols tr[data-col]").nth(i).get_attribute("data-role") for i in range(4)] == ["param", "param", "hold", "output"]
    _is(pg, FOCUS, "new")
    _shot(pg, "en_1440_pasted")
    pg.keyboard.press("Control+z")                                            # one Undo
    _is(pg, ORDER, "azimuth")
    assert pg.locator(".pl-cols tr[data-col=azimuth] .pl-text").input_value() == "1"


def test_a_column_with_no_values_says_so(pg):
    _nothing(pg)
    _type(pg, ("azimuth", "1, 2"), ("wind", ""), ("gust", ""), ("distance", ""))
    _role(pg, "wind", "hold")
    _role(pg, "gust", "hold")
    assert pg.locator(".pl-cols tr[data-col=wind] .pl-no-values").inner_text() == "no values yet - it will not be sent"
    assert pg.locator(".pl-no-values").count() == 3
    for lang, width in (("en", 1440), ("en", 1280), ("he", 1440), ("he", 1280)):
        pg.set_viewport_size({"width": width, "height": 900})
        set_language(pg, lang)
        assert pg.evaluate("(() => { const w = document.querySelector('.pl-cols').closest('.sw-table-wrap'); return w.scrollWidth <= w.clientWidth + 1; })()")
        _shot(pg, f"{lang}_{width}_columns")
    set_language(pg, "en")
    _flow(pg, "next")
    assert pg.locator(".rc-next .rc-setup").inner_text() == "values for distance"
    assert "wind, gust: not sent" in pg.locator(".rc-next .rc-no-values").inner_text()
    pg.locator(".rc-no-values").scroll_into_view_if_needed()
    _shot(pg, "en_1280_next")
    set_language(pg, "he")
    _shot(pg, "he_1280_next")
    set_language(pg, "en")
    pg.locator(".rc-no-values button").click()
    for name, text in (("wind", "0, 5"), ("gust", "3"), ("distance", "1000")):
        _field(pg, f".pl-cols tr[data-col={name}] .pl-text", text)
        pg.wait_for_selector(f".pl-cols tr[data-col={name}] .pl-no-values", state="detached")
    _flow(pg, "next")
    assert pg.locator(".rc-no-values").count() == 0
