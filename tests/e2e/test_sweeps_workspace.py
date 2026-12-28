"""Sweeps as one study (plan §4.7): the walkthroughs - results first, runs first, the demo on one screen.
Each waits on state (`window.__svSweeps`, `window.__svStudy`, data-* attributes), never on a sleep."""
import json
import os

import re

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import limit, optimize  # noqa: E402
from columns_ui import new_column  # noqa: E402
from test_features import env, goto_folder, pg, open_example  # noqa: E402,F401
from test_sweeps_flow import _checked, _panel, menu_item  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EXAMPLES = os.path.join(ROOT, "examples", "sweeps")


def _idle(pg):
    pg.wait_for_function("window.__svSweeps && window.__svSweeps.idle()")


def _study(pg, expr):
    """A value of the study file being edited (Set up)."""
    return pg.evaluate(f"(() => {{ const s = window.__svStudy.state().study; return {expr}; }})()")


def _to_sweeps(pg):
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_selector(".sw-welcome, .sw-study-wrap")
    while pg.locator(".sw-pills .sw-tbl-pill").count():                     # every table closed: the welcome page
        n = pg.locator(".sw-pills .sw-tbl-pill").count()
        pg.locator(".sw-pills .sw-tbl-pill .x").first.click()
        pg.wait_for_function(f"document.querySelectorAll('.sw-pills .sw-tbl-pill').length === {n - 1}")


def _flow(pg, step):
    """One of the steps (PLAN 2026-11-16 §7a; SM-E17: the goal is in columns): data, columns, results, next."""
    pg.locator(f".sw-step-btn[data-flow={step}]").click()
    pg.wait_for_selector(f".sw-flow[data-flow={step}]")
    if step == "next":
        pg.wait_for_selector(".sw-run")
        _folds(pg)


def _tab(pg, name):
    """SWP-1: a tab above the runs - next, sent, rounds or map - pressed."""
    pg.locator(f".sw-run .nr-tabbar [data-tab={name}]").click()
    pg.wait_for_selector(f".sw-run .nr-tabbar [data-tab={name}][aria-selected=true]")


def _more(pg, line):
    """A thing of the Run screen by its English words (or a pattern), where it is now: *Advanced* beside *Try one*, the tabs
    above the runs, the table's own buttons - and *More* with what is left in it."""
    said = getattr(line, "pattern", line)
    if said.startswith("Advanced"):
        if pg.locator(".sw-run .rn-adv-btn[aria-expanded=false]").count():
            pg.locator(".sw-run .rn-adv-btn").click()
        pg.wait_for_selector(".sw-run .rn-adv")
        return
    tab = {"Rounds so far": "rounds", "Map and suggested": "map", "The runs of round": "sent"}
    for words, name in tab.items():
        if said.startswith(words):
            _tab(pg, name)
            return
    if said.startswith("Show each run"):
        if pg.locator(".sw-run .rt-each[aria-pressed=false]").count() or not pg.locator(".sw-run .rt-each").count():
            pg.locator(".sw-run .rt-each").click()
        return
    if said.startswith("Add a run"):
        pg.locator(".sw-run .rt-add").click()
        return
    pg.locator(".sw-run .rm-more").click()
    menu_item(pg, line)
    pg.wait_for_selector(".menu.ctx", state="detached")


def _run_tab(pg, name):
    """What is under the answer: the runs, the rounds so far or the map (the tabs above the runs)."""
    if pg.locator(f".nr-tabs[data-tab={name}]").count():
        return
    if name == "runs":
        pg.locator(".sw-run .nr-tabbar :is([data-tab=sent], [data-tab=next])").first.click()
    else:
        _tab(pg, name)
    pg.wait_for_selector(f".nr-tabs[data-tab={name}]")


def _folds(pg):
    """The Run screen with all of it open - the command and the results' folder with their *Edit* and *Change*, Advanced and
    the stop conditions of the plan line: the tests click what these hold. A user opens them by their names."""
    if pg.locator(".sw-run .rn-fold[aria-expanded=false]").count():
        pg.locator(".sw-run .rn-fold").click()
    if pg.locator(".sw-run .rn-adv-btn").count():                            # (the demo and a table alone have none)
        _more(pg, "Advanced")
    for b in (".rn-edit", ".rn-results-edit"):
        if pg.locator(f".sw-run {b}[aria-expanded=false]").count():
            pg.locator(f".sw-run {b}").click()
    pg.evaluate("document.querySelectorAll('.sw-run .lp-stop-when').forEach(d => { d.open = true })")


def _each_run(pg):
    """The table with a row per run (else a row per set, its scenarios together)."""
    _more(pg, "Show each run")
    pg.wait_for_selector(".rt-table .rt-runs")


def _new_study(pg):
    _to_sweeps(pg)
    pg.evaluate("window.__svSweeps.show('')")
    pg.wait_for_selector(".sw-welcome")
    pg.locator(".topbar .file-menu-btn").click()                               # FR6: New study… is in File ▾ (and Ctrl+K)
    pg.locator(".menu.ctx button", has_text="New study").click()
    pg.wait_for_selector(".sw-welcome[data-part=new]")                        # EV0a: the welcome, with a Back


def _plan_col(pg, name, text, role="param"):
    """EV0c: a column added in Columns (a study run from the app) - its role, its values to run as typed."""
    new_column(pg, name)
    row = f".pl-cols tr[data-col='{name}']"
    pg.wait_for_selector(row)
    if role != "param":
        pg.locator(f"{row} select[aria-label='Role of {name}']").select_option(role)
        pg.wait_for_selector(f"{row}[data-role={role}]")
    _field(pg, f"{row} .pl-text", text)
    pg.wait_for_function(f"document.querySelector({json.dumps(row + ' .pl-text')}).value === {json.dumps(text)}")
    if role == "param" and pg.locator(f"{row} [data-kind=param]").count():       # D5: several values - its kind is asked
        pg.locator(f"{row} [data-kind=param]").click()
        pg.wait_for_selector(f"{row} [data-ask=kind]", state="detached")


def _field(pg, sel, value):
    loc = pg.locator(sel).first
    loc.fill(value)
    loc.press("Enter")


def _command(pg, whole):
    """RN-2: the whole command typed - the program goes to its card (cleared first), the rest stays in the command's."""
    _folds(pg)
    if pg.locator(".sw-run .su-program").input_value():
        _field(pg, ".sw-run .su-program", "")
        pg.wait_for_function("document.querySelector('.sw-run .su-program').value === ''")
    _field(pg, ".sw-run .su-command", whole)
    pg.wait_for_function("(window.__svStudy.state().study.launcher?.submit ?? []).length > 0")
    _folds(pg)                                                               # once given, it closes to the real line


def _next_round(pg, view="next"):
    """RN-2: the table of This round - the round about to be sent, or the last one sent."""
    _run_tab(pg, "runs")
    if pg.locator(f".sw-run .nr-tabbar [data-tab={view}]").count():
        _tab(pg, view)
    pg.wait_for_selector(f".rt[data-view={view}]")


def test_results_first_opens_the_results_and_fills_set_up(pg):
    """1-2: New study -> I have results -> the table -> its results at once; Set up holds the parameters with their
    ranges and the three scenario columns, filled from the table."""
    _new_study(pg)
    pg.locator(".sw-open-any").click()
    goto_folder(pg, EXAMPLES)
    pg.locator(".dialog .dialog-body .fs-row", has_text="drone_tuning.csv").first.click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-study-wrap")
    _idle(pg)
    pg.wait_for_function("window.__svStudy.state().study && window.__svStudy.state().guess")
    assert _study(pg, "s.tables[0].paths[0]").endswith("drone_tuning.csv")
    assert _study(pg, "Object.keys(s.search.params)") == ["kp_roll", "ki_roll", "filter_hz"]
    _flow(pg, "data")                                                           # the navigator: in Data only (§7a)
    assert pg.locator(".sw-nav-done").inner_text().endswith("/3")
    pg.locator(".sw-nav [data-nav=setup]").click()                              # EV0b: the definition is the Columns step
    pg.wait_for_selector(".sw-flow[data-flow=columns] [data-part=setup]")
    assert pg.locator(".pl-cols tr[data-role=param]").count() == 3               # EV0c: the columns grid
    assert [pg.locator(".pl-cols tr[data-role=hold]").nth(i).get_attribute("data-col") for i in range(3)] == \
        ["scenario_wind_mps", "scenario_payload_kg", "scenario_gusts"]
    lo, hi = (float(x) for x in pg.locator(".pl-cols tr[data-col=kp_roll] .pl-text").input_value().split(":"))
    assert 0 < lo < hi                                                          # the range seen in the table
    assert _study(pg, "s.launcher.submit.length") == 0                          # no command: still the table's own file
    _flow(pg, "results")
    _flow(pg, "columns")                                                        # the table's own Columns now
    pg.wait_for_selector(".sw-flow[data-flow=columns] .sw-roles")
    _flow(pg, "data")
    pg.locator(".sw-tbl-pill", has_text="drone_tuning.csv").click()
    pg.wait_for_selector(".sw-flow[data-flow=data] .sw-pickbar")                 # its data


def test_start_from_nothing_types_the_set_up(pg):
    """4 / SF1: New study -> Start from nothing = Send runs: two parameters with ranges, one scenario column, the
    command - each written into the study file; round 1 is ready without an output or a goal (those come from the
    results); Undo takes the last one back."""
    _new_study(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector("[data-part=setup]")
    assert set(pg.get_attribute("[data-part=setup]", "data-missing").split()) == {"params", "command"}
    assert pg.locator(".su-send-btn, .su-command, .su-goal").count() == 0         # Columns: what the runs are, nothing else
    _flow(pg, "next")                                                           # §7a: running is the Next runs step's
    assert pg.locator(".sw-run .su-send-btn").is_disabled()                       # EV0c: round 1 is sent from here
    assert set(pg.get_attribute(".sw-run .rc-next", "data-missing").split()) == {"params", "command"}
    assert "cannot run yet" in pg.locator(".sw-run .rc-next").inner_text()
    assert pg.locator(".sw-run .rc-next .rc-goal[data-goal='0']").count() == 1           # the loop asks for its goal here
    pg.locator(".rc-setup").click()                                              # Send runs: back in Columns (EV0b)
    pg.wait_for_selector("[data-part=setup]")
    for name, text in (("a", "0:0.1:2"), ("b", "1:0.5:3")):                  # EV0c: the envelope typed per column
        _plan_col(pg, name, text)
        pg.wait_for_function(f"(window.__svStudy.state().study.search.params[{json.dumps(name)}] || {{}}).text === {json.dumps(text)}")
    assert _study(pg, "s.search.params.a") == {"min": 0, "max": 2, "step": 0.1, "log": False, "text": "0:0.1:2"}
    assert pg.locator(".pl-cols tr[data-col=a] .pl-count").inner_text() == "21"
    _plan_col(pg, "wind", "0, 5", role="hold")
    pg.wait_for_function("document.querySelector('[data-part=setup]').dataset.missing === 'command'")
    assert pg.locator(".sw-step-btn[data-flow=columns]").inner_text().split() == ["1", "Columns", "and", "goal"]      # T: a step is its number and name
    assert _study(pg, "s.start") == {"grid": {"a": 4, "b": 4}, "scenarios": {"T1": {"wind": [0, 5]}}}
    assert _study(pg, "s.tables[0].objective") == {"expr": "", "sense": "min"}
    _flow(pg, "next")
    _command(pg, "python sim.py {{params_file}}")                                 # how to run: Next runs' cards
    pg.wait_for_function("document.querySelector('.sw-run .rc-next').dataset.missing === ''")       # round 1 is ready
    pg.wait_for_selector(".sw-run .rc-math[data-sets='16'][data-runs='32']:has-text('16 of 105 combinations')")   # (how many of all: once they are counted)
    assert pg.locator(".sw-run .su-send-btn").is_enabled()
    assert _study(pg, "s.launcher.submit") == ["python", "sim.py", "{{params_file}}"]
    pg.locator(".lp-run-mode").select_option("converge")
    assert pg.locator(".lp-run").is_disabled()                                   # no goal: no loop (round 1 alone runs)
    pg.evaluate("document.activeElement?.blur()")
    pg.keyboard.press("Control+z")                                              # the choice is the study's: one Undo takes it back
    pg.wait_for_function("!window.__svStudy.state().study.next?.run")
    pg.keyboard.press("Control+z")                                              # the one Undo: the command goes
    pg.wait_for_function("window.__svStudy.state().study.launcher.submit.length === 0")
    assert pg.get_attribute(".sw-run .rc-next", "data-missing") == "command"


def test_navigator_lists_the_tables_and_opens_one(pg):
    """C7 / EV0f: the demo after a round - the navigator lists the study's tables (one per system, its rounds counted,
    not a row per round); a click opens the system's one table, every round in it with a `round` column (never a
    parameter or an output); Set up is a click away."""
    open_example(pg, "smartSweepDemo")                  # EX: Help ▸ Examples ▸ a smart sweep on your PC
    pg.wait_for_selector(".dm-strip")
    if pg.locator(".dm-reset").is_enabled():                     # a demo left by an earlier run: start again
        pg.locator(".dm-reset").click()
        pg.locator(".dialog-foot .btn.primary").click()
        pg.wait_for_function("document.querySelector('.dm-strip').dataset.round === '0'")
    pg.locator(".dm-next").click()
    pg.wait_for_function("document.querySelector('.dm-chart').dataset.points === '1' && "
                         "document.querySelector('[data-shot=demo]').dataset.settled === '1'", timeout=120000)
    _flow(pg, "data")                                                           # the demo opens on Next runs; its tables in Data
    pg.wait_for_function("document.querySelectorAll('.sw-nav [data-nav=file-table] .sw-nav-rounds[data-rounds=\"1\"]').length >= 2", timeout=30000)
    assert pg.locator(".sw-nav [data-nav=round]").count() == 0
    pg.locator(".sw-nav [data-nav=file-table]").first.click()
    pg.wait_for_selector(".sw-flow[data-flow=data] .sw-pickbar")
    _idle(pg)
    pg.wait_for_selector(".sw-nav [data-nav=table].on")
    w = pg.evaluate("document.querySelector('.sw-nav').getBoundingClientRect().width")
    pg.locator(".sw-ws > .resizer").focus()
    pg.keyboard.press("Shift+ArrowRight")                                        # the side's column: wider
    pg.wait_for_function(f"document.querySelector('.sw-nav').getBoundingClientRect().width > {w + 30}")
    assert pg.evaluate("window.__svSweeps.doc().path").replace("\\", "/").endswith("next/collected_A.csv")
    roles = {c["name"]: c["role"] for c in pg.evaluate("window.__svSweeps.doc().columns")}
    assert roles["round"] in ("id", "ignore") and roles["run_id"] in ("id", "ignore")
    pg.locator(".sw-nav [data-nav=setup]").click()
    pg.wait_for_selector("[data-part=setup]")


def test_one_flow_the_tables_in_data_running_in_next_runs(pg):
    """PLAN 2026-11-16 §7a / EV0b: one stepper for every path - a study with no data yet opens every step: Columns holds
    its definition, Goal its goal, Data and Results say what comes next; the tables in Data, their column resizable;
    running only in Next runs (no Run column beside the rest)."""
    _new_study(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector(".sw-flow[data-flow=columns] [data-part=setup]")        # the definition is the Columns step
    assert pg.locator(".sw-run").count() == 0
    assert pg.locator(".sw-flow[data-flow=columns] .su-command").count() == 0    # EV0c: how to run is Next runs'
    for s in ("data", "columns", "results", "next"):                     # every step open before any data
        assert pg.locator(f".sw-step-btn[data-flow={s}]").is_enabled()
    assert "no runs yet" in pg.locator("footer.status").inner_text()
    _flow(pg, "data")
    pg.wait_for_selector(".sw-flow[data-flow=data] .sw-no-runs[data-empty=data]")
    assert pg.locator(".sw-flow[data-flow=data] .sw-nav").count() == 0            # nothing to group yet: the whole width
    assert pg.locator(".sw-no-runs .sw-nav-add").count() == 1                     # its first table, from a file
    _flow(pg, "columns")
    pg.wait_for_selector(".bg-begin")                                            # SWP-1: no column yet: how to begin, no empty table
    assert pg.locator(".pl-cols, .pg-now").count() == 0                          # ... and no word of a goal before there is a result
    _flow(pg, "results")
    pg.wait_for_selector(".sw-no-runs[data-empty=results]")
    pg.locator(".sw-no-runs .sw-to-columns").click()
    pg.wait_for_selector(".sw-flow[data-flow=columns] [data-part=setup]")
    _flow(pg, "next")
    pg.wait_for_selector(".sw-run .rc-next")
    assert pg.locator(".sw-nav").count() == 0
    assert pg.locator(".sw-run .rc-how .su-command").count() == 1                 # EV0c: Run settings, in Next runs
    assert pg.locator(".sw-run .rc-next .rc-goal").count() == 1                            # the loop's goal asked for here
    _run_tab(pg, "map")
    pg.wait_for_selector(".nx-round1")


def test_goal_before_any_run(pg):
    """EV0d: the Goal step of a study with no runs is the goal table - a limit per column and what to optimise, kept
    in the study's first table (constraints, objective); Next runs only points to it while there is none; Undo."""
    _new_study(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector("[data-part=setup]")
    _plan_col(pg, "k", "1:1:3")
    new_column(pg, "err")
    pg.locator(".pl-cols tr[data-col='err'] select[aria-label='Role of err']").select_option("output")
    pg.wait_for_selector(".pl-cols tr[data-col='err'][data-role=output]")
    _flow(pg, "next")
    pg.wait_for_selector(".sw-run .rc-next .rc-goal[data-goal='0'] .rc-to-goal")
    pg.locator(".rc-to-goal").click()                                            # the pointer: to the Goal step
    pg.wait_for_selector(".sw-flow[data-flow=columns] .pg-now[data-goal='0']")
    assert pg.locator(".pl-cols tr[data-col='k'] .pl-text").input_value() == "1:1:3"        # an input: its envelope
    assert pg.locator(".pl-cols tr[data-col='err'] .pl-envelope").inner_text() == "written by each run"
    limit(pg, "err", "<=", 0.5)
    pg.wait_for_function("window.__svStudy.state().study.tables[0].constraints.join() === 'err <= 0.5'")
    optimize(pg, "err", "min")
    pg.wait_for_selector(".pg-now[data-goal='1']")
    assert _study(pg, "s.tables[0].objective") == {"expr": "err", "sense": "min"}
    _flow(pg, "next")
    pg.wait_for_selector(".sw-run .rc-next")
    assert pg.locator(".rc-goal").count() == 0                                     # a goal: nothing to point to
    pg.keyboard.press("Control+z")                                               # one Undo: the objective back out
    pg.wait_for_function("!window.__svStudy.state().study.tables[0].objective?.expr")
    assert _study(pg, "s.tables[0].constraints") == ["err <= 0.5"]
    assert pg.locator(".rc-goal").count() == 0                                     # SR5: a limit alone is a goal


def test_one_open_menu_and_each_command_once(pg):
    """C10: one Open ▾ (New study, a table, a folder, a saved study of either kind) - no second submenu; the palette
    lists each Sweeps command once; a study file's Save / Undo are the area bar's (the panel has none of its own)."""
    _to_sweeps(pg)
    pg.locator(".topbar .file-menu-btn").click()                                 # CC2: Open ▾ is the top row's File ▾
    items = [x.strip() for x in pg.locator(".menu button").all_inner_texts() if x.strip()]
    assert items == ["New study…", "Open a table", "Open a folder of tables", "From a folder of recordings…", "Open a saved study"]
    assert pg.locator(".menu .sub, .menu [aria-haspopup]").count() == 0             # nothing open yet: no Clear ▸
    pg.keyboard.press("Escape")
    pg.evaluate("p => window.__svRequestStudy(p)", os.path.join(ROOT, "examples", "drones", "drones.svstudy.json"))
    pg.wait_for_selector("[data-shot='study'][data-settled='1']", timeout=60000)
    assert pg.locator(".cp-head button").count() == 0                           # no Undo / Redo / Save / × of its own
    assert pg.locator(".topbar .area-tools [aria-label='Undo']").count() == 1
    assert "3 tables" in pg.locator("footer.status").inner_text()                 # the study's name is the top row's, each fact once
    pg.locator(".topbar .file-menu-btn").click()                                 # COH-5: one Report…, into the report document
    assert pg.locator(".menu button", has_text="Report…").count() == 1
    assert pg.locator(".menu button", has_text="Report of the study").count() == 0
    pg.keyboard.press("Escape")
    pg.keyboard.press("Control+k")
    pg.wait_for_selector(".palette-input")
    ids = pg.evaluate("[...document.querySelectorAll('[role=option][data-cmd]')].map((e) => e.dataset.cmd).filter((x) => /^(sw|cp)-/.test(x))")
    assert len(ids) == len(set(ids))                                             # each command once
    assert {"sw-new-study", "sw-open-table", "sw-open-folder", "sw-open-study", "sw-save-study", "sw-close-study"} <= set(ids)
    assert not [x for x in ids if x.startswith("cp-")]                          # no second New / Open for a study file
    pg.keyboard.press("Escape")


def test_a_study_round_reads_as_its_table_and_its_goal_undoes(pg):
    """C11 (walkthrough 6, the table's part): the demo after a round - Drone B's Round 1 opens in the four steps with
    the study table's roles (Kp / Ki / Kd parameters, mass / wind scenarios, outputs) and goal (minimise settling time);
    a limit changes its answer; Ctrl+Z takes it back; the Run column never left the screen."""
    from test_sweeps_flow import _condition, _holding, _step
    open_example(pg, "smartSweepDemo")                  # EX: Help ▸ Examples ▸ a smart sweep on your PC
    pg.wait_for_selector(".dm-strip")
    if pg.locator(".dm-reset").is_enabled():
        pg.locator(".dm-reset").click()
        pg.locator(".dialog-foot .btn.primary").click()
        pg.wait_for_function("document.querySelector('.dm-strip').dataset.round === '0'")
    pg.locator(".dm-next").click()
    pg.wait_for_function("document.querySelector('.dm-chart').dataset.points === '1' && "
                         "document.querySelector('[data-shot=demo]').dataset.settled === '1'", timeout=120000)
    _flow(pg, "data")
    pg.wait_for_function("document.querySelectorAll('.sw-nav [data-nav=file-table]').length === 3", timeout=30000)
    pg.locator(".sw-nav [data-nav=file-table]").nth(1).click()                   # A, B, C: Drone B
    pg.wait_for_selector(".sw-flow[data-flow=data] .sw-pickbar")
    pg.wait_for_function("window.__svSweeps.doc() && window.__svSweeps.doc().columns.some((c) => c.name === 'Kp' && c.role === 'param')")
    _idle(pg)
    roles = {c["name"]: c["role"] for c in pg.evaluate("window.__svSweeps.doc().columns")}
    assert [roles[k] for k in ("Kp", "Ki", "Kd")] == ["param"] * 3
    assert roles["mass"] == roles["wind"] == "hold" and roles["overshoot"] == "output"
    q = pg.evaluate("window.__svSweeps.doc().question")
    assert q["goals"][q["active"]]["optimize"][0]["column"] == "settling_time"
    _step(pg, "goals")
    before = _holding(pg)
    _condition(pg, "energy", "<=", 0.001)                                         # nothing uses that little
    _idle(pg)
    assert _holding(pg) < before or before == 0
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"(() => {{ const ng = document.querySelector('.sw-answer .sw-no-goal'), n = document.querySelector('.sw-answer-n'); "
                         f"return ng ? +ng.dataset.n === {before} : !!n && parseInt(n.innerText.replace(/,/g, '')) === {before}; }})()")
    _flow(pg, "next")                                                           # the demo's loop, beside this table's proposal
    pg.wait_for_selector(".sw-run .dm-next")


def test_old_files_open(pg):
    """C11: files saved by 1.27 open - a table's .svsweep (its question) and a study file (its tables)."""
    import shutil
    old = os.path.join(ROOT, "tests", "fixtures", "sweeps", "v1_27")
    work = os.path.join(pg.env["out"], "v1_27")
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, "examples", "drones"), work)
    shutil.copy(os.path.join(old, "fixture.svstudy.json"), work)
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", os.path.join(work, "fixture.svstudy.json"))
    pg.wait_for_function("window.__svStudy.state().study && window.__svStudy.state().study.tables.length >= 1")
    assert pg.locator(".sw-steps").count() == 1


def test_results_first_next_runs_saved_and_reopened(pg):
    """3 (walkthrough 1-3): I have results -> the example's question typed in Goals -> 12 of 45 sets hold; the Results' Next runs
    -> Near the best -> Export (a CSV, as before); Study ▾ Save -> a .svsweep; closed and opened again: the same step."""
    from test_features import save_as
    from test_sweeps_flow import _bar_menu, _holding, _step, _tab, _the_goal
    _new_study(pg)
    pg.locator(".sw-open-any").click()
    goto_folder(pg, EXAMPLES)
    pg.locator(".dialog .dialog-body .fs-row", has_text="drone_tuning.csv").first.click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-study-wrap")
    _idle(pg)
    _the_goal(pg)                                                                # roll error, overshoot; the least energy
    _step(pg, "results")
    _idle(pg)
    assert _holding(pg) == 12
    assert "12 of 45" in pg.locator(".sw-answer").inner_text()
    _tab(pg, "next")
    pg.wait_for_function("window.__svSweeps.doc().view.center === 'next'")       # kept with the table: it opens there again
    _run_tab(pg, "map")                      # RN-2: the suggested sets beside their maps
    side = pg.locator(".sw-next-side")
    for k in side.locator(".sw-kind").all():                                     # only Near the best
        box = k.locator("input")
        if ("Near the best" in k.inner_text()) != box.is_checked():
            box.click()
    side.locator(".btn", has_text="Suggest").click()
    pg.wait_for_selector(".sw-next .sw-table tbody tr")
    n = pg.locator(".sw-next .sw-table tbody tr").count()
    pg.locator(".sw-next-main .btn", has_text="Export the next runs").click()
    pg.locator(".menu.ctx button", has_text="The run list").hover()
    pg.locator(".menu.ctx button", has_text="CSV").click()
    save_as(pg, "near_best.csv")
    pg.wait_for_selector(".toast:has-text('near_best.csv')")
    rows = open(os.path.join(pg.env["out"], "near_best.csv"), encoding="utf-8").read().strip().splitlines()
    assert len(rows) > n and {"kp_roll", "ki_roll", "filter_hz"} <= set(rows[0].split(","))
    _bar_menu(pg, "Study", "Save the study")
    save_as(pg, "walkthrough.svsweep")                                           # one table, a guessed Set up: its own file
    pg.wait_for_selector(".toast:has-text('Saved')")
    _idle(pg)
    pg.locator(".sw-pills .sw-tbl-pill.on .x").click()
    pg.wait_for_function("document.querySelectorAll('.sw-pills .sw-tbl-pill').length === 0")
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .fs-row", has_text="walkthrough.svsweep").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-study-wrap .sw-steps")
    _idle(pg)
    pg.wait_for_selector(".sw-flow[data-flow=next]")                             # the same place: Next runs
    _step(pg, "results")
    assert _holding(pg) == 12


SIM = '''# a test program: one run = one parameters file in (JSON), one CSV row out where the study reads it
import csv, json, os, sys
p = json.load(open(sys.argv[1], encoding="utf-8"))
err = (p["a"] - 1.2) ** 2 + (p["b"] - 2.1) ** 2 + 0.05 * p["wind"]
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
with open(p["out"], "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["run_id", "a", "b", "wind", "err"])
    w.writerow([p["run_id"], p["a"], p["b"], p["wind"], err])
'''


def test_runs_first_round_one_then_round_two(pg):
    """5 / SF1 (walkthrough 4-5): Start from nothing with a test program -> Send round 1 saves the study (.svstudy.json)
    and runs it -> its table opens, in Results, the roles from Send runs (what varies = param, the scenario
    = hold, the rest = output); the goal said in its Goal step reaches the study; Next round in Next runs -> Round 2
    listed, marked new. Clear ▾ > Everything then closes the study too, and its Undo opens it again."""
    import sys
    work = os.path.join(pg.env["out"], "runs_first")
    os.makedirs(work, exist_ok=True)
    with open(os.path.join(work, "sim.py"), "w", encoding="utf-8") as f:
        f.write(SIM)
    from test_features import save_as, menu_item
    from test_sweeps_flow import _optimize
    _new_study(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_selector("[data-part=setup]")
    for name, text in (("a", "0:0.5:2"), ("b", "1:0.5:3")):
        _plan_col(pg, name, text)
    _plan_col(pg, "wind", "0, 5", role="hold")
    _flow(pg, "next")                                                           # EV0c: how to run and round 1: Next runs
    _command(pg, f"{sys.executable} {{{{study_dir}}}}/sim.py {{{{params_file}}}}")
    pg.wait_for_function("document.querySelector('.sw-run .rc-next').dataset.missing === ''")
    pg.locator(".sw-run .su-send-btn").click()                                           # unsaved: Save as first
    save_as(pg, "runs_first.svstudy.json", work)
    # every round ends in Results by itself; with no goal yet, that is its main button
    pg.wait_for_selector(".sw-flow[data-flow=results] .sw-main-act:has-text('Set the goal')", timeout=120000)
    pg.wait_for_function("window.__svSweeps.doc() && window.__svSweeps.doc().columns.some((c) => c.name === 'a' && c.role === 'param')")
    _idle(pg)
    roles = {c["name"]: c["role"] for c in pg.evaluate("window.__svSweeps.doc().columns")}
    assert roles["b"] == "param" and roles["wind"] == "hold" and roles["err"] == "output" and roles["run_id"] == "id"
    pg.wait_for_function("document.querySelector('footer.status').innerText.includes('columns')")
    _flow(pg, "data")
    _checked(pg)
    pg.wait_for_selector(".ck-line:has-text('tried')")           # the table shown, its round counted
    assert _study(pg, "s.tables[0].objective.expr") == ""
    _flow(pg, "next")
    assert pg.locator(".sw-run .rc-next .rc-goal[data-goal='0'] .rc-to-goal").count() == 1   # the loop asks for its goal, first
    assert pg.locator(".sw-run .lp-next").is_disabled()
    pg.locator(".rc-to-goal").click()                                            # the table's Goal step
    pg.wait_for_selector(".sw-flow[data-flow=columns]")
    _optimize(pg, "err", "min")
    pg.wait_for_function("window.__svStudy.state().study.tables[0].objective.expr === 'err'")
    _flow(pg, "next")
    pg.locator(".sw-run .lp-next").click()
    pg.wait_for_selector(".sw-flow[data-flow=results] .rv-body:not([data-state=wait])", timeout=120000)      # in Results by itself
    _flow(pg, "data")
    pg.wait_for_function("document.querySelectorAll('.tp-chip').length === 2", timeout=120000)   # one table, two rounds
    # EV0f: the Rounds tab opens a round's runs - the one table, filtered by Round
    _flow(pg, "next")
    _run_tab(pg, "rounds")
    pg.locator(".nr-tabs .lp-rounds tr[data-round='1'] .nr-open").click()
    pg.wait_for_selector(".sw-flow[data-flow=data] .tp-strip", timeout=30000)   # looking only: what is computed stays both rounds
    pg.wait_for_function("document.querySelectorAll('.tp-chip[data-counted=\"1\"]').length === 2", timeout=30000)
    assert not pg.evaluate("window.__svSweeps.doc().question.rowFilter")
    # SF1: Clear ▾ > Everything closes the study as well (asked first); the notice's Undo opens it all again
    pg.locator(".topbar .file-menu-btn").click()                                   # CC2: File ▾ → Clear ▸
    pg.locator(".menu.ctx button", has_text="Clear").first.hover()
    menu_item(pg, "Everything")
    pg.locator(".dialog-foot .btn").last.click()
    pg.wait_for_selector(".sw-welcome")
    assert not pg.evaluate("window.__svStudy.state().open")
    pg.locator(".toast button:has-text('Undo')").click()
    pg.wait_for_function("window.__svStudy.state().open && window.__svStudy.state().path.endsWith('runs_first.svstudy.json')")
    pg.wait_for_function("!!window.__svSweeps.doc()")                           # the tables too


def test_a_table_goal_edited_in_the_area_reaches_the_study(pg):
    """6 (walkthrough 6, Together's half): a study of three drones; Drone B's file opened from the navigator in the
    four steps; a limit set in its Goal step is the study file's table B's constraint and Together's ranking follows;
    the one Ctrl+Z takes both back - the study table in its own words again."""
    from test_sweeps_flow import _condition, _step
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", os.path.join(ROOT, "examples", "drones", "drones.svstudy.json"))
    pg.wait_for_selector("[data-shot='study'][data-settled='1']", timeout=60000)
    pg.wait_for_function("window.__svStudy.state().result && !window.__svStudy.state().busy")
    before = _study(pg, "s.tables.find((t) => t.id === 'B').constraints")
    feasible = pg.evaluate("window.__svStudy.state().result.counts.feasible")
    assert feasible > 0
    _flow(pg, "data")
    pg.wait_for_selector(".sw-nav [data-nav=file-table]:has-text('Drone B')")
    pg.locator(".sw-nav [data-nav=file-table]", has_text="Drone B").click()
    pg.wait_for_function("window.__svSweeps.doc() && window.__svSweeps.doc().columns.some((c) => c.name === 'energy' && c.role === 'output')")
    _idle(pg)
    assert _study(pg, "s.tables.find((t) => t.id === 'B').constraints") == before   # opening is no edit
    _step(pg, "goals")
    _condition(pg, "energy", "<=", 0.001)                                         # nothing uses that little
    _idle(pg)
    pg.wait_for_function("window.__svStudy.state().study.tables.find((t) => t.id === 'B').constraints.some((c) => c.includes('energy'))")
    pg.wait_for_function("window.__svStudy.state().result && !window.__svStudy.state().busy && "
                         f"window.__svStudy.state().result.counts.feasible < {feasible}")   # Together follows
    pg.keyboard.press("Control+z")                                                 # one step: the table and the study
    pg.wait_for_function(f"JSON.stringify(window.__svStudy.state().study.tables.find((t) => t.id === 'B').constraints) === {json.dumps(json.dumps(before, separators=(',', ':')))}")
    pg.wait_for_function(f"window.__svStudy.state().result && !window.__svStudy.state().busy && window.__svStudy.state().result.counts.feasible === {feasible}")
    _flow(pg, "results")                                                         # the systems together: a tab of Results
    _panel(pg, "The systems together")
    pg.wait_for_selector("[data-shot='study']")


def test_three_equal_starts_each_one_click(pg, tmp_path):
    """EV0a: the welcome's three columns - Continue, I have results, Run from the app - each one click, one Examples ▾ in
    the last two; *Open a file or a folder…* tells a folder of statistics files (a table) from a folder of recordings."""
    _to_sweeps(pg)
    pg.evaluate("window.__svSweeps.show('')")
    pg.wait_for_selector(".sw-welcome .sw-start")
    boxes = pg.eval_on_selector_all(".sw-welcome .sw-start", "els => els.map((e) => Math.round(e.getBoundingClientRect().height))")
    assert len(boxes) == 3 and len(set(boxes)) == 1, boxes                                    # three equal buttons
    pg.locator(".sw-examples").click()                 # the examples arrive with the list of examples
    for label in ("Try an example", "two sweeps, merged", "three drones", "ten flights"):
        pg.wait_for_selector(f".menu.ctx button:has-text('{label}')")
    pg.keyboard.press("Escape")
    pg.locator(".sw-cases-open").click()            # SX8: one place for every example of running
    pg.wait_for_selector(".sw-cases .sw-case-more:has-text('Watch it converge')")
    pg.locator(".sw-cases-open").click()
    pg.locator(".sw-way[data-start=continue] .sw-start").click()                 # one click: the saved study's dialog
    pg.wait_for_selector(".dialog .crumbs"); pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog", state="detached")
    runs = tmp_path / "round_1"
    runs.mkdir()
    for i in range(4):
        (runs / f"statistics_{i + 1}.csv").write_bytes(f"Kp,wind,overshoot\n{i + 1},5,{2.5 * i}\n".encode())
    pg.locator(".sw-open-any").click()                                          # a folder with a file per run: one table
    goto_folder(pg, str(runs))
    pg.locator(".dialog-foot .fs-this-folder").click()
    pg.wait_for_function("window.__svSweeps.doc() && window.__svSweeps.doc().path.endsWith('round_1')")
    pg.evaluate("window.__svSweeps.show('')")
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="New study").click()
    pg.wait_for_selector(".sw-welcome[data-part=new] .ns-back")
    pg.locator(".sw-start-nothing").click()                                      # one click: the definition, empty
    pg.wait_for_selector(".bg-begin")


def test_a_study_with_tables_does_not_need_a_table(pg):
    """FR6: steps 2 and 3 of a study with tables (none open) do not read "needs a table"; the status line counts
    its tables in good grammar."""
    pg.evaluate("p => window.__svRequestStudy(p)", os.path.join(ROOT, "examples", "drones", "drones.svstudy.json"))
    pg.wait_for_selector(".sw-steps .sw-step-btn[data-flow='columns']", timeout=60000)
    pg.wait_for_function("document.querySelector('footer.status').innerText.includes('3 tables')")
    steps = pg.locator(".sw-steps").inner_text()
    assert "needs a table" not in steps, steps
    status = pg.locator("footer.status").inner_text()
    assert not re.search(r"\b1 tables\b", status), status
    assert "3 tables" in status, status
