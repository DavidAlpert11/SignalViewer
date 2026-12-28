"""SWP-3 B, the frame of the Sweeps area: the steps in a rail at the side (folded and remembered, Alt+1-4, in Hebrew on
the right), *Save* beside the study's name with its state in words, templates and exports in File ▾ under a title of their
own, and merging in sight - a card in Data and a question when several tables are opened at once."""
import re

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, goto_folder, pg, save_as  # noqa: E402,F401
from test_sweeps_flow import _bar_menu, _close_studies, _idle, _open_table, _saved, _to_sweeps  # noqa: E402


def _tables(folder):
    (folder / "sim.csv").write_text("gain,wind,roll\n" + "".join(f"{g},{w},{g * 0.1 + w}\n" for g in (1, 2, 3) for w in (0, 5)))
    (folder / "hw.csv").write_text("gain,wind,roll,energy\n" + "".join(f"{g},{w},{g * 0.2 + w},{10 * g + w}\n" for g in (1, 2) for w in (0, 5)))


def _pick_both(pg, folder):
    pg.locator(".sw-welcome .sw-open-any").click()
    goto_folder(pg, str(folder))
    for name in ("sim.csv", "hw.csv"):
        pg.locator(".dialog .fs-item", has_text=name).locator(".fs-tick").check()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".prompt-choice")


def _side(pg):
    """Where the rail is: (its left edge, its width, the window's width)."""
    return pg.evaluate("(() => { const r = document.querySelector('.rail.sw-steps').getBoundingClientRect(); return [r.left, r.width, innerWidth]; })()")


def test_the_steps_stand_in_a_rail_at_the_side_fold_and_stay_folded(pg, tmp_path):
    _tables(tmp_path)
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "sim.csv")
    left, width, _ = _side(pg)
    assert left == 0 and width > 80
    assert pg.eval_on_selector_all(".rail.sw-steps .sw-step-btn", "els => els.map((e) => e.dataset.flow)") == ["columns", "data", "results"]
    pg.wait_for_function("document.querySelector('.sw-step-btn[data-flow=data] .sw-step-state')?.innerText === '6 runs'")
    assert pg.locator(".sw-step-btn[data-flow=columns] .sw-step-state").inner_text() == "no goal yet"
    pg.keyboard.press("Alt+1")
    pg.wait_for_selector(".sw-flow[data-flow=columns]")
    pg.locator(".sw-rail-fold").click()
    assert _side(pg)[1] < 60
    assert not pg.locator(".sw-step-btn .sw-step-name").first.is_visible()
    assert "Data" in pg.locator(".sw-step-btn[data-flow=data]").get_attribute("aria-label")
    pg.wait_for_function("fetch('/api/settings').then((r) => r.json()).then((x) => x.settings['sv3.swRailFolded'] === true)")
    _saved(pg)
    pg.reload()
    pg.wait_for_selector(".app")
    if not pg.locator(".sw-study-wrap").count():
        pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_selector(".rail.sw-steps.folded", timeout=30000)
    pg.locator(".sw-rail-fold").click()
    pg.wait_for_selector(".rail.sw-steps:not(.folded)")


def test_save_beside_the_name_says_its_state_and_ctrl_s_does_the_same(pg, tmp_path):
    _tables(tmp_path)
    _to_sweeps(pg)
    _close_studies(pg)
    _open_table(pg, tmp_path, "sim.csv")
    state = pg.locator(".sw-save-state")
    assert pg.locator(".sw-work-name").inner_text().startswith("sim") and state.inner_text() == "not saved"
    pg.keyboard.press("Control+s")                                    # asks where, the first time
    save_as(pg, "mine.svsweep", str(tmp_path))
    pg.wait_for_function("/^saved \\d\\d:\\d\\d$/.test(document.querySelector('.sw-save-state').innerText)")
    assert pg.locator(".sw-work-name").inner_text().startswith("mine")
    # the name is renamed by a press on it, and that is a change
    pg.locator(".sw-work-name").click()
    pg.locator(".dialog input").fill("tuning")
    pg.locator(".dialog-foot .btn.primary").click()
    pg.wait_for_function("document.querySelector('.sw-save-state').innerText.startsWith('changed since')")
    assert pg.locator(".sw-work-name").inner_text().startswith("tuning")
    pg.locator(".sw-save").click()                                    # no question: its own file
    pg.wait_for_function("/^saved /.test(document.querySelector('.sw-save-state').innerText)")
    assert pg.locator(".dialog").count() == 0
    assert '"name": "tuning"' in (tmp_path / "mine.svsweep").read_text()
    # templates and exports: under their own title in File ▾, each with a line of what is in the file
    pg.locator(".topbar .file-menu-btn").click()
    menu = pg.locator(".menu.ctx")
    assert "Templates and files for others" in menu.inner_text()
    for row, says in (("Save as a template…", "no results"), ("Start from a template…", "into this study"), ("Export…", "the charts")):
        assert says in menu.locator("button", has_text=row).inner_text()
    pg.keyboard.press("Escape")


def test_two_tables_opened_at_once_are_asked_about_and_can_be_merged_from_data(pg, tmp_path):
    _tables(tmp_path)
    _to_sweeps(pg)
    _close_studies(pg)
    _pick_both(pg, tmp_path)
    pg.locator(".prompt-choice").select_option("apart")               # each by itself: a tab each
    pg.locator(".dialog-foot .btn.primary").click()
    pg.wait_for_function("document.querySelectorAll('.sw-tbl-pill').length === 2")
    card = pg.locator(".sw-merge")
    card.wait_for()
    assert "2 tables: merge into one" in card.inner_text()
    # rows one under the other: the rows there will be, and the column one table lacks, before the button
    pg.wait_for_selector(".sw-merge-preview:has-text('10 rows')")
    assert "energy" in card.locator(".sw-merge-preview").inner_text()
    card.locator("input[value=join]").check()
    for key in ("gain", "wind"):
        card.locator(".sw-join-keys .sw-pill", has_text=key).click()
    pg.wait_for_selector(".sw-merge-preview:has-text('6 rows')")
    card.locator(".sw-merge-go").click()
    pg.wait_for_function("document.querySelector('.sw-tbl-pill.on').innerText.includes('(2)') || document.querySelector('.sw-tbl-pill.on').innerText.includes('+')", timeout=20000)
    _idle(pg)


def test_in_hebrew_the_rail_is_on_the_right_and_the_question_is_hebrew(pg, tmp_path):
    _tables(tmp_path)
    _to_sweeps(pg)
    _close_studies(pg)
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    _pick_both(pg, tmp_path)
    assert "יחד" in pg.locator(".dialog").inner_text()
    pg.locator(".dialog-foot .btn.primary").click()                   # together, as offered
    pg.wait_for_function("document.querySelectorAll('.tp-chip').length === 2", timeout=20000)
    left, width, total = _side(pg)
    assert abs(left + width - total) < 2
    assert "מיזוג" in pg.locator(".sw-merge").inner_text()
    pg.wait_for_function("document.querySelector('.sw-step-btn[data-flow=data] .sw-step-state')?.innerText.includes('ריצות')")
    assert re.search(r"לא נשמר", pg.locator(".sw-save-state").inner_text())
    assert not pg.errors, pg.errors
