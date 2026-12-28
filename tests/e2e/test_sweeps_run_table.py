"""RN-2 (owner, 2026-12-23: "it was hard to find where each thing goes ... I did not see how the command would look ... once I
define what to run, show a table of the parameters that are about to run, and maybe let the user edit it"): the owner's
path - the program, the command, the results; the round's runs in a table, changed by hand; the command of the row
under it; the run and its states in the same table; a CSV read into it."""
import json
import os
import shutil
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import new_column, set_kind  # noqa: E402
from test_features import env, goto_folder, pg, save_as, set_language  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_workspace import _each_run, _field, _flow, _new_study, _next_round, _plan_col  # noqa: E402

EDITS = "window.__svStudy.state().study.next?.edited_runs"
PROG = '''
import sys, time
a = sys.argv; n = a[a.index("-per") + 1]; kv = a[a.index("-perdata") + 2:]; v = dict(zip(kv[::2], kv[1::2]))
time.sleep(1)
if v["azimuth"] == "77":
    print("cannot open the licence file"); sys.exit(3)
open(a[a.index("-o") + 1] + "/r_" + n + ".csv", "w").write("azimuth,wind,miss\\n%s,%s,%g\\n" % (v["azimuth"], v["wind"], float(v["azimuth"]) + 1))
'''


def _cell(pg, n, col):
    return pg.locator(f".rt-table tr[data-n='{n}'] td[data-col='{col}'] input")


def _type(pg, n, col, text):
    c = _cell(pg, n, col)
    c.fill(text)
    c.blur()


def test_the_owners_path_from_an_exe_to_a_round_changed_by_hand(pg):
    folder = os.path.join(pg.env["out"], "my tools")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(os.path.join(folder, "bin"))
    with open(os.path.join(folder, "bin", "my prog.py"), "w") as f:
        f.write(PROG)
    _new_study(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector("[data-part=setup]")
    _plan_col(pg, "azimuth", "10, 20, 30, 40")
    _plan_col(pg, "wind", "0, 5", role="hold")
    new_column(pg, "miss")
    set_kind(pg, "miss", "output")
    pg.wait_for_selector(".pl-cols tr[data-col=miss][data-role=output]")
    _flow(pg, "next")
    # 1 the program: a path with a space needs no quotes; its folder is where each run starts
    prog = os.path.join(folder, "bin", "my prog.py").replace(os.sep, "/")
    _field(pg, ".su-program", f"{sys.executable} {prog}")
    pg.wait_for_function(f"window.__svStudy.state().study.launcher.workdir?.folder === {json.dumps(os.path.dirname(prog))}")
    assert pg.evaluate("window.__svStudy.state().study.launcher.submit")[1:] == ["my prog.py"]
    # 2 the command: a ready one, around that program
    pg.locator(".su-ready-cmd[data-preset=pairs]").click()
    pg.wait_for_selector(".su-ready", state="detached")
    # 3 the results are where a new study puts them; round 1 says how much of everything it is, and takes all of it
    pg.locator(".sw-run .tk-how").select_option("first")
    _field(pg, ".sw-run .tk .tk-n", "3")
    pg.locator(".rc-math", has_text="The first 3 of 4 combinations").wait_for()
    pg.locator(".rn-run-all[data-runs='8']", has_text="Run all: 8 runs").wait_for()
    pg.locator(".sw-run .tk-how").select_option("all")
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="Save the study").first.click()
    save_as(pg, "mine.svstudy.json", folder)
    pg.wait_for_function("(window.__svStudy.state().path || '').endsWith('mine.svstudy.json')")
    pg.wait_for_selector(".rn-program[data-found='1']")
    # the runs about to be sent, before anything is
    pg.wait_for_selector(".rc-run[data-runs='8']")
    rows = pg.locator(".rt-table tbody tr")
    # D3: a row per set, its winds together; one tick for both, and the button says what is left
    assert rows.count() == 4 and "0, 5" in rows.first.inner_text() and "All 4 combinations × 2 values" in pg.locator(".rc-math").inner_text()
    rows.first.locator(".rt-tick input").uncheck()
    pg.wait_for_selector(".rc-run[data-runs='6']")
    rows.first.locator(".rt-tick input").check()
    pg.wait_for_selector(".rc-run[data-runs='8']")
    _each_run(pg)
    pg.wait_for_function("document.querySelectorAll('.rt-table tbody tr').length === 8")
    assert pg.locator(".rt-table th bdi").all_inner_texts() == ["azimuth", "wind"]
    assert pg.locator(".rc-run").get_attribute("aria-label").startswith("Run 8 runs") and not os.path.exists(os.path.join(folder, "next"))
    pg.wait_for_function("document.querySelector('.su-cmds .su-cmd')?.textContent.includes('-per 1 -perdata 2 azimuth 10 wind 0')")
    # a value changed: said, in the count and in the command under the table - and the envelope stays
    _type(pg, 3, "azimuth", "42")
    pg.wait_for_selector(".rt-table tr[data-n='3'][data-changed]")
    pg.wait_for_selector(".rt-said[data-changed='1']")
    pg.wait_for_function("document.querySelector('.su-cmds .su-cmd')?.textContent.includes('-per 3 -perdata 2 azimuth 42 wind 0')")
    assert "Run 3" in pg.locator(".su-cmds .rn-becomes").inner_text()
    assert pg.evaluate("window.__svStudy.state().study.search.params.azimuth.text") == "10, 20, 30, 40"
    # one unticked, one copied - the copy is the same run until a value changes, and says so
    pg.locator(".rt-table tr[data-n='4'] .rt-tick input").uncheck()
    pg.wait_for_selector(".rc-run[data-runs='7']")
    pg.locator(".rt-table tr[data-n='1'] .rt-state").click()
    pg.locator(".rt-table tr[data-n='1'] .rt-copy").click()
    pg.wait_for_selector(".rt-problems[data-n='1']")
    assert "the same as run 1" in pg.locator(".rt-table tr[data-n='9'] .rt-state").inner_text() and pg.locator(".rc-run").is_disabled()
    _type(pg, 9, "azimuth", "north")                                               # a word where a number goes
    pg.wait_for_function("document.querySelector(\".rt-table tr[data-n='9'] .rt-state\").innerText.includes('takes a number')")
    _type(pg, 9, "azimuth", "77")
    pg.wait_for_selector(".rt-problems", state="detached")
    pg.wait_for_selector(".rc-run[data-runs='8']:enabled")
    # kept when the step is left; one Undo per change
    _flow(pg, "columns")
    _flow(pg, "next")
    _each_run(pg)
    pg.wait_for_selector(".rt-said[data-changed='1'][data-added='1'][data-off='1']")
    pg.evaluate("document.activeElement?.blur()")
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{EDITS}.add[0].values.azimuth === 'north'")
    pg.keyboard.press("Control+y")
    pg.wait_for_selector(".rt-table tr[data-n='9']:not(:has(.sw-error))")
    # sent: exactly those runs, live in the same table
    pg.locator(".rc-run").click()
    if pg.locator(".dialog.small", has_text="Save").count():
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_selector(".rt[data-view=sent] .nr-runs[data-live='1'] tr[data-live=running]", timeout=60000)
    pg.wait_for_function("window.__svStudy.state().loopProgress?.points.length === 1 && !window.__svStudy.state().loopProgress.running", timeout=90000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)         # every round ends in Results: back to the runs
    _flow(pg, "next")
    _next_round(pg, "sent")
    pg.wait_for_selector(".nr-runs[data-live='0'] tr[data-n='9'][data-live=failed]")
    assert "(3)" in pg.locator("tr[data-n='9']").inner_text() and pg.locator(".nr-runs tr[data-live=done]").count() == 7
    pg.locator("tr[data-n='9'] .nr-log").click()
    pg.locator(".nr-log-text", has_text="cannot open the licence file").wait_for()
    pg.wait_for_function("document.querySelector('.su-cmds[data-view=sent] .rn-becomes')?.innerText.includes('Run 9')")
    # C1 / C3: one run did not come back - said with its number, values and reason; no star until it is gone on without
    pg.wait_for_selector(".rx-missing[data-n='1']")
    assert pg.locator(".rx-star").count() == 0 and "cannot open the licence file" in pg.locator("tr[data-n='9'] .nr-reason").inner_text()
    with open(os.path.join(folder, "mine.svstudy.json"), encoding="utf-8") as f:
        d = json.load(f)
    sent = [(p["run_index"], p["values"]["azimuth"], p["values"]["wind"]) for p in d["history"][0]["proposals"]]
    assert sent == [(1, 10, 0), (2, 10, 5), (3, 42, 0), (5, 30, 0), (6, 30, 5), (7, 40, 0), (8, 40, 5), (9, 77, 0)]
    assert "edited_runs" not in d["next"] and d["search"]["params"]["azimuth"]["text"] == "10, 20, 30, 40"


def test_a_csv_out_changed_and_in_again_and_the_changes_of_another_proposal(pg):
    _open_case(pg, "bin_xml")
    _flow(pg, "next")
    pg.wait_for_selector(".rc-run[data-runs='8']")
    _each_run(pg)
    out = pg.env["out"]
    pg.locator(".rt-export").click()
    save_as(pg, "runs.csv", out)
    path = os.path.join(out, "runs.csv")
    pg.wait_for_function("document.querySelector('.toast')?.innerText.includes('runs.csv')")
    lines = open(path).read().splitlines()
    assert lines[0].startswith("run,") and lines[0].endswith(",command") and len(lines) == 9 and "-per 1 " in lines[1]
    az = lines[0].split(",").index("azimuth")
    row = lines[1].split(",")
    row[az] = "55"
    with open(path, "w") as f:
        f.write("\n".join([lines[0], ",".join(row), *lines[2:5]]) + "\n")

    def read():
        pg.locator(".rt-import").click()
        goto_folder(pg, out)
        pg.locator(".dialog .fs-row", has_text="runs.csv").first.click()
        pg.click(".dialog-foot .btn.primary")
    read()
    pg.wait_for_selector(".rt-said[data-changed='1'][data-off='4']")
    assert _cell(pg, 1, "azimuth").input_value() == "55" and pg.locator(".rc-run").get_attribute("aria-label").startswith("Run 4 runs")
    # an unknown column is said, with its line - and nothing changes
    with open(path, "w") as f:
        f.write("azimuth,distance,gust\n1,2,3\n")
    read()
    pg.locator(".toast", has_text="Line 1: gust is no input of this study").wait_for()
    assert pg.locator(".rt-said[data-changed='1'][data-off='4']").count() == 1
    # the proposal changed under them: the changes are not used, and it says so; back to it, they are there
    _field(pg, ".tk .tk-n", "3")
    pg.wait_for_selector(".rc-run[data-runs='6']")
    assert "your 5 earlier changes" in pg.locator(".rt-stale").inner_text()
    pg.evaluate("document.activeElement?.blur()")
    pg.keyboard.press("Control+z")
    pg.wait_for_selector(".rc-run[data-runs='4']")
    pg.locator(".rt-back").click()
    pg.wait_for_selector(".rc-run[data-runs='8']")
    assert pg.evaluate(f"{EDITS} === undefined")
    # Hebrew: the same table, its columns from right to left
    set_language(pg, "he")
    pg.wait_for_function("document.querySelector('.rc-run').ariaLabel?.startsWith('להריץ 8 ריצות')")
    x = [pg.locator(f".rt-table td[data-col={c}]").first.bounding_box()["x"] for c in ("azimuth", "distance", "wind")]
    assert x[0] > x[1] > x[2]


def test_my_optimizer_is_asked_by_a_press_and_a_later_round_is_shown(pg):
    _open_case(pg, "next_optimizer")
    _flow(pg, "next")
    pg.wait_for_selector(".rc-run[data-runs][aria-disabled=false]")
    pg.locator(".rc-run").click()
    dlg = pg.locator(".dialog.small")
    pg.wait_for_function("window.__svStudy.state().loopProgress?.points.length === 1 && !window.__svStudy.state().loopProgress.running", timeout=120000)
    assert dlg.count() == 0
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)               # the first results shown at once (SR11)
    _flow(pg, "next")
    _next_round(pg, "next")
    pg.wait_for_selector(".rt-ask-go")                                             # looking runs nobody's program
    n = pg.locator(".rt-table").count()
    pg.locator(".rt-ask-go").click()
    pg.wait_for_selector(".rt-table tbody tr", timeout=60000)
    assert n == 0
    shown = pg.locator(".rt-table tbody tr").first.locator("input[dir=ltr]").first.input_value()
    pg.locator(".rc-run").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.points.length === 2 && !window.__svStudy.state().loopProgress.running", timeout=120000)
    pg.wait_for_function("window.__svStudy.state().study.history.length === 2")
    first = pg.evaluate("Object.values(window.__svStudy.state().study.history[1].proposals[0].values).map(String)")
    assert shown in first
