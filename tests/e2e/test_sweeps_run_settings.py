"""SM-E19 (owner, 2026-12-22): Next runs' Run settings - first in the side, its summary of what really runs, the folders
resolved by the server, and the command's helpers: a ready command, a placeholder put in at the caret, a command kept as
a template and taken back."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_workspace import _field, _flow, _new_study, _to_sweeps  # noqa: E402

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
    assert side.locator("> *").first.get_attribute("class").startswith("card rc-how")      # Run settings is first
    # closed: the real command of run 1, where it starts, where round 1 writes (full paths, no {{...}})
    pg.wait_for_function("document.querySelector('.rc-how .rs-sum')?.innerText.includes('Round 1 writes to')")
    said = pg.locator(".rc-how .rs-sum").inner_text()
    assert "{{" not in said and "program.py -o" in said and "Starts in" in said and os.path.join("bin_xml", "stat", "round_1") in said
    assert pg.locator(".rc-how").get_attribute("open") is None
    assert side.locator(".rc-run").count() == 1 and side.locator(".btn.primary").count() == 1    # one main button
    assert not side.locator(".rc-write").is_visible() and not side.locator(".lp-reset").is_visible()   # the rest is folded
    pg.locator(".rc-how > summary .card-title").click()
    pg.wait_for_selector(".rc-how[open] .su-command")
    # the card stays open when the command field is left (it closed itself)
    _field(pg, ".sw-run .su-command", "Program.exe -x 1")
    pg.wait_for_function(f"{SUBMIT} === '[\"Program.exe\",\"-x\",\"1\"]'")
    assert pg.locator(".rc-how").get_attribute("open") is not None
    # Start from: a ready command made from the study's columns, the program's word kept and selected
    _menu(pg, ".su-pre", "One flag per variable")
    pg.wait_for_function(f"{CMD} === 'Program.exe -o {{{{results_dir}}}} --azimuth {{{{azimuth}}}} --distance {{{{distance}}}} --wind {{{{wind}}}}'")
    pg.wait_for_function("(() => { const e = document.querySelector('.sw-run .su-command'); return document.activeElement === e && e.selectionStart === 0 && e.selectionEnd === 11 })()")
    assert "Ctrl+Z brings yours back" in pg.locator(".toast").last.inner_text()
    # Insert: at the caret, with its spaces
    pg.locator(".sw-run .su-command").evaluate("e => { e.focus(); e.setSelectionRange(11, 11) }")
    _menu(pg, ".su-ins", "The run's number")
    pg.wait_for_function(f"{CMD}.startsWith('Program.exe {{{{run_index}}}} -o {{{{results_dir}}}}')")
    pg.locator(".su-cmd-tools .su-ins").click()                                   # a column's value, from the submenu
    pg.locator(".menu.ctx button", has_text="One input").hover()
    assert pg.locator(".menu.ctx button", has_text="{{program_dir}}").count() == 0     # not a name a command knows
    pg.locator(".menu.ctx button", has_text="The value of wind").click()
    pg.wait_for_function(f"{CMD}.startsWith('Program.exe {{{{run_index}}}} {{{{wind}}}} -o')")
    mine = pg.evaluate(SUBMIT)
    # My commands: kept under a name - never with the emptying, the workers or the variables' files
    _menu(pg, ".su-tpl", "Save this command")
    pg.locator(".dialog input").fill("Bin program")
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_selector(".dialog select")                                        # the program folder: keep it too?
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_function("fetch('/api/sweeps/commands/templates').then((r) => r.json()).then((r) => r.templates.length === 1)")
    t = pg.evaluate("fetch('/api/sweeps/commands/templates').then((r) => r.json())")
    with open(os.path.join(t["folder"], "Bin program.json"), encoding="utf-8") as f:
        kept = json.load(f)["launcher"]
    assert json.dumps(kept["submit"], separators=(",", ":")) == mine and "workdir" not in kept
    assert kept["results"] == {"dir": "stat/round_{{round}}", "pattern": "stat_*.csv", "relative": True}
    assert not {"local_workers", "sources", "commands", "status"} & set(kept)
    _field(pg, ".sw-run .su-command", "other.exe")
    pg.wait_for_function(f"{SUBMIT} === '[\"other.exe\"]'")
    clean = pg.evaluate("window.__svStudy.state().study.launcher.results.clean")
    _menu(pg, ".su-tpl", "Bin program")
    pg.wait_for_function(f"{SUBMIT} === {json.dumps(mine)}")
    assert pg.evaluate("window.__svStudy.state().study.launcher.results.clean") == clean
    assert "{{program_dir}}" not in pg.evaluate(CMD)
    # the folders: the study file, and the results folder as the server resolves it - next to the study, in the program folder
    assert pg.locator(".fo-study .fo-path").inner_text().endswith("bin_xml.svstudy.json")
    assert pg.locator(".su-results-where").get_attribute("data-choice") == "other"
    assert "Round 1 writes to" in pg.locator(".fo-resolved").inner_text()
    pg.locator(".su-results-where [data-results=program]").click()
    there = os.path.join("bin_xml", "bin", "stat", "round_1")
    pg.wait_for_function("p => document.querySelector('.fo-resolved > code')?.innerText.endsWith(p)", arg=there)
    assert pg.locator(".fo-arg code").inner_text() == os.path.join("stat", "round_1")       # as the command gets it
    assert pg.evaluate("window.__svStudy.state().study.launcher.results.dir") == "{{program_dir}}/stat/round_{{round}}"
    assert pg.locator(".su-results-sub").input_value() == "stat"
    pg.wait_for_selector(".fo-clean-say[data-files='0']")                         # what emptying would delete, said beside it
    assert "stat_*.csv" in pg.locator(".fo-clean-say").inner_text() and pg.locator(".su-clean").is_visible()
    pg.locator(".su-results-where [data-results=study]").click()
    pg.wait_for_function("p => document.querySelector('.fo-resolved > code')?.innerText.endsWith(p)", arg=os.path.join("next", "round_1", "results"))
    assert pg.locator(".fo-arg").count() == 0
    pg.keyboard.press("Control+z")                                                # one Undo per choice
    pg.wait_for_function("window.__svStudy.state().study.launcher.results.dir === '{{program_dir}}/stat/round_{{round}}'")


def test_an_empty_study_shows_no_error_and_missing_leads_to_the_command(pg):
    _new_study(pg)
    pg.locator(".sw-way[data-start=nothing] .sw-start-go, .sw-way[data-start=nothing] button").first.click()
    _flow(pg, "next")
    pg.wait_for_selector(".sw-run .rc-next[data-missing~=command]")
    assert pg.locator(".rc-how").get_attribute("open") is not None                # nothing typed yet: open
    assert pg.locator(".rc-how .sw-error").count() == 0                           # and nothing is red before a word is typed
    assert pg.locator(".su-results-where [data-results=program]").is_disabled()   # no program folder yet
    assert "Not saved yet" in pg.locator(".fo-study").inner_text()
    pg.locator(".rc-how > summary .card-title").click()
    pg.wait_for_selector(".rc-how:not([open])")
    assert "No command yet" in pg.locator(".rc-how .rs-sum").inner_text()
    pg.locator(".rc-next .rc-to-command").click()                                 # Missing: the command -> its field
    pg.wait_for_function("document.querySelector('.rc-how').open && document.activeElement === document.querySelector('.sw-run .su-command')")
    _field(pg, ".sw-run .su-command", "Program.exe {{azimuth}}")
    pg.wait_for_function("!document.querySelector('.sw-run .rc-next').dataset.missing.includes('command')")
    assert pg.locator(".rc-next .rc-to-command").count() == 0
    assert pg.locator(".rc-how").get_attribute("open") is not None                # left open: the folders come next
