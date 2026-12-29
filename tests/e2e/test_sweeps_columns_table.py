"""CO-1 (owner, 2026-12-23: "each time I added a column and pressed Enter, it put it somewhere and I had to look for it
to set the rest"): the Columns table typed as a spreadsheet - the rows stay where they were made, moved by the keyboard,
pasted from Excel; the command of Next runs goes in their order; a column with no values says so."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from columns_ui import good, limit, optimize, part, row_menu, set_kind  # noqa: E402
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweeps_workspace import _field, _flow, _study, _to_sweeps  # noqa: E402

ORDER = "[...document.querySelectorAll('.pl-cols tr[data-col]')].map((r) => r.dataset.col).join()"
FOCUS = ("(() => { const e = document.activeElement, r = e.closest('tr[data-col]'); "
         "return (r ? r.dataset.col + ' ' : '') + (e.matches('.pl-new') ? 'new' : e.matches('.pl-text') ? 'values' : e.tagName + '/' + e.closest('td')?.cellIndex) })()")
SHOTS = os.environ.get("SV_SHOTS")


def _nothing(pg):
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector(".bg-names")


def _is(pg, expr, value):
    pg.wait_for_function(f"{expr} === {json.dumps(value)}")


def _type(pg, *lines):
    """The keyboard only, from the empty row (the box of *How do you want to begin?* on a new study): name, Enter, values, Enter."""
    box = pg.locator(".bg-names") if pg.locator(".bg-names").count() else pg.locator(".pl-new")
    box.click()
    for name, values in lines:
        pg.keyboard.type(name)
        pg.keyboard.press("Enter")
        _is(pg, FOCUS, f"{name} values")
        pg.keyboard.type(values)
        pg.keyboard.press("Enter")
        _is(pg, FOCUS, "new")


def _paste(pg, text):
    if pg.locator(".bg-names").count():                                          # (a new study: its box takes the same text)
        pg.locator(".bg-names").fill(text)
        pg.locator(".bg-names").press("Enter")
        return
    pg.evaluate("""t => { const e = document.querySelector('.pl-new'); e.focus(); const d = new DataTransfer(); d.setData('text/plain', t);
        e.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); }""", text)


def _role(pg, name, role):
    set_kind(pg, name, role)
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
    pg.keyboard.press("Tab")                                                   # its row's menu (a limit on an input is there)
    _is(pg, FOCUS, "height BUTTON/10")
    _is(pg, "document.querySelector('.pl-cols tr[data-col=height] .pl-count').innerText", "3")
    # a rename keeps the row and the way of the Tab; a name there already is not taken twice
    pg.locator(".pl-cols tr[data-col=height] .sw-col-name input").focus()
    pg.keyboard.press("Control+a")
    pg.keyboard.type("alt")
    pg.keyboard.press("Tab")
    _is(pg, FOCUS, "alt INPUT/1")                               # its circle (a parameter's: the first column of the kinds)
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
    pg.locator(".pl-cols tr[data-col=wind] input:checked").focus()              # anywhere in the row, a circle too
    pg.keyboard.press("Alt+ArrowUp")
    _is(pg, ORDER, "wind,azimuth,distance")
    _is(pg, FOCUS, "wind INPUT/2")
    pg.keyboard.press("Alt+ArrowUp")                                          # the first: stays
    _is(pg, FOCUS, "wind INPUT/2")
    row_menu(pg, "azimuth", "Move down")
    _is(pg, ORDER, "wind,distance,azimuth")
    _is(pg, FOCUS, "azimuth BUTTON/10")
    pg.keyboard.press("Control+z")
    _is(pg, ORDER, "wind,azimuth,distance")
    pg.keyboard.press("Control+y")
    _is(pg, ORDER, "wind,distance,azimuth")
    _flow(pg, "next")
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
    assert "Missing: values for distance" in pg.locator(".rb-why").inner_text()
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


def test_values_are_read_as_people_say_them_and_the_kind_is_asked(pg):
    """SF-3 (owner, 2026-12-23): "20-80" was one value without a word. What was understood stands under the field while
    typing; a range with no step is a question with its choices; units are an error with what to put in; each taken in one
    Undo. An input with several values asks whether it is chosen (D5)."""
    _nothing(pg)
    _type(pg, ("azimuth", "40"), ("wind", "0"), ("distance", "1000"))
    az = ".pl-cols tr[data-col=azimuth]"
    assert pg.locator("[data-ask=kind]").count() == 0                          # one value: nothing to ask
    pg.locator(f"{az} .pl-text").fill("40 to 80 step 5")                       # still typing: said already
    pg.locator(f"{az} .rl[data-count='9']").wait_for()
    pg.keyboard.press("Enter")
    _is(pg, "window.__svStudy.state().study.search.params.azimuth.text", "40:5:80")
    _is(pg, f"document.querySelector('{az} .pl-text').value", "40 to 80 step 5")          # the words stay (RES-1 B), and what they were read as is said
    pg.locator(f"{az} .pl-read-as[data-read-as='40:5:80']").wait_for()
    pg.locator(f"{az} [data-ask=kind]").wait_for()
    assert _study(pg, "s.unanswered") == ["azimuth", "wind", "distance"]
    pg.locator(f"{az} [data-kind=param]").click()
    pg.wait_for_selector(f"{az} [data-ask=kind]", state="detached")
    di = ".pl-cols tr[data-col=distance]"
    pg.locator(f"{di} .pl-text").fill("1000-2500")
    pg.locator(f"{di} [data-code=which_step] .rl-fix").first.wait_for()
    assert _study(pg, "s.search.params.distance.text") == "1000"               # not taken as anything yet
    _shot(pg, "en_1440_step")
    pg.locator(f"{di} [data-put='1000:500:2500']").click()
    _is(pg, "window.__svStudy.state().study.search.params.distance.text", "1000:500:2500")
    pg.keyboard.press("Control+z")                                            # one Undo: the value before
    _is(pg, "window.__svStudy.state().study.search.params.distance.text", "1000")
    _field(pg, f"{di} .pl-text", "1000 m, 2000 m")                             # left as it is: kept, and an error
    pg.locator(f"{di} [data-code=units] .rl-fix").click()
    _is(pg, "window.__svStudy.state().study.search.params.distance.text", "1000, 2000")
    _field(pg, ".pl-cols tr[data-col=wind] .pl-text", "0, 5")
    pg.locator(".pl-cols tr[data-col=wind] [data-kind=hold]").click()
    pg.wait_for_selector(".pl-cols tr[data-col=wind][data-role=hold]")
    assert _study(pg, "s.start.scenarios.T1.wind") == [0, 5]
    _field(pg, ".pl-cols tr[data-col=wind] .pl-text", "0-10")                  # a scenario: never one text value
    pg.locator(".pl-cols tr[data-col=wind] .pl-not-taken").wait_for()
    assert _study(pg, "s.start.scenarios.T1.wind") == [0, 5]
    pg.locator(".pl-cols tr[data-col=wind] [data-put='0:5:10']").click()
    pg.wait_for_function("window.__svStudy.state().study.start.scenarios.T1.wind.length === 3")
    pg.locator(".pl-cols tr[data-col=distance] [data-kind=param]").click()
    pg.wait_for_function("document.querySelector('.pl-in-envelope')?.innerText === '54' && document.querySelector('.pl-runs-of').innerText.includes('9 azimuth × 3 wind × 2 distance')")
    for lang in ("en", "he"):
        set_language(pg, lang)
        _shot(pg, f"{lang}_1440_kinds")
    set_language(pg, "en")
    pg.locator(".pl-cols thead [data-help=values]").click()
    pg.locator(".fh-box .fh-example").wait_for()


def test_the_lean_screen_good_when_what_it_is_and_more(pg):
    """T2 / T3 (owner, 2026-12-23: the leaner screens): the answer on top with its reason; *Good when* is one cell opened by a
    press; the value assumed and the value rather taken are said in *What it is*; the parts are cards under the table
    (SWP-4), one in use open; no English line on the Hebrew screen, and not "no values" beside a value."""
    _nothing(pg)
    _paste(pg, "azimuth\t20:20:140\tparameter\nwind\t\tscenario\ngain\t0.6, 1, 1.4\tparameter\t../model/config.xml\npayload\t80, 100, 120\tassumption\nmiss\t\toutput\ntime\t\toutput")
    pg.wait_for_function("document.querySelector('.pl-in-envelope')?.innerText === '63'")
    assert plain(pg.locator(".pl-file[data-source=gain]").inner_text()) == "in config.xml"
    assert pg.locator(".sw-plan aside").count() == 0 and pg.locator(".sw-plan .btn.primary").count() == 1
    # while it is typed: what was understood, not that there is nothing
    pg.locator(".pl-cols tr[data-col=wind] .pl-no-values").wait_for()
    pg.locator(".pl-cols tr[data-col=wind] .pl-text").fill("1")
    pg.wait_for_selector(".pl-cols tr[data-col=wind] .pl-no-values", state="detached")
    pg.wait_for_timeout(600)
    assert pg.locator(".pl-cols tr[data-col=wind] .rl").count() == 0                    # "1" says itself; a range is read back
    pg.locator(".pl-cols tr[data-col=azimuth] .rl[data-count='7']").wait_for()
    # the assumption asked, the preference from the row's menu
    pg.locator(".pl-cols tr[data-col=payload] [data-assumed='100']").click()
    pg.wait_for_function("document.querySelector('.pl-cols tr[data-col=payload] .pl-kind-said')?.innerText === 'assumed 100, may turn out otherwise'")
    assert _study(pg, "s.assumed") == {"payload": 100}
    # T12: said beside the values typed as a list while the caret is in them, with its place kept; from there or from the row's menu
    ask, box = pg.locator(".pl-cols tr[data-col=gain] .pl-prefer"), pg.locator(".pl-cols tr[data-col=gain]").bounding_box()
    assert not ask.is_visible() and pg.locator(".pl-cols tr[data-col=azimuth] .pl-prefer").count() == 0
    pg.locator(".pl-cols tr[data-col=gain] .pl-text").focus()
    assert ask.is_visible() and pg.locator(".pl-cols tr[data-col=gain]").bounding_box() == box
    ask.click()
    pg.locator(".dialog.small select").select_option("1")
    pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_function("document.querySelector('.pl-cols tr[data-col=gain] .pl-prefer')?.innerText === 'would rather take 1'")
    assert _study(pg, "s.prefer") == {"gain": 1}
    # good when: empty, a limit, a goal, in words - and the whole goal on top
    miss = pg.locator(".pl-cols tr[data-col=miss]")
    assert miss.locator(".gw-inline input").count() == 2 and miss.locator(".gw-inline select.pg-opt").is_visible() and pg.locator(".gw-open.none").count() == 0
    limit(pg, "miss", "<=", 30)
    optimize(pg, "miss", "min")
    pg.locator(".ec-answer").click()
    _is(pg, "window.__svStudy.state().study.tables[0].constraints.join()", "miss <= 30")
    assert miss.locator("input[data-op='<=']").input_value() == "30" and miss.locator("select.pg-opt").input_value() == "min"
    assert "miss at most 30, as small as possible." in plain(pg.locator(".pg-now").inner_text())
    # a part, one press under the table; in use: its card stays open with what was said, marked, and what in its title's tooltip
    part(pg, "conditions").locator(".pl-cond-text").fill("azimuth * gain < 100")
    pg.locator(".ec-answer").click()
    used = pg.locator(".ec-part[data-part=conditions][data-used]")
    used.wait_for()
    assert "azimuth * gain < 100" in used.locator("h2").get_attribute("title") and used.locator(".ec-part-close, .ec-part-btn").count() == 0
    # an input with nothing to run: said in its row and on top, in the page's language only
    _field(pg, ".pl-cols tr[data-col=azimuth] .pl-text", "")
    set_language(pg, "he")
    pg.wait_for_timeout(600)
    assert "values to run yet" not in pg.locator(".sw-plan").inner_text()
    set_language(pg, "en")


def test_a_change_of_kind_keeps_the_file_and_nothing_moves_under_the_pointer(pg):
    """People test, round 2 - row 1: payload's kind changed and back, its file still in the command; 22: the cursor in *At
    most* of what is better small, else in neither; 23: opening and closing *Good when* moves no row, one press on another
    row's cell opens it with what was typed written, and a digit typed beside a closed box stays in Columns."""
    _nothing(pg)
    _paste(pg, "wind\t0, 5\tscenario\npayload\t80, 100\tscenario\t../model/config.xml\nkp\t1, 2\tparameter\nmiss\t\toutput\ntime\t\toutput\nfuel\t\toutput")
    pg.wait_for_selector(".pl-cols tr[data-col=fuel]")
    _flow(pg, "next")
    _field(pg, ".sw-run .su-command", "prog.exe -perdata {{param_count}} {{param_pairs}}")
    cmd = "document.querySelector('.sw-run .su-cmd')?.textContent"
    pg.wait_for_function(f"{cmd}?.includes(' ../model/config.xml:payload 80')")
    _flow(pg, "columns")
    for kind in ("assume", "output", "param", "ignore", "option", "hold"):
        _role(pg, "payload", kind)
        pg.wait_for_selector(f".pl-cols tr[data-col=payload][data-role={kind}]")
        assert pg.locator(".pl-file[data-source=payload]").count() == (0 if kind in ("output", "ignore") else 1), kind
    assert pg.locator(".pl-cols tr[data-col=payload] .pl-text").input_value() == "80, 100" and _study(pg, "'set_aside' in s") is False
    _flow(pg, "next")
    pg.wait_for_function(f"{cmd}?.includes(' ../model/config.xml:payload 80')")
    _flow(pg, "columns")
    # an input's limit is set from its row's menu; typed at once, with no field chosen, it is in At most
    tops = "[...document.querySelectorAll('.pl-cols tr[data-col]')].map((r) => Math.round(r.getBoundingClientRect().top)).join()"
    was = pg.evaluate(tops)
    row_menu(pg, "kp", "Limit or goal")
    pg.wait_for_function("document.activeElement.matches('.pl-cols tr[data-col=kp] .gw-box')")          # 22: neither is guessed
    assert pg.evaluate(tops) == was                                            # 23: no row moves
    if SHOTS:
        for lang in ("he", "en"):
            set_language(pg, lang)
            _shot(pg, f"{lang}_good_open")
    pg.keyboard.type("10")
    most = pg.locator(".gw-box input[data-op='<=']")
    assert most.input_value() == "10" and most.evaluate("(e) => e === document.activeElement && e.selectionStart === 2 && e.selectionEnd === 2")
    assert pg.locator(".gw-box input[data-op='>=']").input_value() == ""
    pg.keyboard.press("Enter")                                                 # Enter closes it, the cell has the focus
    pg.wait_for_selector(".gw-box", state="detached")
    pg.wait_for_function("!!document.activeElement.closest('.pl-cols tr[data-col=kp]')")
    pg.wait_for_function("window.__svStudy.state().study.tables[0].constraints.join() === 'kp <= 10'")
    # a result's fields are in its row: what is typed in one is written by one press into the next
    good(pg, "miss").locator("input[data-op='<=']").fill("30")
    good(pg, "fuel").locator("input[data-op='<=']").click(timeout=5000)
    pg.wait_for_function("window.__svStudy.state().study.tables[0].constraints.join() === 'kp <= 10,miss <= 30'")
    assert pg.locator(".pl-cols tr[data-col=fuel] input[data-op='<=']").evaluate("(e) => e === document.activeElement")
    # the weight shows once two results have a better
    optimize(pg, "miss", "min")
    assert pg.locator(".pl-cols .sw-weight").count() == 0
    optimize(pg, "fuel", "max")
    pg.wait_for_selector(".pl-cols tr[data-col=fuel] .sw-weight")
    assert pg.locator(".pl-cols .sw-weight").count() == 2
    optimize(pg, "fuel", "")
    pg.wait_for_selector(".pl-cols .sw-weight", state="detached")
    pg.locator(".ec-answer").click()
    pg.keyboard.type("12")
    pg.wait_for_timeout(300)
    assert pg.locator(".sw-flow[data-flow=columns]").count() == 1
    pg.keyboard.press("Alt+Digit2")                                                              # the step's key, meant
    pg.wait_for_selector(".sw-flow[data-flow=next]")
    pg.keyboard.type("1")
    pg.wait_for_timeout(300)
    assert pg.locator(".sw-flow[data-flow=next]").count() == 1
