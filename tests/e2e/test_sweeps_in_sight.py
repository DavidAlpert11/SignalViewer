"""SWP-1 (owner, 2026-12-28: "the screen is almost empty - so why are all the options hidden in a *More* button?"): a study
with no column asks how to begin (each way), the parts of *Columns and goal* are cards under the table, *Run* has its
tabs and *Advanced* on the screen - by the mouse and by the keyboard alone, in English and in Hebrew."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import part  # noqa: E402
from test_features import env, goto_folder, pg, set_language  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_rounds_say import _round  # noqa: E402
from test_sweeps_workspace import _flow, _to_sweeps  # noqa: E402

STUDY = "window.__svStudy.state().study"
NAMES = "[...document.querySelectorAll('.pl-cols tr[data-col]')].map((r) => r.dataset.col).join()"
SHOTS = os.environ.get("SV_SHOTS")


def _new(pg):
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector(".bg-begin")


def _shots(pg, name, high=(1280, 1920)):
    """SV_SHOTS=<folder>: the screen in both themes and both widths."""
    if not SHOTS:
        return
    os.makedirs(SHOTS, exist_ok=True)
    for theme in ("light", "dark"):
        pg.evaluate("t => window.__sv.setState({ theme: t })", theme)
        for width in high:
            pg.set_viewport_size({"width": width, "height": 760 if width == 1280 else 1080})
            pg.wait_for_timeout(400)
            pg.screenshot(path=os.path.join(SHOTS, f"{name}_{theme}_{width}.png"))
    pg.evaluate("window.__sv.setState({ theme: 'light' })")
    pg.set_viewport_size({"width": 1440, "height": 900})


def test_a_new_study_asks_how_to_begin_and_takes_names_typed(pg):
    _new(pg)
    assert pg.locator(".pl-cols, .pl-new, .pg-now, .ec-cards, .pl-paste-header").count() == 0
    assert pg.locator(".sw-plan .btn.primary").count() == 0                       # nothing to run: *Next* is not the black button
    assert pg.locator(".ec-answer").inner_text() == "How do you want to begin?"
    _shots(pg, "begin-en")
    pg.locator(".bg-names").fill("Kp\tKi; wind\nmiss_m")
    pg.locator(".bg-add").click()
    pg.wait_for_function(f"{NAMES} === 'Kp,Ki,wind,miss_m'")
    assert pg.evaluate(f"{STUDY}.tables[0].roles.miss_m") == "output"              # each name's kind is guessed
    assert pg.locator(".bg-begin").count() == 0 and pg.locator(".ec-cards").is_visible()


def test_a_results_file_gives_its_names_and_no_rows(pg):
    out = pg.env["out"]
    with open(os.path.join(out, "results_of_mine.csv"), "w") as f:
        f.write("angle,wind,miss_m\n10,0,3\n20,5,4\n")
    _new(pg)
    pg.locator(".bg-file").click()
    goto_folder(pg, out)
    pg.locator(".dialog .fs-row", has_text="results_of_mine.csv").first.click()
    pg.locator(".dialog-foot .btn.primary").last.click()
    pg.wait_for_function(f"{NAMES} === 'angle,wind,miss_m'")
    assert not pg.evaluate(f"({STUDY}.history || []).length") and pg.evaluate(f"{STUDY}.tables[0].paths || []") != ["results_of_mine.csv"]


def test_a_set_up_starts_the_table(pg):
    _new(pg)
    pg.locator(".bg-template").click()
    pg.wait_for_selector(".su-setup")
    pg.locator(".su-setup .sw-tpl-item").first.click()
    pg.locator(".su-setup-take:enabled").click()
    pg.wait_for_selector(".su-setup", state="detached")
    pg.wait_for_selector(".pl-cols tr[data-col]")


def test_the_example_starts_the_table(pg):
    _new(pg)
    pg.locator(".bg-example-go").click()
    pg.wait_for_function(f"{NAMES} === 'angle,mode,wind,miss'")
    pg.wait_for_function("document.querySelector('.pl-in-envelope')?.innerText === '78'")    # 13 angles x 2 modes x 3 winds
    assert pg.evaluate(f"{STUDY}.tables[0].constraints") == ["miss <= 30"] and pg.locator(".sw-plan .btn.primary").count() == 1
    pg.keyboard.press("Control+z")                                                  # an ordinary edit: one Undo
    pg.wait_for_selector(".bg-begin")


def test_the_parts_are_cards_in_a_grid_all_in_sight(pg):
    """SWP-4: every part a card in its order, no row of buttons and no menu; 3 across on a wide screen, 2 on a small one, the
    first one within it with six columns; one press opens it in its place."""
    _new(pg)
    pg.locator(".bg-names").fill("a, b, c, d, miss, load")
    pg.locator(".bg-add").click()
    pg.wait_for_function("document.querySelectorAll('.pl-cols tr[data-col]').length === 6")
    assert pg.locator(".ec-tools, .ec-parts").count() == 0
    order = pg.locator(".ec-part").evaluate_all("e => e.map((x) => x.dataset.part)")
    assert order == ["goal", "links", "conditions", "options", "mc", "name"], order
    assert pg.locator(".ec-part[data-open='0'] .ec-part-btn").count() == pg.locator(".ec-part[data-open='0']").count() >= 5
    for width, height, across in ((1280, 760, 2), (1920, 1080, 3)):
        pg.set_viewport_size({"width": width, "height": height})
        pg.wait_for_timeout(400)
        xs = {round(x) for x in pg.locator(".ec-part").evaluate_all("e => e.map((x) => x.getBoundingClientRect().left)")}
        assert len(xs) == across, (width, xs)
        assert pg.locator(".ec-part").first.bounding_box()["y"] < height, width
    _shots(pg, "cards-en")
    part(pg, "conditions")
    part(pg, "mc")
    assert pg.locator(".ec-part[data-part=conditions][data-open='1']").count() == 1       # opening one does not close another
    set_language(pg, "he")
    _shots(pg, "cards-he")


def test_the_parts_are_cards_in_a_grid_all_in_sight(pg):
    """SWP-4: every part a card in its order, no row of buttons and no menu; 3 across on a wide screen, 2 on a small one, the
    first one within it with six columns; one press opens it in its place."""
    _new(pg)
    pg.locator(".bg-names").fill("a, b, c, d, miss, load")
    pg.locator(".bg-add").click()
    pg.wait_for_function("document.querySelectorAll('.pl-cols tr[data-col]').length === 6")
    assert pg.locator(".ec-tools, .ec-parts").count() == 0
    order = pg.locator(".ec-part").evaluate_all("e => e.map((x) => x.dataset.part)")
    assert order == ["goal", "links", "conditions", "options", "mc", "name"], order
    assert pg.locator(".ec-part[data-open='0'] .ec-part-btn").count() == pg.locator(".ec-part[data-open='0']").count() >= 5
    for width, height, across in ((1280, 760, 2), (1920, 1080, 3)):
        pg.set_viewport_size({"width": width, "height": height})
        pg.wait_for_timeout(400)
        xs = {round(x) for x in pg.locator(".ec-part").evaluate_all("e => e.map((x) => x.getBoundingClientRect().left)")}
        assert len(xs) == across, (width, xs)
        assert pg.locator(".ec-part").first.bounding_box()["y"] < height, width
    _shots(pg, "cards-en")
    part(pg, "conditions")
    part(pg, "mc")
    assert pg.locator(".ec-part[data-part=conditions][data-open='1']").count() == 1       # opening one does not close another
    set_language(pg, "he")
    _shots(pg, "cards-he")


def test_the_start_and_a_part_with_the_keyboard_alone(pg):
    _new(pg)
    pg.locator(".bg-names").focus()
    pg.keyboard.type("Kp, Ki, wind, miss_m")
    pg.keyboard.press("Enter")
    pg.wait_for_function("document.activeElement.matches('.pl-cols tr[data-col=Kp] .pl-text')")   # on to the first value
    pg.keyboard.type("1, 2, 3")
    pg.keyboard.press("Enter")
    for _ in range(90):                                                            # (the table, then the cards' buttons in their order)
        pg.keyboard.press("Tab")
        if pg.evaluate("document.activeElement.matches('.ec-part[data-part=conditions] .ec-part-btn')"):
            break
    else:
        raise AssertionError("the parts are not reached by Tab")
    pg.keyboard.press("Enter")
    pg.wait_for_function("document.activeElement.matches('.ec-part[data-part=conditions] h2')")    # opened: the keyboard is in it
    pg.keyboard.press("Escape")                                                     # closed, the focus back on its button
    pg.wait_for_selector(".ec-part[data-part=conditions][data-open='0']")
    pg.wait_for_function("document.activeElement.matches('.ec-part[data-part=conditions] .ec-part-btn')")
    pg.keyboard.press("Space")
    pg.wait_for_selector(".ec-part[data-part=conditions][data-open='1']")
    pg.locator(".ec-part[data-part=conditions] textarea").fill("Kp < 3")
    pg.locator(".ec-part[data-part=conditions] textarea").press("Escape")           # written: in use now, it stays
    pg.wait_for_selector(".ec-part[data-part=conditions][data-used][data-open='1']")
    assert pg.locator(".ec-part[data-part=conditions] textarea").input_value() == "Kp < 3"


def test_in_hebrew_the_start_and_the_table_read_right_to_left(pg):
    _new(pg)
    set_language(pg, "he")
    assert pg.locator(".ec-answer").inner_text() == "איך רוצים להתחיל?"
    ways = [pg.locator(f".bg-way[data-way={w}]").bounding_box()["x"] for w in ("type", "file", "template")]
    assert ways == sorted(ways, reverse=True), ways
    _shots(pg, "begin-he")
    pg.locator(".bg-example-go").click()
    pg.wait_for_function(f"{NAMES} === 'angle,mode,wind,miss'")
    pg.wait_for_selector(".ec-cards")
    for name in ("miss", "load", "gain"):
        if name != "miss":
            pg.locator(".pl-new").fill(name)
            pg.locator(".pl-new").press("Enter")
    pg.wait_for_function("document.querySelectorAll('.pl-cols tr[data-col]').length === 6")
    for width, height in ((1280, 760), (1440, 760), (1920, 1080)):
        pg.set_viewport_size({"width": width, "height": height})
        box = pg.locator(".sw-table-wrap").bounding_box()
        assert box["y"] + box["height"] <= height, (width, box)                     # six columns: the table without scrolling
    _shots(pg, "columns-he")
    set_language(pg, "en")
    _shots(pg, "columns-en")


def test_run_tabs_advanced_and_their_keys(pg):
    _open_case(pg, "next_near")
    _round(pg, 1)
    _flow(pg, "next")
    _round(pg, 2)
    _flow(pg, "next")
    pg.evaluate("document.querySelectorAll('.sw-run .rn-adv-btn[aria-expanded=true]').forEach(b => b.click())")
    pg.wait_for_selector(".nr-tabbar [data-tab=rounds]")
    _shots(pg, "run-en")
    button = pg.locator(".sw-run .rn-adv-btn")
    button.focus()
    pg.keyboard.press("Enter")
    groups = pg.locator(".rn-adv h4").all_inner_texts()
    for name in ("How many at once", "If a run fails", "Where it runs", "Reading the results", "How rounds are chosen"):
        assert name in groups, groups
    at = [groups.index(n) for n in ("How many at once", "If a run fails", "Where it runs", "Reading the results", "How rounds are chosen")]
    assert at == sorted(at), groups
    _shots(pg, "advanced-en", (1280, 1920))
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".rn-adv", state="detached")
    pg.wait_for_function("document.activeElement.matches('.rn-adv-btn')")
    pg.locator(".nr-tabbar [data-tab=next]").focus()
    pg.keyboard.press("ArrowRight")
    pg.wait_for_selector(".nr-tabbar [data-tab=sent][aria-selected=true]")
    pg.wait_for_selector(".nr-runs")
    pg.keyboard.press("End")
    pg.wait_for_selector(".nr-tabs[data-tab=map]")
    set_language(pg, "he")                                                          # right to left: the left arrow goes on
    pg.locator(".nr-tabbar [data-tab=next]").click()
    pg.locator(".nr-tabbar [data-tab=next]").focus()
    pg.keyboard.press("ArrowLeft")
    pg.wait_for_selector(".nr-tabbar [data-tab=sent][aria-selected=true]")
    pg.locator(".nr-tabbar [data-tab=next]").click()
    _shots(pg, "run-he")
