"""SM-E19 (owner, 2026-12-22) / RN-2: the Run screen's three rows - the program, the real line, the results; the folder
resolved by the server, and the command's helpers: a ready command, a placeholder put in at the caret, a command kept as
a template and taken back."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_workspace import _command, _field, _flow, _folds, _new_study, _to_sweeps  # noqa: E402

CMD = "document.querySelector('.sw-run .su-command').value"
SUBMIT = "JSON.stringify(window.__svStudy.state().study.launcher.submit)"


def _menu(pg, button, text):
    pg.locator(f".su-cmd-tools {button}").click()
    pg.locator(".menu.ctx button", has_text=text).first.click()


def test_a_ready_command_a_placeholder_a_saved_command_and_the_folders(pg):
    _to_sweeps(pg)                                                                # the example, as a user meets it: no fold opened
    pg.locator(".sw-way[data-start=nothing] .sw-cases-open").click()
    pg.locator(".sw-case-pick[data-case=bin_xml]").click()
    pg.wait_for_selector(".sw-flow[data-flow=next] .sw-run .rc-next")
    side = pg.locator(".sw-run")
    # three rows, over the whole width; the program with its folder in one field, found
    boxes = [pg.locator(f".rn-{c}").bounding_box() for c in ("program", "command", "results")]
    assert boxes[0]["y"] < boxes[1]["y"] < boxes[2]["y"]
    assert pg.locator(".su-program").input_value().endswith("bin/program.py")
    pg.wait_for_selector(".rn-program[data-found='1']")
    # the real command of the first run is in sight, no {{...}} in it, and where round 1 writes
    pg.wait_for_selector(".su-cmds[data-run='1'] .su-cmd")
    said = pg.locator(".su-cmds .su-cmd").inner_text()
    assert "{{" not in said and "program.py -o" in said
    assert os.path.join("bin_xml", "stat", "round_1") in pg.locator(".fo-resolved").inner_text()
    assert side.locator(".rc-run").count() == 1 and side.locator(".btn.primary").count() == 1    # one main button
    assert not side.locator(".rc-write").is_visible() and side.locator(".lp-reset").count() == 0  # the rest is folded
    assert not pg.locator(".su-where").is_visible() and not pg.locator(".lp-run").is_visible()
    # the {{...}} only behind Edit the command; the table is wholly in sight, nothing over it; no example to press by mistake
    assert pg.locator(".su-command, .su-parts, .sw-run .sw-try").count() == 0
    pg.wait_for_selector(".rt-table tbody tr")
    top = pg.locator(".rt-wrap").bounding_box()
    under = pg.evaluate("([x, y]) => !!document.elementFromPoint(x, y)?.closest('.rt-wrap')", [top["x"] + top["width"] / 2, top["y"] + top["height"] - 6])
    assert under and top["y"] + top["height"] <= pg.viewport_size["height"]
    # the help of a field: what goes there, an example, put in with one press - one Undo
    pg.locator(".rn-results .fh-open").first.click()
    pg.wait_for_selector(".fh-box .fh-what")
    pg.locator(".fh-box .fh-put").click()
    pg.wait_for_function("window.__svStudy.state().study.launcher.results.dir === '{{program_dir}}/stat/round_{{round}}'")
    pg.keyboard.press("Control+z")
    pg.wait_for_function("window.__svStudy.state().study.launcher.results.dir === 'stat/round_{{round}}'")
    # D4: a number typed as it is - said at the command, the button grey with the reason, one press puts it right
    _folds(pg)
    cmd = pg.evaluate(CMD)
    _field(pg, ".sw-run .su-command", cmd.replace("{{run_index}}", "7"))
    pg.wait_for_selector(".rn-command .rl[data-code=one_file]")
    pg.wait_for_selector(".rc-run:disabled")
    assert "-per 7" in pg.locator(".lp-why").inner_text()
    pg.locator(".rn-command .rl-fix[data-fix=put_words]").click()
    pg.wait_for_function(f"{CMD} === {json.dumps(cmd)}")
    pg.wait_for_selector(".rc-run:enabled")
    _command(pg, "Program.exe -x 1")
    pg.wait_for_function(f"{SUBMIT} === '[\"Program.exe\",\"-x\",\"1\"]'")
    pg.wait_for_selector(".rn-program[data-found='0']")
    # Start from: a ready command made from the study's columns, the program's word kept and selected
    _menu(pg, ".su-pre", "One flag per variable")
    pg.wait_for_function(f"{CMD} === '-o {{{{results_dir}}}} --azimuth {{{{azimuth}}}} --distance {{{{distance}}}} --wind {{{{wind}}}}'")
    assert pg.locator(".su-program").input_value() == "Program.exe"
    assert "Ctrl+Z brings yours back" in pg.locator(".toast").last.inner_text()
    # Insert: at the caret, with its spaces
    pg.locator(".sw-run .su-command").evaluate("e => { e.focus(); e.setSelectionRange(0, 0) }")
    _menu(pg, ".su-ins", "The run's number")
    pg.wait_for_function(f"{CMD}.startsWith('{{{{run_index}}}} -o {{{{results_dir}}}}')")
    pg.locator(".su-cmd-tools .su-ins").click()                                   # a column's value, from the submenu
    pg.locator(".menu.ctx button", has_text="One input").hover()
    assert pg.locator(".menu.ctx button", has_text="{{program_dir}}").count() == 0     # not a name a command knows
    pg.locator(".menu.ctx button", has_text="The value of wind").click()
    pg.wait_for_function(f"{CMD}.startsWith('{{{{run_index}}}} {{{{wind}}}} -o')")
    mine = pg.evaluate(SUBMIT)
    # My commands: kept under a name - never with the emptying, the workers or the variables' files
    _menu(pg, ".su-tpl", "Save this command")
    pg.locator(".dialog input").fill("Bin program")
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_function("fetch('/api/sweeps/commands/templates').then((r) => r.json()).then((r) => r.templates.length === 1)")
    t = pg.evaluate("fetch('/api/sweeps/commands/templates').then((r) => r.json())")
    with open(os.path.join(t["folder"], "Bin program.json"), encoding="utf-8") as f:
        kept = json.load(f)["launcher"]
    assert json.dumps(kept["submit"], separators=(",", ":")) == mine and "workdir" not in kept
    assert kept["results"] == {"dir": "stat/round_{{round}}", "pattern": "stat_*.csv", "relative": True}
    assert not {"local_workers", "sources", "commands", "status"} & set(kept)
    _command(pg, "other.exe")
    pg.wait_for_function(f"{SUBMIT} === '[\"other.exe\"]'")
    clean = pg.evaluate("window.__svStudy.state().study.launcher.results.clean")
    _menu(pg, ".su-tpl", "Bin program")
    pg.wait_for_function(f"{SUBMIT} === {json.dumps(mine)}")
    assert pg.evaluate("window.__svStudy.state().study.launcher.results.clean") == clean
    assert "{{program_dir}}" not in pg.evaluate(CMD)
    # the folders: the study file, and the results folder as the server resolves it - next to the study, in the program folder
    assert pg.locator(".fo-study .fo-path").inner_text().endswith("bin_xml.svstudy.json")
    assert pg.locator(".su-results-where").get_attribute("data-choice") == "other"
    assert os.path.join("stat", "round_1") in pg.locator(".fo-resolved").inner_text()
    assert pg.locator(".su-results-where [data-results=program]").is_disabled()       # no program folder now
    _field(pg, ".su-program", os.path.join(os.path.dirname(pg.evaluate("window.__svStudy.state().path")), "bin", "program.py"))
    pg.wait_for_selector(".su-results-where [data-results=program]:not([disabled])")
    pg.locator(".su-results-where [data-results=program]").click()
    there = os.path.join("bin_xml", "bin", "stat", "round_1")
    pg.wait_for_function("p => document.querySelector('.fo-resolved > code')?.innerText.endsWith(p)", arg=there)
    assert os.path.join("stat", "round_1") in pg.locator(".fo-resolved > code").get_attribute("title").splitlines()[1]     # as the command gets it
    assert pg.evaluate("window.__svStudy.state().study.launcher.results.dir") == "{{program_dir}}/stat/round_{{round}}"
    assert pg.locator(".su-results-sub").input_value() == "stat"
    pg.wait_for_selector(".fo-clean[data-files='0']")                             # what emptying would delete, under the pointer
    assert "stat_*.csv" in pg.locator(".fo-clean").get_attribute("title") and pg.locator(".su-clean").is_visible()
    pg.locator(".su-results-where [data-results=study]").click()
    # E1: a folder of the study's own beside it - stat/<the study's name>/round_1
    pg.wait_for_function(r"/bin_xml[\\/]stat[\\/][^\\/]+[\\/]round_1$/.test(document.querySelector('.fo-resolved > code')?.innerText)")
    pg.keyboard.press("Control+z")                                                # one Undo per choice
    pg.wait_for_function("window.__svStudy.state().study.launcher.results.dir === '{{program_dir}}/stat/round_{{round}}'")


def test_an_empty_study_shows_no_error_and_missing_leads_to_the_command(pg):
    _new_study(pg)
    pg.locator(".sw-way[data-start=nothing] .sw-start-go, .sw-way[data-start=nothing] button").first.click()
    _flow(pg, "next")
    pg.wait_for_selector(".sw-run .rc-next[data-missing~=command]")
    assert pg.locator(".rc-how .sw-error").count() == 0                           # nothing is red before a word is typed
    assert pg.locator(".su-results-where [data-results=program]").is_disabled()   # no program folder yet
    assert "No command yet" in pg.locator(".su-cmds").inner_text()                # what is missing - never an empty place
    assert "Not saved yet" in pg.locator(".fo-study").inner_text()
    pg.locator(".rc-next .rc-to-command").click()                                 # Missing: the command -> the program first
    pg.wait_for_function("document.activeElement === document.querySelector('.sw-run .su-program')")
    _command(pg, "Program.exe {{azimuth}}")
    pg.wait_for_function("!document.querySelector('.sw-run .rc-next').dataset.missing.includes('command')")
    assert pg.locator(".rc-next .rc-to-command").count() == 0
    assert pg.locator(".su-program").input_value() == "Program.exe" and pg.evaluate(CMD) == "{{azimuth}}"
