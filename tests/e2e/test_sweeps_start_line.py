"""SF step 5 (h1 1, h2 1; the owner, 2026-12-23: "what do I type, which command?"): a line that works pasted as it is typed
in a terminal, answered by a table, to the first round - no {{ }} typed, 8 runs sent, 8 back. And: a template taken into the
study by its parts, several tables in one dialog."""
import json
import os
import shutil
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from columns_ui import give, optimize  # noqa: E402
from test_features import env, goto_folder, pg, save_as, set_language  # noqa: E402,F401
from test_sweeps_workspace import _flow, _to_sweeps  # noqa: E402
from test_sweeps_flow import _files  # noqa: E402

STUDY = "window.__svStudy.state()"
# writes one file by its own number, as a program of the user's does; its folder is where it is started from
PROG = '''import os, sys
a = sys.argv; out = a[a.index("-o") + 1]; n = a[a.index("-per") + 1]; k = int(a[a.index("-perdata") + 1])
kv = a[a.index("-perdata") + 2:]; assert len(kv) == 2 * k; v = dict(zip(kv[::2], kv[1::2]))
os.makedirs(out, exist_ok=True)
miss = abs(float(v["azimuth"]) - 60) / 4 + abs(float(v["distance"]) - 2000) / 100 + float(v["wind"])
open(os.path.join(out, "result_" + n + ".csv"), "w").write("azimuth,distance,wind,miss\\n%s,%s,%s,%g\\n" % (v["azimuth"], v["distance"], v["wind"], miss))
'''
LINE = " sim.py -o stat/round_1 -per 7 -perdata 3 azimuth 40 distance 1500 wind 0"


def _program(pg):
    folder = os.path.join(pg.env["out"], "bin")
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    with open(os.path.join(folder, "sim.py"), "w") as f:
        f.write(PROG)
    return folder


def test_a_pasted_line_up_to_the_first_round(pg):
    folder = _program(pg)
    _to_sweeps(pg)
    assert pg.locator(".sw-starts .sw-start").count() == 3
    pg.locator(".ss-line").fill(sys.executable + LINE)
    # ONE-1: the command it became and run 1 of it; no value and no role is asked for here
    pg.wait_for_selector(".ss-run1")
    assert pg.locator(".ss-line-out").inner_text().endswith("sim.py -o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}")
    assert pg.locator(".ss-run1").inner_text().endswith("-per 1 -perdata 3 azimuth 40 distance 1500 wind 0")
    assert "azimuth, distance, wind" in plain(pg.locator(".ss-vars").inner_text())
    assert pg.locator(".ss-read input, .ss-read select").count() == 0
    # where the program is is said, and does not hold the way on
    assert pg.locator(".ss-where").get_attribute("data-found") == "0" and pg.locator(".ss-go").is_enabled()
    pg.locator(".ss-folder").click()
    goto_folder(pg, pg.env["out"])
    pg.wait_for_selector(".fs-here:has-text('is not in this folder')")
    goto_folder(pg, folder)
    pg.wait_for_selector(".fs-here.yes:has-text('is here')")
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".ss-where[data-found='1']")
    pg.wait_for_selector(".ss-go:enabled")
    pg.locator(".ss-go").click()
    # each input is in Columns with the value of the line: the values as people say them, and the role, are given there
    pg.wait_for_selector(".pl-cols tr[data-col=wind]")
    assert pg.evaluate(f"{STUDY}.study.search.params.azimuth.text") == "40"
    give(pg, "azimuth", "20 עד 80 בקפיצות של 20", "param")
    give(pg, "distance", "1500 ו 2000", "param")
    pg.wait_for_function(f"{STUDY}.study.search.params.distance.values?.length === 2 && !{STUDY}.study.unanswered?.includes('azimuth')")
    # Columns and goal: the inputs with their values, no {{ }} typed by anyone
    pg.wait_for_selector(".sw-flow[data-flow=columns]")
    st = pg.evaluate(f"{STUDY}.study")
    assert st["launcher"]["submit"][1:] == ["sim.py", "-o", "{{results_dir}}", "-per", "{{run_index}}", "-perdata", "{{param_count}}", "{{param_pairs}}"]
    assert os.path.normpath(st["launcher"]["workdir"]["folder"]) == folder and st["search"]["params"]["azimuth"]["text"] == "20:20:80"
    # Save beside the study's name says whether it is saved, and when
    assert pg.locator(".sw-save-state").inner_text() == "not saved"
    pg.locator(".sw-save").click()
    save_as(pg, "line.svstudy.json", pg.env["out"])
    pg.wait_for_function(f"({STUDY}.path || '').endsWith('line.svstudy.json')")
    pg.wait_for_function("/^saved \\d\\d:\\d\\d$/.test(document.querySelector('.sw-save-state').innerText)")
    _flow(pg, "next")
    pg.wait_for_selector(".rc-run[data-runs='8']:enabled")
    pg.locator(".rc-run").click()
    if pg.locator(".dialog.small .btn.primary").count():
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_function(f"{STUDY}.loopProgress?.points.length === 1 && !{STUDY}.loopProgress.running", timeout=90000)
    with open(os.path.join(pg.env["out"], "line.svstudy.json"), encoding="utf-8") as f:
        sent = json.load(f)["history"][0]["proposals"]
    assert len(sent) == 8 and {p["state"] for p in sent} == {"done"}, sent
    assert len([f for f in os.listdir(os.path.join(folder, "stat", "round_1")) if f.startswith("result_")]) == 8                       # each run its own file


def test_a_line_is_corrected_in_the_line_itself(pg):
    """What the app took for the run's number is an input, and a word that changes: {{name}} written in its place."""
    _to_sweeps(pg)
    pg.locator(".ss-line").fill(r"C:\work\bin>Program.exe --out res --speed 40 --id 3 fast")
    pg.wait_for_function("document.querySelector('.ss-line-out')?.innerText.endsWith('--speed {{speed}} --id {{run_index}} fast')")
    pg.locator(".ss-line").fill(r"C:\work\bin>Program.exe --out res --speed 40 --id {{id}} {{mode}}")
    pg.wait_for_function("document.querySelector('.ss-line-out')?.innerText.endsWith('--speed {{speed}} --id {{id}} {{mode}}')")
    pg.wait_for_function("document.querySelector('.ss-vars')?.dataset.n === '3'")
    pg.wait_for_selector(".ss-read .rl")                                      # nothing is the run's number now: said
    pg.locator(".ss-back").click()
    assert pg.locator(".sw-starts .sw-start").count() == 3


def test_the_owners_line_monte_carlo_and_values_in_two_files(pg):
    """2026-12-30: `-mc 1 -seed 123` is no input; with Monte Carlo on, the fixed seed becomes each run's own - not a second one."""
    folder = _program(pg)
    _to_sweeps(pg)
    pg.locator(".ss-line").fill(f"{sys.executable} {folder}/sim.py -o stat -mc 1 -seed 123 -per 1 -perdata 3 azimuth 30 a.xml:distance 1000 b.xml:gain 1")
    pg.wait_for_function("document.querySelector('.ss-run1')?.innerText.endsWith('-mc 1 -seed 123 -per 1 -perdata 3 azimuth 30 a.xml:distance 1000 b.xml:gain 1')")
    assert plain(pg.locator(".ss-vars").inner_text()).startswith("Variables: azimuth, distance (a.xml), gain (b.xml).")
    pg.locator(".ss-go").click()
    pg.wait_for_selector(".pl-cols tr[data-col=gain]")
    assert pg.evaluate(f"{STUDY}.study.launcher.sources") == {"distance": "a.xml", "gain": "b.xml"} and pg.locator(".pl-cols tr[data-col=mc]").count() == 0
    pg.evaluate("window.__svStudy.edit((s) => ({ ...s, monte_carlo: { count: 2 } }))")
    _flow(pg, "next")
    pg.locator(".su-add-seed").click()
    pg.wait_for_function(f"{STUDY}.study.launcher.submit.join(' ').includes('-mc 1 -seed {{{{seed}}}} -per')")
    assert pg.evaluate(f"{STUDY}.study.launcher.submit.filter((w) => w === '-seed').length") == 1


def test_build_it_with_me_writes_the_line(pg):
    folder = _program(pg)
    _to_sweeps(pg)
    pg.locator(".ss-build-open").click()
    pg.locator(".ss-program").fill(f"{sys.executable} {folder}/sim.py")
    pg.locator(".ss-build-row .ss-name").first.fill("azimuth")
    pg.locator(".ss-build-row .ss-name").first.press("Enter")
    pg.keyboard.type("wind")
    pg.wait_for_function("document.querySelector('.ss-line-out').innerText.includes('sim.py -o {{results_dir}} -per {{run_index}} -perdata {{param_count}} {{param_pairs}}')")
    pg.wait_for_function("/-per 1 -perdata 2 azimuth \\S+ wind /.test(document.querySelector('.ss-run1')?.innerText)")
    pg.locator(".ss-go").click()
    pg.wait_for_selector(".pl-cols tr[data-col=wind]")


def test_a_template_is_taken_by_its_parts_and_undone(pg):
    folder = _program(pg)
    _to_sweeps(pg)
    pg.locator(".ss-line").fill(f"{sys.executable} {folder}/sim.py -o stat -per 7 -perdata 1 azimuth 40")
    pg.locator(".ss-go").click()
    pg.wait_for_selector(".pl-cols tr[data-col=azimuth]")
    _files(pg, "Save as a template…")
    save_as(pg, "Mine.svstudy.json", os.path.join(pg.env["home"], ".signalviewer", "study_templates"))
    pg.wait_for_selector(".toast:has-text('Mine')")
    pg.evaluate("window.__svStudy.edit((s) => ({ ...s, shared: [{ name: 'gain' }], column_order: ['gain'], search: { params: { gain: { text: '1, 2', values: [1, 2] } }, constraints: [] } }))")
    pg.wait_for_selector(".pl-cols tr[data-col=gain]")
    before = pg.evaluate(f"{STUDY}.study")
    _files(pg, "Start from a template…")
    pg.locator(".sw-tpl-item[data-setup=Mine]").click()
    does = pg.locator(".su-setup-does")
    pg.wait_for_selector(".su-goes")
    assert "gain" in pg.locator(".su-goes").inner_text() and "azimuth" in does.inner_text()       # what goes, what comes
    pg.locator(".su-setup-part[data-part=run] input").uncheck()
    pg.locator(".su-setup-take").click()
    pg.wait_for_selector(".pl-cols tr[data-col=azimuth]")
    assert pg.locator(".pl-cols tr[data-col=gain]").count() == 0
    pg.evaluate("document.activeElement?.blur()")
    pg.keyboard.press("Control+z")
    pg.wait_for_selector(".pl-cols tr[data-col=gain]")
    assert pg.evaluate(f"{STUDY}.study") == before


def _together(pg):
    """Several tables picked at once: *together* is offered, one study of them all."""
    pg.wait_for_selector(".prompt-choice")
    pg.locator(".dialog-foot .btn.primary").click()


def test_several_tables_in_one_dialog_are_one_study(pg, tmp_path):
    for k in "ABC":
        (tmp_path / f"design_{k}.csv").write_bytes(f"Kp,wind,fuel\n1,0,{8 if k == 'A' else 7}\n2,0,9\n".encode())
    _to_sweeps(pg)
    pg.locator(".sw-open-any").click()
    goto_folder(pg, str(tmp_path))
    for k in "ABC":                                                          # a tick each, no key to know about
        pg.locator(".dialog .fs-item", has_text=f"design_{k}.csv").locator(".fs-tick").check()
    pg.wait_for_selector(".dialog-foot .btn.primary:has-text('(3)')")
    pg.click(".dialog-foot .btn.primary")
    _together(pg)
    pg.wait_for_function("window.__svSweeps.doc()?.tables?.length === 4")
    assert pg.locator(".sw-pills .sw-tbl-pill").count() == 1                       # one study, not three
    pg.wait_for_function("document.querySelectorAll('.tp-chip').length === 3")  # put together, a chip each
    set_language(pg, "he")


def test_a_line_pasted_over_the_open_study_keeps_its_goal_and_rounds(pg):
    """The study's own inputs stay as they are; one the new line lacks is asked about; one Undo brings all of it back."""
    folder = _program(pg)
    path = os.path.join(pg.env["out"], "over.svstudy.json")
    param = lambda n, v: {"text": v, "values": [float(x) for x in v.split(",")]}                                  # noqa: E731
    study = {"version": 1, "name": "over", "tables": [{"id": "T1", "name": "", "paths": ["next/round_*/collected_T1.csv"], "roles": {"miss": "output"},
             "constraints": ["miss <= 30"], "objective": {"expr": "miss", "sense": "min"}, "aggregate": "worst"}],
             "shared": [{"name": "azimuth"}, {"name": "gain"}], "search": {"params": {"azimuth": param("azimuth", "20, 40"), "gain": param("gain", "1, 2")}, "constraints": []},
             "column_order": ["azimuth", "gain", "miss"], "next": {"folder": "next/round_{{round}}"},
             "launcher": {"submit": ["old.exe", "{{azimuth}}", "{{gain}}"], "submit_mode": "run", "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", "format": "csv_row"}},
             "history": [{"round": 1, "date": "2026-12-22", "folder": "next/round_1", "proposals": [
                 {"run_id": "a1", "table": "T1", "values": {"azimuth": 20, "gain": 1}, "state": "done"}]}]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(study, f)
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function(f"{STUDY}.study?.history?.length === 1")
    before = pg.evaluate(f"{STUDY}.study")
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", "Paste a line")
    pg.keyboard.press("Enter")
    pg.locator(".ss-paste-dialog .ss-line").fill(f"{sys.executable} {folder}/sim.py -o stat/round_1 -per 7 -perdata 2 azimuth 40 wind 0")
    pg.wait_for_selector(".ss-lost-row[data-lost=gain]")                          # said, and asked
    assert "What rounds ran with it stays" in pg.locator(".ss-lost-row").inner_text()
    assert "azimuth: as in the study" in plain(pg.locator(".ss-vars").inner_text())          # not 40: the study's own values
    pg.wait_for_function("document.querySelector('.ss-run1')?.innerText.includes('azimuth 20')")
    assert pg.locator(".ss-go").is_disabled() and "gain" in pg.locator(".ss-open").inner_text()
    pg.locator("[data-lost-do=out]").click()
    pg.locator(".ss-go").click()
    pg.wait_for_selector(".ss-paste-dialog", state="detached")
    st = pg.evaluate(f"{STUDY}.study")
    assert "{{param_pairs}}" in st["launcher"]["submit"] and st["search"]["params"]["azimuth"]["values"] == [20, 40]
    assert "gain" not in st["search"]["params"] and "wind" in st["search"]["params"]
    assert st["history"] == before["history"] and st["tables"][0]["constraints"] == ["miss <= 30"] and st["tables"][0]["objective"] == before["tables"][0]["objective"]
    pg.evaluate("document.activeElement?.blur()")
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{STUDY}.study.launcher.submit[0] === 'old.exe'")
    assert pg.evaluate(f"{STUDY}.study") == before


def test_what_a_results_table_looks_like_is_beside_open_files(pg):
    _to_sweeps(pg)
    pg.locator(".sw-way[data-start=have] .ss-sample-open").click()
    box = pg.locator(".ss-sample")
    assert box.locator("tbody tr").count() == 4 and "What a results table looks like" in box.inner_text()
    pg.keyboard.press("Escape")
    box.wait_for(state="detached")


SLOW = "import time; time.sleep(%s)\n"
VIEW = "window.__svSweeps.doc()?.view.step"


@pytest.mark.parametrize("seconds", [0, 2])
def test_every_round_ends_in_results_by_itself(pg, seconds):
    """The owner's own path: a pasted line, one run tried, its outputs added, the goal, the round - and Results is there with
    the table open, whatever the program takes; a later round too. Quick: the round is over before the page asked once."""
    folder = _program(pg)
    with open(os.path.join(folder, "sim.py"), "w") as f:
        f.write(SLOW % seconds + PROG)
    _to_sweeps(pg)
    pg.locator(".ss-line").fill(f"{sys.executable} {folder}/sim.py -o stat/round_1 -per 7 -perdata 3 azimuth 40 distance 1500 wind 0")
    pg.locator(".ss-go").click()
    for name, values, kind in (("azimuth", "20 to 100 step 20", "param"), ("distance", "1500, 2000", "param"), ("wind", "0, 5", "hold")):
        give(pg, name, values, kind)
    _flow(pg, "next")
    pg.locator(".su-try").click()                                              # not saved yet: asked where, then tried
    save_as(pg, f"path{seconds}.svstudy.json", pg.env["out"])
    pg.locator(".su-tried-add").click(timeout=60000)
    pg.wait_for_function(f"{STUDY}.study.tables[0].roles.miss === 'output'")
    _flow(pg, "columns")
    optimize(pg, "miss", "min")
    pg.wait_for_function(f"{STUDY}.study.tables[0].objective.expr === 'miss'")
    _flow(pg, "next")
    for k in (1, 2):
        pg.locator(".rc-run[aria-disabled=false]").click()
        if pg.locator(".dialog.small .btn.primary").count():
            pg.locator(".dialog.small .btn.primary").click()
        pg.wait_for_function(f"{STUDY}.loopProgress?.points.length === {k} && !{STUDY}.loopProgress.running", timeout=120000)
        pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=15000)
        pg.wait_for_function(f"{VIEW} === 'results'", timeout=15000)               # the table is open, not "No table open"
        assert pg.locator(".sw-no-runs").count() == 0
        if k == 1:
            _flow(pg, "next")


def test_a_folder_of_tables_is_the_tables_and_the_other_way_is_offered(pg, tmp_path):
    d = tmp_path / "rina"
    d.mkdir()
    for k in "ABC":
        (d / f"design_{k}.csv").write_bytes(("Kp,wind,fuel\n" + "".join(f"{x},{w},{x + w + ord(k)}\n" for x in range(1, 9) for w in (0, 5))).encode())
    _to_sweeps(pg)
    pg.locator(".sw-open-any").click()
    goto_folder(pg, str(d))
    pg.locator(".dialog-foot .fs-this-folder").click()
    pg.wait_for_selector(".tp-chip[data-chip='t:design_C.csv'], .tp-chip:has-text('design_C')")
    assert pg.locator(".tp-chip").count() == 3
    pg.locator(".toast", has_text="3 tables, each").locator("button", has_text="Make it one table").click()
    pg.wait_for_function("(window.__svSweeps.doc()?.path || '').endsWith('rina')")
    assert pg.locator(".tp-chip").count() == 0


def test_this_folder_is_the_one_typed_also_while_it_is_being_listed(pg, tmp_path):
    """*Choose this folder* at once after Enter took the folder listed before it, with no word. The answer is held until the button was pressed."""
    d = tmp_path / "late"
    d.mkdir()
    for k in "AB":
        (d / f"design_{k}.csv").write_bytes(("Kp,wind,fuel\n" + "".join(f"{x},{w},{x + w}\n" for x in range(1, 9) for w in (0, 5))).encode())
    _to_sweeps(pg)
    pg.locator(".sw-open-any").click()
    pg.wait_for_function("!!document.querySelector('.crumbs input')?.value")
    held = []
    pg.route("**/api/fs/list", lambda r: held.append(r) if (r.request.post_data_json.get("path") or "") == str(d) else r.continue_())
    pg.fill(".crumbs input", str(d))
    with pg.expect_request("**/api/fs/list"):
        pg.press(".crumbs input", "Enter")
    with pg.expect_request("**/api/fs/list"):                                       # (the button asks for the folder in the box too)
        pg.locator(".dialog-foot .fs-this-folder").click()
    assert pg.locator(".dialog .crumbs").is_visible()
    for r in held:
        r.continue_()
    pg.wait_for_selector(".tp-chip:has-text('design_B')")
    assert pg.locator(".tp-chip").count() == 2


def test_an_assumption_and_where_one_was_after_a_reload(pg):
    folder = _program(pg)
    _to_sweeps(pg)
    pg.locator(".ss-line").fill(f"{sys.executable} {folder}/sim.py -o stat/round_1 -per 7 -perdata 3 azimuth 40 distance 1500 wind 0")
    pg.locator(".ss-go").click()
    pg.wait_for_selector(".pl-cols tr[data-col=wind]")
    pg.locator(".sw-save").click()
    save_as(pg, "wing.svstudy.json", pg.env["out"])
    pg.wait_for_function(f"({STUDY}.path || '').endsWith('wing.svstudy.json')")
    _files(pg, "Start from a template…")                                      # a file dialog opens beside the study
    pg.locator(".su-setup-file").click()
    pg.wait_for_function("p => document.querySelector('.crumbs input')?.value === p", arg=pg.env["out"])
    pg.keyboard.press("Escape"); pg.keyboard.press("Escape")
    pg.wait_for_selector(".su-setup", state="detached")
    _flow(pg, "next")
    pg.wait_for_timeout(300)
    pg.wait_for_function("window.__svSweeps.saved()")
    pg.reload()
    pg.wait_for_selector(".sw-flow[data-flow=next]", timeout=20000)             # the area, the study, the step
    assert pg.evaluate(f"{STUDY}.path").endswith("wing.svstudy.json")
    # the app opened anew (another window): the first screen says it
    page = pg.context.browser.new_context(viewport={"width": 1440, "height": 900}, locale="en-US").new_page()
    page.goto(pg.env["url"])
    page.locator(".sw-go-on", has_text="Go on with").click()
    page.wait_for_selector(".sw-flow[data-flow=next]", timeout=20000)
    page.context.close()


def test_a_study_saved_before_is_on_the_first_screen(pg, tmp_path):
    """V9: the start page listed nothing though a study had been saved."""
    f = tmp_path / "wing.svstudy.json"
    f.write_text(json.dumps({"version": 1, "name": "wing", "shared": [{"name": "Kp"}], "search": {"params": {"Kp": {"values": [1, 2]}}},
                             "tables": [{"id": "T1", "paths": ["a.csv"], "constraints": [], "objective": {"expr": "miss", "sense": "min"}}]}))
    pg.request.post(pg.env["url"] + "/api/sweeps/study/open", data={"study_path": str(f)})
    _to_sweeps(pg)
    pg.locator(".ss-recent button", has_text="wing").first.click()
    pg.wait_for_function(f"{STUDY}.path.endsWith('wing.svstudy.json')")


def _in_study(pg, tmp_path):
    """A study with a round and its table open, and the first screen over it (File, New study)."""
    tables = tmp_path / "tables"
    tables.mkdir()
    for k in "AB":
        (tables / f"design_{k}.csv").write_text("Kp,wind,fuel\n" + "".join(f"{i},0,{abs(i - 4) + ord(k)}\n" for i in range(8)))
    (tables / "notes.csv").write_bytes(b"")
    from test_sweeps_strip import _open, _study
    _study(tmp_path, 2)
    _open(pg, tmp_path)
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="New study").click()
    pg.wait_for_selector(".sw-welcome[data-part=new]")
    pg.locator(".sw-open-any").click()
    return tables


@pytest.mark.parametrize("folder", [False, True])
def test_several_tables_over_an_open_study(pg, tmp_path, folder):
    """The guide's writer: with a study open only the first of them opened, and nothing was said."""
    tables = _in_study(pg, tmp_path)
    (tables / "notes.csv").unlink()
    goto_folder(pg, str(tables))
    if not folder:
        for k in "AB":
            pg.locator(".dialog .fs-item", has_text=f"design_{k}.csv").locator(".fs-tick").check()
    pg.locator(".dialog-foot .fs-this-folder" if folder else ".dialog-foot .btn.primary").click()
    pg.wait_for_function("document.querySelectorAll('.tp-chip[data-chip*=design_]').length === 2", timeout=15000)
    if folder:
        pg.wait_for_selector(".toast:has-text('2')")                              # what the folder was taken as, with the other way
    pg.locator(".sw-back-to").click()
    pg.wait_for_function(f"{STUDY}.path.endsWith('strip.svstudy.json') && {STUDY}.study?.history?.length === 2")


def test_a_file_that_does_not_open_leaves_the_open_study(pg, tmp_path):
    tables = _in_study(pg, tmp_path)
    goto_folder(pg, str(tables))
    pg.locator(".dialog .fs-row", has_text="notes.csv").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".toast")
    pg.wait_for_timeout(1000)
    assert pg.evaluate(f"{STUDY}.path").endswith("strip.svstudy.json")


def test_a_tables_tab_beside_a_study_has_nothing_of_the_study(pg, tmp_path):
    """J1: tables opened beside a study kept its Run step - *Try one* there started the other study's program."""
    from test_sweeps_strip import _open, _study
    _study(tmp_path, 2)
    _open(pg, tmp_path)
    assert pg.locator(".sw-tbl-pill.on").inner_text().split("\n")[0].strip() == "strip"           # the study's tab, by its name
    tables = tmp_path / "tables"
    tables.mkdir()
    for k in "AB":
        (tables / f"design_{k}.csv").write_text("Kp,wind,fuel\n" + "".join(f"{i},0,{abs(i - 4) + ord(k)}\n" for i in range(8)))
    pg.locator(".sw-step-btn[data-flow=next]").click()                            # the study is on its Run screen
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="Open a table").click()
    goto_folder(pg, str(tables))
    for k in "AB":
        pg.locator(".dialog .fs-item", has_text=f"design_{k}.csv").locator(".fs-tick").check()
    pg.click(".dialog-foot .btn.primary")
    _together(pg)
    pg.wait_for_function("document.querySelectorAll('.tp-chip[data-chip*=design_]').length === 2", timeout=15000)
    steps = "Array.from(document.querySelectorAll('.sw-step-btn')).map((e) => e.dataset.flow).join()"
    assert pg.evaluate(steps) == "columns,data,results"
    assert pg.locator(".sw-tbl-pill").count() == 2 and "round" not in pg.locator("footer.status").inner_text()
    assert pg.locator(".sw-save-state").inner_text() == "not saved"               # its own Save, not the study's
    for s in ("columns", "data", "results"):
        pg.locator(f".sw-step-btn[data-flow={s}]").click()
        pg.wait_for_selector(f".sw-flow[data-flow={s}]")
        assert pg.locator(".sw-nav-done, .sw-nav [data-nav=setup], .sw-run").count() == 0, s
    # its own Run, when asked for, is an offer for these tables - not the study's round
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="Run more from the app").click()
    pg.wait_for_selector(".sw-flow[data-flow=next] .rc-offer")
    assert pg.locator(".rn").count() == 0
    # back on the study's tab: its Run, its round
    pg.locator(".sw-tbl-pill", has_text="strip").click()
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".rn:has-text('Round 3')")
    assert "2 rounds" in pg.locator("footer.status").inner_text()
    # its table closed: the study still has a tab
    pg.locator(".sw-tbl-pill", has_text="strip").locator(".x").click()
    pg.wait_for_selector(".sw-study-pill:not(.on)")
    pg.locator(".sw-study-pill", has_text="strip").click()
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".rn:has-text('Round 3')")


def test_the_folder_window_names_the_program_without_its_dot(pg, tmp_path):
    """J27: `./Program` beside a Hebrew sentence read as "Program/."."""
    (tmp_path / "Program").write_text("x")
    _to_sweeps(pg)
    set_language(pg, "he")
    pg.locator(".ss-line").fill("./Program -o stat/round_1 -per 7 -perdata 1 azimuth 40")
    pg.locator(".ss-folder").click()
    goto_folder(pg, str(tmp_path))
    pg.wait_for_selector(".fs-here.yes")
    assert plain(pg.locator(".fs-here").inner_text()) == "\u2713 Program כאן"
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".ss-where[data-found='1']")
