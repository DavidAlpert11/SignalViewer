"""SWP-3 A (owner, 2026-12-28: "there is no way to delete all the columns at once, and a column is better deleted by an x
beside it"; "the choices of what a column is were laid out and I only marked a circle"): a row's x, *Delete all columns*,
the kinds as columns with a circle in each row - and the list again where there is no room for them."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import row_of  # noqa: E402
from conftest import plain  # noqa: E402
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweeps_flow import _fresh, _step  # noqa: E402
from test_sweeps_workspace import _field, _to_sweeps  # noqa: E402

STUDY = "window.__svStudy.state().study"
ORDER = "[...document.querySelectorAll('.pl-cols tr[data-col]')].map((r) => r.dataset.col).join()"
SHOTS = os.environ.get("SV_SHOTS")


def _six(pg):
    """Six columns, one of every kind."""
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    pg.locator(".bg-names").fill("gain\t0.6, 1, 1.4\tparameter\nwind\t0, 5\tscenario\ncontroller\tPID, LQR\tparameter\n"
                                 "payload\t80, 100\tassumption\nmiss\t\toutput\nnote\t\toutput")
    pg.locator(".bg-names").press("Enter")
    pg.wait_for_selector(".pl-cols tr[data-col=note]")


def _circle(pg, col, kind):
    return row_of(pg, col).locator(f"input[type=radio][data-k={kind}]")


def _is_kind(pg, col, kind):
    pg.wait_for_selector(f".pl-cols tr[data-col={col}][data-role={kind}]")


def _shot(pg, name):
    if SHOTS:
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(SHOTS, f"{name}.png"), full_page=True)


def test_one_press_on_a_circle_and_the_arrows_move_in_the_row(pg):
    _six(pg)
    heads = pg.locator(".pl-kinds-head th")
    assert heads.all_inner_texts() == ["Parameter", "Scenario", "Design option", "Assumption", "Result", "Not used"]
    assert pg.locator(".pl-cols select.sw-role").count() == 0
    # the whole cell is pressable
    row_of(pg, "controller").locator("td.pl-kind[data-k=option] label").click(position={"x": 5, "y": 5})
    _is_kind(pg, "controller", "option")
    pg.wait_for_function(f"{STUDY}.options?.column === 'controller'")
    row_of(pg, "note").locator("td.pl-kind[data-k=ignore] label").click()
    _is_kind(pg, "note", "ignore")
    # the arrows move in the row's own group, and it is one stop of Tab between the name and the values
    row_of(pg, "gain").locator(".sw-col-name input").focus()
    pg.keyboard.press("Tab")
    assert pg.evaluate("document.activeElement.dataset.k") == "param"
    pg.keyboard.press("ArrowRight")
    _is_kind(pg, "gain", "hold")
    pg.keyboard.press("ArrowLeft")
    _is_kind(pg, "gain", "param")
    assert pg.evaluate(f"{STUDY}.search.params.gain.text") == "0.6, 1, 1.4"          # kept on the way through a scenario
    pg.keyboard.press("Tab")
    assert pg.evaluate("document.activeElement.matches('.pl-text') && document.activeElement.closest('tr').dataset.col") == "gain"
    # a result made of a parameter keeps its values for the way back
    _circle(pg, "gain", "output").check()
    _is_kind(pg, "gain", "output")
    _circle(pg, "gain", "param").check()
    _is_kind(pg, "gain", "param")
    assert row_of(pg, "gain").locator(".pl-text").input_value() == "0.6, 1, 1.4"
    # the "?" beside the group's title says what each one means and when to choose it
    pg.locator(".pl-kinds-title .fh-open").click()
    pg.wait_for_selector(".pl-kinds-help dd")                                        # (after the server's own words)
    said = pg.locator(".pl-kinds-help dd").all_inner_texts()
    assert len(said) == 6 and all("Choose it" in x for x in said)
    pg.set_viewport_size({"width": 1280, "height": 760})
    _shot(pg, "en_1280_help")
    pg.keyboard.press("Escape")
    pg.locator(".pl-kinds-help").wait_for(state="detached")


def test_a_guess_is_dashed_until_pressed(pg):
    _six(pg)
    pg.locator(".pl-new").fill("mass")
    pg.locator(".pl-new").press("Enter")
    _field(pg, ".pl-cols tr[data-col=mass] .pl-text", "1, 2")
    guess = _circle(pg, "mass", "param")
    pg.wait_for_selector(".pl-cols tr[data-col=mass] input[data-guess]")
    assert row_of(pg, "mass").locator("input:checked").count() == 0 and "not confirmed" in row_of(pg, "mass").locator("td.pl-kind[data-k=param] label").get_attribute("title")
    _shot(pg, "en_1440_guess")
    guess.click()
    pg.wait_for_function(f"!({STUDY}.unanswered ?? []).includes('mass')")
    assert guess.is_checked() and row_of(pg, "mass").locator("input[data-guess]").count() == 0


def test_a_row_is_deleted_by_its_x_and_all_of_them_by_one_button(pg):
    _six(pg)
    pg.locator(".pl-cols tr[data-col=wind] .pl-row-menu").click()
    assert pg.locator(".menu.ctx button", has_text="Remove").count() == 0             # one place: the x
    pg.keyboard.press("Escape")
    x = row_of(pg, "wind").locator(".pl-row-del")
    x.focus()
    pg.keyboard.press("Enter")
    pg.wait_for_function(f"{ORDER} === 'gain,controller,payload,miss,note'")
    pg.locator(".toast", has_text="wind").filter(has_text="Ctrl+Z").first.wait_for()
    # the keyboard is on the x that took its place
    pg.wait_for_function("document.activeElement.matches('.pl-row-del') && document.activeElement.closest('tr').dataset.col === 'controller'")
    pg.locator(".pl-cols tr[data-col=gain] .pl-text").focus()
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{ORDER} === 'gain,wind,controller,payload,miss,note'")
    # all of them: asked, since values were typed
    pg.locator(".pl-delete-all").click()
    pg.locator(".dialog.small .btn", has_text="Cancel").click()
    assert pg.evaluate(ORDER) == "gain,wind,controller,payload,miss,note"
    pg.locator(".pl-delete-all").click()
    pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_selector(".bg-begin")
    assert "How do you want to begin?" in pg.locator(".ec-answer").inner_text()
    # one Undo gives all of it back
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{ORDER} === 'gain,wind,controller,payload,miss,note'")
    assert pg.evaluate(f"{STUDY}.search.params.gain.text") == "0.6, 1, 1.4"


def test_names_alone_are_deleted_without_a_question(pg):
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    pg.locator(".bg-names").fill("alpha,beta")
    pg.locator(".bg-names").press("Enter")
    pg.wait_for_selector(".pl-cols tr[data-col=beta]")
    pg.locator(".pl-delete-all").click()
    pg.wait_for_selector(".bg-begin")
    assert pg.locator(".dialog.small").count() == 0


def test_the_list_comes_back_in_a_narrow_window_and_the_circles_read_right_to_left(pg):
    _six(pg)
    _circle(pg, "controller", "option").check()
    _circle(pg, "note", "ignore").check()
    sizes = ((1280, "1280"), (1920, "1920"), (1440, "1440"))
    for lang in ("en", "he"):
        if lang == "he":
            set_language(pg, "he")
            pg.wait_for_function("document.querySelector('.pl-kinds-head th').innerText === 'פרמטר'")
        for theme in ("light", "dark"):
            pg.evaluate("t => window.__sv.setState({ theme: t })", theme)
            for w, name in sizes:
                pg.set_viewport_size({"width": w, "height": 760})
                pg.wait_for_selector(".pl-kinds-head")
                # nothing of the table is cut: it fits its room
                assert pg.evaluate("(() => { const w = document.querySelector('.pl-cols').closest('.sw-table-wrap'); return w.scrollWidth - w.clientWidth; })()") <= 1, (lang, w)
                _shot(pg, f"{lang}_{name}_{theme}")
    # right to left: the first kind is on the right, and the left arrow goes on to the next
    a, b = (_circle(pg, "gain", k).bounding_box()["x"] for k in ("param", "hold"))
    assert a > b
    _circle(pg, "gain", "param").focus()
    pg.keyboard.press("ArrowLeft")
    _is_kind(pg, "gain", "hold")
    assert "תרחיש" in plain(pg.locator(".pl-kinds-head th").nth(1).get_attribute("title"))
    set_language(pg, "en")
    pg.set_viewport_size({"width": 1000, "height": 760})
    pg.wait_for_selector(".pl-cols tr[data-col=gain] select.sw-role[data-role=hold]")
    assert pg.locator(".pl-cols input[type=radio]").count() == 0
    _shot(pg, "en_1000_dark_list")
    pg.locator(".pl-cols tr[data-col=gain] select.sw-role").select_option("param")
    _is_kind(pg, "gain", "param")


def test_a_ready_table_has_the_same_circles(pg):
    _fresh(pg)
    _step(pg, "roles")
    pg.wait_for_selector(".sw-roles .pl-kinds-head")
    assert pg.locator(".pl-kinds-head th").all_inner_texts() == ["Parameter", "Scenario", "Design option", "Assumption", "Result", "Identifier", "Not used"]
    assert pg.locator(".sw-roles select.sw-role").count() == 0
    row_of(pg, "ki_roll").locator("td.pl-kind[data-k=hold] label").click()
    pg.wait_for_selector(".sw-roles tr[data-col=ki_roll][data-role=hold]")
    # the Monte Carlo seed has no circle: it is in the row's menu, and then the row says so in a list, back to any other
    row_of(pg, "ki_roll").locator(".pl-row-menu").click()
    pg.locator(".menu.ctx button", has_text="Monte Carlo seed").click()
    pg.locator(".sw-roles tr[data-col=ki_roll] select.sw-role").select_option("param")
    pg.wait_for_selector(".sw-roles tr[data-col=ki_roll][data-role=param] input[data-k=param]:checked")
    assert pg.locator(".sw-roles .pl-row-del").count() == 0                          # a file's columns are not deleted
    for w, theme in ((1280, "light"), (1920, "dark"), (1440, "dark")):
        pg.set_viewport_size({"width": w, "height": 760})
        pg.evaluate("t => window.__sv.setState({ theme: t })", theme)
        pg.wait_for_selector(".sw-roles .pl-kinds-head")
        assert pg.evaluate("(() => { const w = document.querySelector('.sw-roles').closest('.sw-table-wrap'); return w.scrollWidth - w.clientWidth; })()") <= 1, w
        _shot(pg, f"ready_en_{w}_{theme}")
    set_language(pg, "he")
    pg.wait_for_function("document.querySelector('.pl-kinds-head th').innerText === 'פרמטר'")
    pg.set_viewport_size({"width": 1280, "height": 760})
    _shot(pg, "ready_he_1280")
