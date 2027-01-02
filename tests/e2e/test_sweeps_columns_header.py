"""SWP-1 (owner, 2026-12-28: "a header could not be pasted from the screen, names could not be added after it, limits were
behind *+ limit or goal*, a text could not be a parameter, the program must start in its own folder"): Columns and the
Run screen - a header pasted and copied, names added at any time, a result's limits and better in its row, words as a
parameter, *Starts in* and *Results go to* in sight, and *Save as…*."""
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import env, goto_folder, pg, save_as, set_language  # noqa: E402,F401
from test_sweeps_columns_table import _nothing, _paste  # noqa: E402
from test_sweeps_start_line import _program  # noqa: E402
from test_sweeps_workspace import _field, _flow, _to_sweeps  # noqa: E402
from columns_ui import row_of, set_kind  # noqa: E402

STUDY = "window.__svStudy.state().study"
NAMES = "[...document.querySelectorAll('.pl-cols tr[data-col]')].map((r) => r.dataset.col).join()"
SHOTS = os.environ.get("SV_SHOTS")


def _shot(pg, name):
    if SHOTS:
        os.makedirs(SHOTS, exist_ok=True)
        for theme in ("light", "dark"):
            pg.evaluate("t => window.__sv.setState({ theme: t })", theme)
            for width in (1280, 1920):
                pg.set_viewport_size({"width": width, "height": 900 if width == 1280 else 1080})
                pg.wait_for_timeout(300)
                pg.screenshot(path=os.path.join(SHOTS, f"{name}_{theme}_{width}.png"))
        pg.evaluate("window.__sv.setState({ theme: 'light' })")
        pg.set_viewport_size({"width": 1440, "height": 900})


def _names(pg, names):
    pg.wait_for_function(f"{NAMES} === {names!r}")


def test_a_header_pasted_names_added_and_the_header_copied(pg):
    _nothing(pg)
    assert pg.locator(".bg-names").is_visible() and pg.locator(".pl-paste-header, .pl-cols").count() == 0
    _paste(pg, "Kp,Ki,wind,miss_m\r\n")
    _names(pg, "Kp,Ki,wind,miss_m")
    assert pg.evaluate(f"{STUDY}.tables[0].roles.miss_m") == "output"          # each name's kind is guessed
    # several names typed at once, with columns there: added after them; one there already stays
    pg.locator(".pl-new").fill("Kd; Kp; energy")
    pg.locator(".pl-new").press("Enter")
    _names(pg, "Kp,Ki,wind,miss_m,Kd,energy")
    # ... and by the button
    pg.locator(".pl-paste-header").click()
    pg.locator(".dialog.small input").fill("overshoot,time_s")
    pg.locator(".dialog.small .btn.primary").click()
    _names(pg, "Kp,Ki,wind,miss_m,Kd,energy,overshoot,time_s")
    pg.locator(".pl-copy-header").click()
    pg.wait_for_function("navigator.clipboard.readText().then((v) => v === 'Kp,Ki,wind,miss_m,Kd,energy,overshoot,time_s')")


def test_limits_are_in_the_row_and_words_are_a_parameter(pg):
    _nothing(pg)
    _paste(pg, "mode\t\tparameter\nwind\t0, 5\tscenario\nmiss\t\toutput\nfuel\t\toutput")
    _names(pg, "mode,wind,miss,fuel")
    takes = plain(pg.locator(".pl-takes").inner_text())
    assert "20 to 80 step 5" in takes and "10, 20, 40" in takes and "soft, hard" in takes
    assert pg.locator(".pl-takes").bounding_box()["height"] < 24                  # one line
    # words typed for a parameter stay a parameter: counted and searched, no design option made by itself
    _field(pg, ".pl-cols tr[data-col=mode] .pl-text", "soft, hard")
    pg.wait_for_function("document.querySelector('.pl-in-envelope')?.innerText === '4'")
    assert row_of(pg, "mode").get_attribute("data-role") == "param"
    assert pg.evaluate(f"!{STUDY}.options && {STUDY}.search.params.mode.text === 'soft, hard'")
    heads = pg.locator(".pl-kinds-head th")                                        # a column per kind, in order, each with its meaning
    assert heads.all_inner_texts() == ["Parameter", "Scenario", "Design option", "Assumption", "Result", "Not used"]
    said = [heads.nth(i).get_attribute("title") for i in range(6)]
    assert "one best value" in said[0] and "its own best" in said[2] and all("Choose it" in x for x in said)
    # ... and a design option when the user says so
    set_kind(pg, "mode", "option")
    pg.wait_for_function(f"{STUDY}.options?.column === 'mode'")
    set_kind(pg, "mode", "param")
    pg.wait_for_function(f"!{STUDY}.options && {STUDY}.search.params.mode.text === 'soft, hard'")
    # a result's limit typed in its row: no press first
    row = pg.locator(".pl-cols tr[data-col=miss]")
    row.locator("input[data-op='<=']").fill("30")
    row.locator("input[data-op='<=']").press("Enter")
    row.locator("select.pg-opt").select_option("min")
    pg.wait_for_function(f"{STUDY}.tables[0].constraints.join() === 'miss <= 30' && {STUDY}.tables[0].objective.expr === 'miss'")
    assert pg.locator(".pl-cols .sw-weight").count() == 0
    pg.locator(".pl-cols tr[data-col=fuel] select.pg-opt").select_option("max")
    pg.wait_for_selector(".pl-cols tr[data-col=fuel] .sw-weight")
    _shot(pg, "en_columns")
    set_language(pg, "he")
    pg.wait_for_function("document.querySelector('.pl-kinds-head th').innerText === 'פרמטר' && document.querySelector('.pl-cols tr[data-col=mode] input[data-k=param]').checked")
    _shot(pg, "he_columns")
    set_language(pg, "en")


def test_the_program_folder_the_results_folder_and_save_as_in_hebrew(pg, tmp_path):
    folder = _program(pg)
    _to_sweeps(pg)
    pg.locator(".ss-line").fill(f"{sys.executable} {folder}/sim.py -o stat -per 7 -perdata 1 azimuth 40")
    pg.locator(".ss-go").click()
    pg.wait_for_selector(".pl-cols tr[data-col=azimuth]")
    _flow(pg, "next")
    starts = pg.locator(".su-starts")
    pg.wait_for_selector(".su-starts[data-choice=program]")                    # in sight: the program's own folder, named
    assert os.path.basename(folder) in starts.locator("option:checked").inner_text()
    word = "window.__svStudy.state().study.launcher.submit[1]"
    assert pg.evaluate(word) == "sim.py"
    starts.select_option("round")                                # the round's folder: the script by its whole path
    pg.wait_for_function(f"!{STUDY}.launcher.workdir && {word}.replace(/\\\\/g, '/') === {(folder + '/sim.py').replace(os.sep, '/')!r}")
    # its results go beside the program, and now no folder is the program's: said, with the way out (the tick of the answer before stood here for 0.3 s, and
    # who looked later waited for it for ever)
    pg.locator(".rn-program", has_text="it is not known which").wait_for()
    pg.wait_for_selector(".rn-program[data-found='']")
    starts.select_option("program")
    pg.wait_for_function(f"{word} === 'sim.py' && !!{STUDY}.launcher.workdir.folder")
    pg.wait_for_selector(".rn-program[data-found='1']")
    other = tmp_path / "work"
    other.mkdir()
    starts.select_option("pick")
    goto_folder(pg, str(other))
    pg.locator(".dialog:has(.crumbs) .dialog-foot .btn.primary").click()
    pg.wait_for_selector(".su-starts[data-choice=other]")
    assert pg.evaluate(f"{STUDY}.launcher.workdir.folder").replace("\\", "/") == str(other).replace("\\", "/")
    # the results folder: chosen with the app's own dialog, and opened
    assert pg.locator(".rn-results-pick").is_visible()
    results = tmp_path / "answers"
    results.mkdir()
    pg.locator(".rn-results-pick").click()
    goto_folder(pg, str(results))
    pg.locator(".dialog:has(.crumbs) .dialog-foot .btn.primary").click()
    pg.wait_for_function(f"{STUDY}.launcher.results.dir.replace(/\\\\/g, '/').includes('answers')")
    asked = []
    pg.route("**/api/sweeps/open-folder", lambda r: (asked.append(r.request.post_data_json["path"]), r.fulfill(json={"folder": str(results)})))
    pg.wait_for_function("(document.querySelector('.fo-resolved')?.innerText || '').includes('answers')")
    pg.wait_for_function("!document.querySelector('.rn-results-open').disabled")
    pg.locator(".rn-results-open").click()
    pg.wait_for_selector(".toast:has-text('answers')")
    assert asked and "answers" in asked[0]
    _shot(pg, "en_run")
    set_language(pg, "he")
    pg.locator(".rn-results-open").click()                                      # said in the page's language
    pg.wait_for_selector(".toast:has-text('נפתחה')")
    _shot(pg, "he_run")
    # Save as..., beside the study's name and in File
    pg.locator(".sw-save-as").click()
    save_as(pg, "one.svstudy.json", str(tmp_path))
    pg.wait_for_function("(window.__svStudy.state().path || '').endsWith('one.svstudy.json')")
    assert os.path.isfile(tmp_path / "one.svstudy.json")
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="שמירת המחקר בשם").click()
    save_as(pg, "two.svstudy.json", str(tmp_path))
    pg.wait_for_function("(window.__svStudy.state().path || '').endsWith('two.svstudy.json')")
    # ... and a template in a folder of the user's choice: where it went is said
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="שמירה כתבנית").click()
    save_as(pg, "shared.svstudy.json", str(results))
    pg.wait_for_selector(".toast:has-text('shared')")
    assert os.path.isfile(results / "shared.svstudy.json") and "answers" in plain(pg.locator(".toast", has_text="shared").inner_text())
    set_language(pg, "en")
    assert not pg.errors, pg.errors
