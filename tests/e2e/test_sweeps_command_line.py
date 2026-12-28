"""SWP-3 C (owner, 2026-12-28: "some ready examples like -o to pick ... the first line should be the one one edits, always,
and under it how a single run of it looks ... the results folder the same way"): the command's line and the results' folder
always open, ready arguments pressed in and out, *Start from* while there is none, and what each becomes under them."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import new_column  # noqa: E402
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_workspace import _field, _flow, _to_sweeps  # noqa: E402

STUDY = "window.__svStudy.state().study"
SUBMIT = f"(({STUDY}).launcher?.submit ?? []).join(' ')"
ARG = ".sw-run .su-args .su-arg[data-arg={}]"
SHOTS = os.environ.get("SV_SHOTS")


def _shot(pg, name):
    if not SHOTS:
        return
    os.makedirs(SHOTS, exist_ok=True)
    if pg.locator(".rn-adv .rm-close").count():
        pg.locator(".rn-adv .rm-close").click()
    for theme in ("light", "dark"):
        pg.evaluate("t => window.__sv.setState({ theme: t })", theme)
        for width, height in ((1280, 760), (1920, 1000)):
            pg.set_viewport_size({"width": width, "height": height})
            pg.wait_for_timeout(500)
            pg.screenshot(path=os.path.join(SHOTS, f"{name}_{theme}_{width}.png"))
    pg.evaluate("window.__sv.setState({ theme: 'light' })")
    pg.set_viewport_size({"width": 1440, "height": 900})


def test_no_command_yet_start_from_then_ready_arguments_in_and_out(pg):
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    new_column(pg, "azimuth")
    new_column(pg, "wind")
    _flow(pg, "next")
    # the line is there to type in, with three whole lines to start from and the ready arguments
    assert pg.locator(".sw-run .su-program").is_visible() and pg.locator(".sw-run .su-command").is_visible()
    assert pg.locator(".su-ready-cmd").evaluate_all("b => b.map((x) => x.dataset.preset)") == ["pairs", "params_file", "wrapper"]
    assert pg.locator(".rn-edit, .rn-fold, .rn-results-edit").count() == 0
    _shot(pg, "en_empty")
    pg.locator(".su-ready-cmd[data-preset=params_file]").click()
    pg.wait_for_function(f"{SUBMIT} === 'Program.exe {{{{params_file}}}}'")
    pg.wait_for_selector(".su-ready", state="detached")
    # pressed: put in at the caret, marked; pressed again: out
    box = pg.locator(".sw-run .su-command")
    box.evaluate("e => { e.focus(); e.setSelectionRange(0, 0) }")
    pg.locator(ARG.format("results_dir")).click()
    pg.wait_for_function(f"{SUBMIT} === 'Program.exe -o {{{{results_dir}}}} {{{{params_file}}}}'")
    for a in ("results_dir", "params_file"):
        pg.wait_for_selector(ARG.format(a) + "[aria-pressed=true]")
    assert pg.locator(".cf-marks mark").all_inner_texts() == ["{{results_dir}}", "{{params_file}}"]
    pg.locator(ARG.format("results_dir")).click()
    pg.wait_for_function(f"{SUBMIT} === 'Program.exe {{{{params_file}}}}'")
    pg.wait_for_selector(ARG.format("results_dir") + "[aria-pressed=false]")
    pg.locator(ARG.format("by_name")).click()
    pg.wait_for_function(f"{SUBMIT}.endsWith('--azimuth {{{{azimuth}}}} --wind {{{{wind}}}}')")
    assert pg.locator(ARG.format("in_order")).get_attribute("aria-pressed") == "false"
    pg.locator(ARG.format("by_name")).click()
    pg.wait_for_function(f"{SUBMIT} === 'Program.exe {{{{params_file}}}}'")
    # the keyboard: Tab goes program, arguments, then the ready ones; Enter presses, and the focus stays there
    pg.locator(".sw-run .su-command").focus()
    pg.keyboard.press("Tab")
    pg.wait_for_function("document.activeElement?.dataset?.arg === 'results_dir'")
    pg.keyboard.press("Enter")
    pg.wait_for_function(f"{SUBMIT}.includes('-o {{{{results_dir}}}}')")
    pg.wait_for_function("document.activeElement?.dataset?.arg === 'results_dir'")


def test_what_a_run_becomes_the_results_folder_and_how_high_it_all_is(pg):
    _open_case(pg, "bin_xml")
    _flow(pg, "next")
    pg.wait_for_selector(".rn-program[data-found='1']")
    pg.wait_for_selector(".su-cmds[data-run='1'] .su-cmd")
    assert pg.locator(".rn-becomes").inner_text() == "Run 1 becomes:"
    assert "{{" not in pg.locator(".su-cmds .su-cmd").inner_text()
    # each ready one says what it looks like for run 1
    pg.wait_for_function(f"/Run 1: -o .*round_1/.test(document.querySelector({ARG.format('results_dir')!r}).title)")
    assert "{{results_dir}}" in pg.locator(ARG.format("results_dir")).get_attribute("title")
    # what each one became: behind its own button
    assert pg.locator(".su-parts").count() == 0
    pg.locator(".su-parts-open").click()
    pg.wait_for_selector(".su-parts tr[data-part=results_dir]")
    pg.locator(".su-parts-open").click()
    # the results' folder: a field as the study keeps it, the ready ones, and under it the folder of the round
    assert pg.locator(".su-results-dir").input_value() == pg.evaluate(f"{STUDY}.launcher.results.dir")
    pg.locator(".su-results-where [data-results=one]").click()
    pg.wait_for_function(f"{STUDY}.launcher.results.dir === '{{{{study_dir}}}}/stat'")
    pg.wait_for_function("/Round 1 writes: .*stat.*csv.*0 there now/.test(document.querySelector('.fo-resolved')?.innerText.replace(/[\\u2066-\\u2069]/g, ''))")
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{STUDY}.launcher.results.dir !== '{{{{study_dir}}}}/stat'")
    _field(pg, ".su-results-dir", "answers")
    pg.wait_for_function(f"{STUDY}.launcher.results.dir === 'answers/round_{{{{round}}}}'")
    pg.keyboard.press("Control+z")
    # starts in: the list, and under it the folder it means
    assert pg.locator(".su-starts-at").inner_text().replace("\\", "/").endswith("/bin")
    # all of it is low enough for the runs' table to be seen under it
    pg.wait_for_selector(".rt-table tbody tr")
    pg.evaluate("document.activeElement?.blur()")
    pg.mouse.move(700, 880)
    h = pg.locator(".rc-how").bounding_box()["height"]
    assert h <= 290, h          # (SWP-4: the owner asked for what each thing is written as and what it becomes, a line each)
    _shot(pg, "en_python")
    # a parameters file, and an error
    _field(pg, ".sw-run .su-command", "{{params_file}}")
    pg.wait_for_function("document.querySelector('.su-cmds .su-cmd')?.textContent.includes('.json')")
    _shot(pg, "en_params_file")
    _field(pg, ".sw-run .su-program", "/no/such/Program.exe")
    pg.wait_for_selector(".rn-program[data-found='0'] .rl.error")
    _shot(pg, "en_error")


def test_the_command_and_the_results_in_hebrew(pg):
    _open_case(pg, "bin_xml")
    set_language(pg, "he")
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".su-cmds[data-run='1'] .su-cmd")
    assert pg.locator(".rn-becomes").inner_text().startswith("ריצה 1")
    assert pg.locator(ARG.format("results_dir")).get_attribute("title").startswith("תיקיית התוצאות\n")
    assert pg.locator(".rn-results .rn-label").inner_text().startswith("התוצאות נכתבות אל")
    for sel in (".su-command", ".su-program", ".su-cmds .su-cmd", ".su-results-dir"):      # code reads left to right
        assert pg.locator(sel).evaluate("e => getComputedStyle(e).direction") == "ltr", sel
    pg.wait_for_selector(".rt-table tbody tr")
    _shot(pg, "he_python")
