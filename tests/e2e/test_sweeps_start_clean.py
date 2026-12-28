"""The owner's evening (2026-12-23): a study of the day before came back with its failed round 1; he set other columns,
the app sent the old ones, he found no way to be rid of the round - and had to build his command from memory."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import new_column  # noqa: E402
from test_features import env, goto_folder, pg, set_language  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_workspace import _command, _field, _flow, _folds, _more, _to_sweeps  # noqa: E402

CMD = "(document.querySelector('.sw-run .su-command')?.value ?? '')"


def test_a_brace_offers_what_can_be_put_in_and_ready_commands_are_in_sight(pg):
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    new_column(pg, "azimuth")
    pg.wait_for_selector(".pl-cols tr[data-col=azimuth]")
    _flow(pg, "next")
    assert "Program.exe -o {{results_dir}}" in pg.locator(".su-ready-cmd[data-preset=pairs]").inner_text()   # nothing to remember
    pg.locator(".su-ready-cmd[data-preset=pairs]").click()
    pg.wait_for_selector(".su-ready", state="detached")
    # the program's own field is selected: typing replaces it
    pg.wait_for_function("(() => { const e = document.querySelector('.sw-run .su-program'); return document.activeElement === e && e.value === 'Program.exe' && e.selectionEnd === 11 })()")
    _field(pg, ".sw-run .su-program", "My.exe")
    pg.locator(".rn-edit").click()                                           # given: one line, until it is edited
    pg.wait_for_function(f"{CMD}.startsWith('-o {{{{results_dir}}}} -per')")
    box = pg.locator(".sw-run .su-command")
    box.fill("")
    box.press_sequentially("-o {")
    pg.wait_for_selector(".su-complete li")
    assert pg.locator(".su-complete li").count() > 5
    box.press_sequentially("{res")
    assert pg.locator(".su-complete li").first.get_attribute("data-name") == "results_dir"
    box.press("Enter")
    assert pg.evaluate(CMD) == "-o {{results_dir}}" and pg.locator(".su-complete").count() == 0
    box.press_sequentially(" --az {{azi")
    pg.locator(".su-complete li[data-name=azimuth]").click()
    box.press_sequentially(" {{")
    pg.wait_for_selector(".su-complete")
    box.press("Escape")                                                      # the list only: the field stays
    assert pg.locator(".su-complete").count() == 0
    box.press("Backspace")
    box.press("Backspace")
    box.press("Enter")
    pg.wait_for_function("JSON.stringify(window.__svStudy.state().study.launcher.submit) === '[\"My.exe\",\"-o\",\"{{results_dir}}\",\"--az\",\"{{azimuth}}\"]'")


def _failed_round_reopened(pg):
    """The case with a failed round 1 of another column in its file, opened as the app opens a study of before."""
    _open_case(pg, "bin_xml")
    path = pg.evaluate("window.__svStudy.state().path")
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    d["history"] = [{"round": 1, "date": "2026-12-22", "folder": "next/round_1", "proposals": [
        {"run_id": f"old{i}", "table": "T1", "values": {"Kp": i, "wind": 0}, "state": "failed"} for i in range(2)]}]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function("window.__svStudy.state().study?.history?.length === 1")
    return path


def test_a_study_with_an_old_failed_round_says_so_and_starts_over_keeping_the_columns(pg):
    path = _failed_round_reopened(pg)
    _flow(pg, "next")
    pg.wait_for_selector(".rc-again[data-outdated='1']")
    pg.wait_for_selector(".su-cmds .su-cmd")
    assert "Kp" not in pg.locator(".su-cmds .su-cmd").inner_text()             # the command shown is of the columns of now
    _flow(pg, "columns")
    pg.locator(".pl-new").click()
    _field(pg, ".pl-new", "height")                                          # typed, not saved
    pg.wait_for_selector(".pl-cols tr[data-col=height]")
    _flow(pg, "next")
    _more(pg, "Start over")
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_function("!window.__svStudy.state().study.history?.length")
    pg.wait_for_selector(".rc-sofar", state="detached")
    assert "height" in pg.evaluate("JSON.stringify(window.__svStudy.state().study)")   # it was lost
    with open(path, encoding="utf-8") as f:
        assert "height" in f.read()
    set_language(pg, "he")


def test_an_outdated_round_runs_with_the_columns_of_now(pg):
    path = _failed_round_reopened(pg)
    _flow(pg, "next")
    pg.wait_for_selector(".rc-again[data-outdated='1']")
    pg.locator(".sw-run .rc-run").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.points?.length === 1 && !window.__svStudy.state().loopProgress.running", timeout=90000)
    with open(path, encoding="utf-8") as f:
        sent = json.load(f)["history"]
    assert len(sent) == 1 and set(sent[0]["proposals"][0]["values"]) == {"azimuth", "distance", "wind"}, sent
    pg.wait_for_function("window.__svStudy.state().study.history.map(r => Object.keys(r.proposals[0].values).sort().join()).join('|') === 'azimuth,distance,wind'")


def test_a_round_that_failed_whole_is_known_to_the_page(pg):
    _open_case(pg, "bin_xml")
    _flow(pg, "next")
    bad = os.path.join(os.path.dirname(pg.evaluate("window.__svStudy.state().path")), "broken.py").replace(os.sep, "/")
    with open(bad, "w") as f:                                                # (one that is not there is said before the round: D5)
        f.write("import sys; sys.exit('nothere.py: no licence')")
    _command(pg, f"python {bad} -o {{{{results_dir}}}} {{{{param_pairs}}}}")
    pg.locator(".sw-run .rc-run").click()
    pg.locator(".lp-go-anyway").click(timeout=60000)                          # U6: the first five failed the same way: it waits for an answer
    pg.wait_for_function("window.__svStudy.state().loopProgress?.error && !window.__svStudy.state().loopProgress.running", timeout=60000)
    pg.wait_for_selector(".rx-failed[data-round='1']")
    pg.wait_for_selector(".rt[data-view=sent] tr[data-live=failed]")          # RN-2: its runs, each with why it failed
    pg.locator(".nr-log").first.click()
    pg.locator(".nr-log-text", has_text="nothere.py").wait_for()


def test_how_another_study_runs_is_taken_with_its_folders(pg):
    _open_case(pg, "bin_xml")
    path = pg.evaluate("window.__svStudy.state().path")
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="New study").click()
    pg.locator(".sw-start-nothing").click()
    _flow(pg, "next")
    pg.locator(".su-cmd-tools .su-from-setup").click()                        # the one set-up: a study's file, only how it runs
    pg.locator(".su-setup .su-setup-file").click()
    goto_folder(pg, os.path.dirname(path))
    pg.locator(".dialog .fs-row", has_text=os.path.basename(path)).first.click()
    pg.locator(".dialog-foot .btn.primary").last.click()
    for part in ("columns", "goal"):
        pg.locator(f".su-setup-part[data-part={part}] input").uncheck()
    pg.locator(".su-setup-take").click()
    pg.locator(".su-setup").wait_for(state="detached", timeout=60000)          # (taken: until then the screen behind it is the one of before)
    pg.wait_for_selector(".sw-run .rn-edit, .sw-run .su-command")
    _folds(pg)
    pg.wait_for_function(f"{CMD}.includes('{{{{param_pairs}}}}')")
    st = pg.evaluate("window.__svStudy.state().study")
    assert os.path.normpath(st["launcher"]["workdir"]["folder"]) == os.path.join(os.path.dirname(path), "bin")
    assert st["launcher"]["results"]["relative"] and not st.get("history") and not st["shared"]
    assert not pg.locator(".toast", has_text="no column for").count()
