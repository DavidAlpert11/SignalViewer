"""SM-E1 / E3 (owner, 2026-12-22) / RN-2: Next runs shows the full command of the table's selected run as it is typed - before
anything is sent - says which inputs it does not send, and starts the program in its own folder when asked."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_run_bar import _made, _open  # noqa: E402
from test_sweeps_workspace import _each_run, _command, _field, _flow  # noqa: E402

PICS = os.environ.get("SV_PICS", "/tmp")
CODE = ".su-cmds .su-cmd"


def test_run_settings_show_the_full_command_of_real_runs(pg):
    pg.set_viewport_size({"width": 1500, "height": 1000})
    _open_case(pg, "own_format")
    _flow(pg, "next")
    pg.wait_for_selector(".su-cmds[data-run='1']")
    first = pg.locator(CODE).first.inner_text()
    assert "{{" not in first and "-seed 1 -per 1 -perdata 3 azimuth " in first and " distance " in first
    assert pg.locator(".sw-run .rl.error, .su-cmd-error").count() == 0
    pg.locator(".su-cmds").scroll_into_view_if_needed()
    # a plain folder name: a sub-folder per round, seen in the command at once
    _field(pg, ".su-results-dir", "stat2")
    pg.wait_for_function("window.__svStudy.state().study.launcher.results.dir === 'stat2/round_{{round}}'")
    pg.wait_for_function("/stat2.round_1 -mc/.test(document.querySelector('.su-cmds .su-cmd').textContent)")
    # what each {{...}} became, and the other runs
    pg.locator(".su-parts-open").click()
    assert pg.locator(".su-parts tr[data-part=param_count] td code").first.inner_text() == "3"
    assert "how many name / value pairs" in pg.locator(".su-parts tr[data-part=param_count]").inner_text()
    _each_run(pg)
    pg.locator(".rt-table tr[data-n='2'] .rt-state").click()                       # the row selected: its command
    pg.wait_for_function("document.querySelector('.su-cmds .su-cmd').textContent.includes('-seed 2 -per 2 ')")
    # one run tried: it ends, its row is read, and no round is made
    pg.locator(".su-try").click()
    if pg.locator(".dialog.small", has_text="Save").count():
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_selector(".su-tried[data-exit='0'][data-rows='1']", timeout=60000)
    pg.locator(".su-tried summary").click()
    assert "miss_m" in pg.locator(".su-tried-rows").inner_text()
    assert pg.evaluate("(window.__svStudy.state().study.history ?? []).length") == 0
    pg.screenshot(path="/tmp/cmd_en.png")
    # an input left out of the command is said; so is a program that is not there
    _command(pg, "/no/such/bin/Program.exe -o {{results_dir}} -seed {{seed}} -az {{azimuth}} -d {{distance}}")
    pg.wait_for_selector(".rn-command .rl[data-code=unsent]")
    assert "wind" in pg.locator(".rn-command .rl[data-code=unsent]").inner_text() and pg.locator(".rc-run").is_disabled()
    pg.wait_for_selector(".rn-program[data-found='0'] .rl[data-code=program_folder_gone]")
    assert "/no/such/bin" in pg.locator(".rn-program .rl.error").inner_text()
    # by its number: the short command, and what the program will read for it
    pg.locator(".su-by-number").check()
    pg.wait_for_function("window.__svStudy.state().study.launcher.by_number?.flag === '-sweep'")
    _command(pg, "python own_program.py -o {{results_dir}} -seed {{seed}} -az {{azimuth}} -d {{distance}}")
    pg.wait_for_function("document.querySelector('.su-cmds .su-cmd').textContent.endsWith(' own_program.py -sweep 2')")
    assert "permutations.json" in pg.locator(".su-cmd-number").inner_text() and "-seed 2 -az " in pg.locator(".su-cmd-number .su-cmd").inner_text()
    set_language(pg, "he")
    pg.wait_for_function("document.querySelector('.rn-command .rl[data-code=unsent]')?.textContent.includes('{{param_pairs}}')")
    pg.locator(".su-cmds").scroll_into_view_if_needed()
    pg.screenshot(path="/tmp/cmd_he.png")


def test_a_long_run_line_is_opened_whole_by_a_press(pg):
    """FIN-1 A10: *Run 1 becomes* is three lines; a longer one is opened whole by one press, and folded again."""
    pg.set_viewport_size({"width": 1280, "height": 900})
    _open_case(pg, "own_format")
    _flow(pg, "next")
    pg.wait_for_selector(".su-cmds[data-run='1']")
    _command(pg, "python -o {{results_dir}} " + " ".join(f"--option_number_{i} {i}" for i in range(60)))
    pg.locator(".su-parts-open", has_text="All of it").wait_for()                 # the one press says so
    assert pg.locator(".sw-run .su-try").inner_text() == "Try one (saves the study first)"         # A11: edited, so the press saves
    _each_run(pg)
    assert pg.locator(".rc-space").count() == 0                                   # ... and no copy of Columns in Advanced
    cut = "(() => { const e = document.querySelector('.su-becomes > .su-cmd'); return e.scrollHeight - e.clientHeight })()"
    assert pg.evaluate(cut) > 2
    pg.locator(".su-parts-open").click()
    assert pg.evaluate(cut) <= 2
    pg.locator(".su-parts-open").click()
    assert pg.evaluate(cut) > 2


def test_the_tried_run_is_counted_in_its_round_by_a_press(pg, tmp_path):
    """FIN-1 B2: *Count it in round 1* - said there, taken back there; the round has the run, and says that it did not run again."""
    pg.set_viewport_size({"width": 1500, "height": 1000})
    _open(pg, _made(tmp_path, sleep=.1))
    pg.wait_for_selector(".su-cmds[data-run='1']")
    pg.locator(".su-try").click()
    if pg.locator(".dialog.small", has_text="Save").count():
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_selector(".su-tried[data-exit='0']", timeout=60000)
    assert pg.locator(".su-tried-count[data-counted='0']").inner_text() == "Count it in round 1"
    pg.locator(".su-tried").screenshot(path=os.path.join(PICS, "count_en.png"))
    pg.locator(".su-count").click()
    pg.wait_for_selector(".su-tried-count[data-counted='1']")
    assert "It counts in round 1: this run will not be run again." in pg.locator(".su-tried-count").inner_text()
    pg.locator(".su-count-off").click()
    pg.locator(".su-count").click()
    pg.wait_for_selector(".su-tried-count[data-counted='1']")
    set_language(pg, "he")
    pg.locator(".su-tried-count", has_text="היא נספרת בסבב 1").wait_for()
    pg.locator(".su-tried").screenshot(path=os.path.join(PICS, "count_he.png"))
    # closed (or after a reload) the page still says what waits, from the server's answer, with its undo
    pg.locator(".su-tried-close").click()
    pg.locator(".su-waiting", has_text="ריצה 1 נוסתה ונספרת בסבב 1").wait_for()
    pg.locator(".su-waiting").screenshot(path=os.path.join(PICS, "waits_he.png"))
    at = pg.evaluate("window.__svStudy.state().path")
    pg.reload()
    pg.wait_for_selector(".app")
    set_language(pg, "en")
    _open(pg, at)
    pg.locator(".su-waiting", has_text="Run 1 was tried and counts in round 1: it will not be run again.").wait_for()
    pg.locator(".su-waiting").screenshot(path=os.path.join(PICS, "waits_en.png"))
    pg.locator(".su-waiting .su-count-off").click()
    pg.locator(".su-waiting").wait_for(state="detached")
    pg.locator(".su-try").click()
    pg.wait_for_selector(".su-tried[data-exit='0']", timeout=60000)
    pg.locator(".su-count").click()
    pg.wait_for_selector(".su-tried-count[data-counted='1']")
    pg.wait_for_selector(".rn-run-all:not([disabled])")
    pg.locator(".rn-run-all").first.click()
    if pg.locator(".dialog.small", has_text="Save").count():
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_function("window.__svStudy.state().study.history?.length === 1 && window.__svStudy.state().study.history[0].proposals.every((p) => p.state === 'done')", timeout=120000)
    assert pg.evaluate("window.__svStudy.state().study.history[0].trial") == [{"run": 1, "counted": True}]
    pg.wait_for_selector(".sw-flow[data-flow=results]")                          # the round's end brings its results on screen by itself
    _flow(pg, "next")
    pg.locator("[role=tab][data-tab=rounds]").click()
    assert pg.locator(".nr-trial").inner_text() == "Run 1 was tried before and not run again."
    # FIN-1 C6: why the round was made, and a run to come back to; one Undo each
    saved = "window.__svStudy.state().study"
    note = pg.locator(".nr-note input")
    note.fill("a first look")
    note.press("Enter")
    pg.wait_for_function(f"{saved}.round_notes?.[1] === 'a first look'")
    pg.locator("[role=tab][data-tab=sent]").click()
    pg.locator(".rt-table tr[data-n='2'] .rt-star-btn").click()
    pg.locator(".rt-table tr[data-n='3'] .rt-star-btn").click()
    pg.wait_for_function(f"JSON.stringify({saved}.starred) === '{{\"1\":[2,3]}}'")
    pg.locator(".rt-starred", has_text="Starred only (2)").click()
    pg.wait_for_function("document.querySelectorAll('.rt-table tbody tr[data-n]').length === 2")
    pg.screenshot(path=os.path.join(PICS, "starred_en.png"))
    pg.locator(".rt-table tr[data-n='3'] .rt-star-btn").click()
    pg.wait_for_function("document.querySelectorAll('.rt-table tbody tr[data-n]').length === 1")
    pg.keyboard.press("Control+z")
    pg.wait_for_function("document.querySelectorAll('.rt-table tbody tr[data-n]').length === 2")
    pg.locator("[role=tab][data-tab=rounds]").click()
    assert pg.locator(".nr-note input").input_value() == "a first look"
    assert [x.get_attribute("data-run") for x in pg.locator(".nr-starred li").all()] == ["2", "3"] and "Run 2, round 1: a = 2" in pg.locator(".nr-starred").inner_text()
    pg.locator(".nr-rounds").screenshot(path=os.path.join(PICS, "rounds_en.png"))
    set_language(pg, "he")
    pg.locator(".nr-starred", has_text="ריצות עם כוכב").wait_for()
    pg.locator(".nr-rounds").screenshot(path=os.path.join(PICS, "rounds_he.png"))


@pytest.mark.parametrize("when", ["after a star", "after Starred only"])
def test_the_runs_a_person_took_hold_of_stay_when_the_rounds_end_is_heard(pg, tmp_path, when):
    """A round's results are on the page a moment before the server says that it has ended. Whoever went to its runs meanwhile
    was thrown to *Next runs* when that word came: the run he was about to star, and *Starred only*, gone from under his hand.
    Here the server's *it ended* is held back until he has starred - or chosen *Starred only*, which stays chosen."""
    pg.set_viewport_size({"width": 1500, "height": 1000})
    held = [True]

    def late_end(route):
        answer = route.fetch()
        body = answer.json()
        if held[0] and not body.get("running") and body.get("points"):
            body["running"] = True
        route.fulfill(response=answer, json=body)
    _open(pg, _made(tmp_path, sleep=.1))
    pg.route("**/api/sweeps/loop/progress*", late_end)
    pg.locator(".rb .rc-run").click()
    if pg.locator(".dialog.small", has_text="Save").count():
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_selector(".sw-flow[data-flow=results]")                          # its results came on screen, the end not yet heard
    _flow(pg, "next")
    pg.locator("[role=tab][data-tab=sent]").click()
    def heard():
        held[0] = False
        pg.wait_for_function("window.__svStudy.state().loopProgress?.running === false")
        pg.locator("[role=tab][data-tab=next]").wait_for()                       # (the page has heard it)
    pg.locator(".rt-table tr[data-n='2'] .rt-star-btn").click()
    if when == "after a star":
        heard()
    pg.locator(".rt-table tr[data-n='3'] .rt-star-btn").click()
    pg.locator(".rt-starred", has_text="Starred only (2)").click()
    if when != "after a star":
        pg.wait_for_function("document.querySelectorAll('.rt-table tbody tr[data-n]').length === 2")
        heard()
    pg.wait_for_function("document.querySelectorAll('.rt-table tbody tr[data-n]').length === 2")
    assert pg.locator(".rt-starred").get_attribute("aria-pressed") == "true"
    pg.unroute_all(behavior="wait")          # an answer still being held here would be cut by the page's end, and blamed on the next test
