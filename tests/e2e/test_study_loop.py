"""Owner (2026-11-13): the loop from inside the app - the demo explains itself (its real input / output) and can be
copied to a folder; the copy opens as an ordinary study whose Run the loop proposes, runs the program, reads the
results from the folder and ranks them."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, open_example  # noqa: E402,F401
from test_sweeps_flow import _panel  # noqa: E402
from test_sweeps_workspace import _flow, _folds, _next_round, _run_tab  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEMO = os.path.join(ROOT, "examples", "smart_sweep_demo", "demo.svstudy.json")


# the first round is in (asked of the state, not of Run's own part: by then the page may have gone to Results by itself)
ONE_IN = "(() => { const p = window.__svStudy.state().loopProgress; return p?.points.length === 1 && !p.running; })()"


def test_the_demo_explains_itself(pg):
    open_example(pg, "smartSweepDemo")                  # EX: Help ▸ Examples ▸ a smart sweep on your PC
    pg.wait_for_selector(".dm-strip")                                            # it opens on Next runs (§7a)
    pg.locator(".sw-step-btn[data-flow=data]").click()
    pg.locator(".sw-nav [data-nav=about]").click()                               # C9: the study's About page, in Data
    how = pg.locator(".dm-how")
    how.wait_for()
    io = how.locator(".dm-io").all_inner_texts()
    assert '"run_id": "8c068b1aed"' in io[0] and '"Kp":' in io[0]                 # the program's real input
    assert io[1].startswith("Kp,Ki,Kd,wind,overshoot")                            # and its output
    assert how.locator(".dm-copy").count() == 1
    # owner (2026-11-16): the wrapper that runs a round, and the same run by hand from the demo's folder
    assert "sweep_wrapper.py --list {{params_files}}" in io[2]
    assert "python sweep_wrapper.py --spec grid.txt" in io[3]
    how.locator(".dm-inputs").click()                                            # the inputs: the set-up
    pg.locator(".pl-cols tr[data-col='Kp'][data-role=param]").wait_for()          # EV0c: Columns holds the definition
    assert pg.locator(".pl-cols tr[data-col='wind'][data-role=hold]").count() == 1   # the demo's scenarios shown


def test_the_inputs_as_text_and_a_wrapper(pg):
    """Owner (2026-11-16): the inputs typed as 'name: values' (MATLAB-style ranges, text values); a wrapper on this PC
    runs a round; the example wrapper copied beside the study."""
    folder = os.path.join(pg.env["out"], "my_wrapper")
    r = pg.evaluate("async ([s, f]) => (await (await fetch('/api/sweeps/demo/copy', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                    "body: JSON.stringify({study_path: s, folder: f})})).json())", [DEMO, folder])
    os.remove(os.path.join(folder, "sweep_wrapper.py"))
    pg.evaluate("p => window.__svRequestStudy(p)", r["path"])
    pg.locator(".cp-main", has_text="Nothing has run yet").wait_for()
    _flow(pg, "columns")
    from test_sweeps_workspace import _field, _plan_col
    kp = pg.locator(".pl-cols tr[data-col='Kp'] .pl-text")                     # EV0c: the envelope as text, per column
    assert kp.input_value() == "0.5:0.225:5"
    _field(pg, ".pl-cols tr[data-col='Kp'] .pl-text", "1, 2, 5, 8:0.5:10")
    pg.wait_for_function("(window.__svStudy.state().study.search.params.Kp.values || []).length === 8")
    kp_saved = pg.evaluate("window.__svStudy.state().study.search.params.Kp")
    assert kp_saved["values"] == [1, 2, 5, 8, 8.5, 9, 9.5, 10] and kp_saved["text"] == "1, 2, 5, 8:0.5:10"
    assert pg.locator(".pl-cols tr[data-col='Kp'] .pl-count").inner_text() == "8"
    _field(pg, ".pl-cols tr[data-col='wind'] .pl-text", "0:5:10")
    pg.wait_for_function("document.querySelector(\".pl-cols tr[data-col='wind'] .pl-count\").innerText === '3'")
    _plan_col(pg, "mode", "calm, gusty", role="hold")
    pg.wait_for_function("JSON.stringify(Object.values(window.__svStudy.state().study.start.scenarios)[0].mode) === '[\"calm\",\"gusty\"]'")
    # how to run (SF1: Send runs' part 3): a wrapper on this PC, the example copied beside the study
    _flow(pg, "next")                          # EV0c: Run settings are Next runs'
    _folds(pg)
    pg.locator(".sw-run .su-where [data-where='wrapper']").click()
    assert pg.locator(".su-program").input_value().endswith("sweep_wrapper.py") and "--list {{params_files}}" in pg.locator(".su-command").input_value()
    pg.locator(".su-wrapper-copy").click()
    pg.wait_for_function("document.body.innerText.includes('sweep_wrapper.py is beside the study')")
    assert os.path.isfile(os.path.join(folder, "sweep_wrapper.py"))

def test_a_copy_of_the_demo_runs_the_loop(pg):
    folder = os.path.join(pg.env["out"], "my_loop")
    r = pg.evaluate("async ([s, f]) => (await (await fetch('/api/sweeps/demo/copy', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                    "body: JSON.stringify({study_path: s, folder: f})})).json())", [DEMO, folder])
    pg.evaluate("p => window.__svRequestStudy(p)", r["path"])
    pg.locator(".cp-main", has_text="Nothing has run yet").wait_for()               # after the table is read (it raced "Reading the table...")
    _flow(pg, "next")                           # §7a: the loop is Next runs
    lp = pg.locator(".lp")
    lp.wait_for(state="attached")                                                # (nothing to say yet)
    pg.wait_for_selector(".su-cmds .su-cmd")
    assert "sweep_wrapper.py --list" in pg.locator(".su-cmds .su-cmd").first.inner_text()        # the exact command shown under the table: the wrapper
    assert os.path.isfile(os.path.join(folder, "sweep_wrapper.py")) and os.path.isfile(os.path.join(folder, "grid.txt"))
    pg.locator(".lp-next").click()
    pg.wait_for_function(ONE_IN,
                         timeout=180000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)           # the first results shown at once: back to the rounds
    _flow(pg, "next")
    _run_tab(pg, "rounds")
    pg.wait_for_selector(".lp-rounds tbody tr")
    assert pg.locator(".lp-rounds tbody tr").count() == 1
    # EV0e: the round in Next runs' Rounds tab - how it was chosen; the other tabs answer too
    assert pg.locator(".nr-tabs[data-tab=rounds] .lp-rounds tr[data-round='1']").inner_text().split("\t")[1].strip() == "a few of each column's values"
    _run_tab(pg, "runs")
    pg.wait_for_selector(".nr-tabs[data-tab=runs] .rt")
    _run_tab(pg, "rounds")
    pg.wait_for_selector(".nr-tabs[data-tab=rounds] .lp-rounds")
    pg.locator(".sw-step-btn[data-flow=results]").click()
    _panel(pg, "The systems together")
    pg.wait_for_selector("[data-shot='study'][data-settled='1']", timeout=60000)
    assert pg.locator(".cp-rank tbody tr[data-rank='1']").count() == 1           # the round's results ranked
    assert os.path.isdir(os.path.join(folder, "results", "A"))                    # read from where the program wrote them


def test_round_1_takes_the_first_20_of_the_envelope(pg):
    """EV1: the envelope is a pool counted by the server - Columns' tiles say how many runs it holds; Next runs' round 1
    takes part of it (the first 20 sets here) and says how many runs that is; the round sent is exactly those."""
    import json
    folder = os.path.join(pg.env["out"], "my_pool")
    r = pg.evaluate("async ([s, f]) => (await (await fetch('/api/sweeps/demo/copy', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                    "body: JSON.stringify({study_path: s, folder: f})})).json())", [DEMO, folder])
    pg.evaluate("p => window.__svRequestStudy(p)", r["path"])
    pg.locator(".cp-main", has_text="Nothing has run yet").wait_for()
    _flow(pg, "columns")
    pg.wait_for_function("document.querySelector('.pl-in-envelope')?.innerText === '111,132'")     # 21 x 21 x 21 sets x 12 scenarios
    assert pg.locator(".pl-not-run").count() == 0                                  # nothing ran yet: said once
    _flow(pg, "next")
    tk = pg.locator(".sw-run .tk")
    tk.wait_for()
    assert tk.get_attribute("data-how") == "grid"                                  # as before: the start grid
    tk.locator(".tk-how").select_option("first")
    pg.wait_for_function("window.__svStudy.state().study.start.pick?.how === 'first'")
    pg.wait_for_selector(".rc-math[data-runs='240']")
    pg.locator(".su-send-btn").click()
    pg.wait_for_function(ONE_IN,
                         timeout=180000)
    with open(r["path"], encoding="utf-8") as f:
        saved = json.load(f)
    rnd = saved["history"][0]
    assert rnd["pick"] == {"how": "first", "n": 20} and rnd["strategy"] == "pool" and len(rnd["proposals"]) == 240
    sets = {tuple(sorted(v for k, v in p["values"].items() if k not in ("wind", "mass", "filter_hz"))) for p in rnd["proposals"]}
    assert len(sets) == 20                                                          # (a table's own names: the same sets)


def test_how_each_run_is_started(pg):
    """EV2: Run settings say how each run is started on this PC - one at a time or in parallel, a time limit, retries
    and then go on or stop the round, a work folder per run - each the study file's own key."""
    folder = os.path.join(pg.env["out"], "my_runs")
    r = pg.evaluate("async ([s, f]) => (await (await fetch('/api/sweeps/demo/copy', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                    "body: JSON.stringify({study_path: s, folder: f})})).json())", [DEMO, folder])
    pg.evaluate("p => window.__svRequestStudy(p)", r["path"])
    pg.locator(".cp-main", has_text="Nothing has run yet").wait_for()
    _flow(pg, "next")
    _folds(pg)
    pg.locator(".sw-run .su-where [data-where='pc']").click()
    from test_sweeps_workspace import _field
    L = "window.__svStudy.state().study.launcher"
    _folds(pg)
    _field(pg, ".rb-workers", "1")                                                 # one at a time: typed in the run bar
    pg.wait_for_function(f"{L}.local_workers === 1")
    _field(pg, ".su-timeout", "30")
    pg.wait_for_function(f"{L}.status.run_timeout_s === 30")
    _field(pg, ".su-retries", "2")
    pg.locator(".su-then [data-then=stop]").click()
    pg.wait_for_function(f"JSON.stringify({L}.on_fail) === JSON.stringify({{retries: 2, then: 'stop'}})")
    pg.locator(".su-workdir").check()
    pg.locator(".su-keep [data-keep=delete]").click()
    pg.wait_for_function(f"JSON.stringify({L}.workdir) === JSON.stringify({{per_run: true, keep: false}})")
    _field(pg, ".rb-workers", "3")
    pg.wait_for_function(f"{L}.local_workers === 3")


def test_the_results_folder_emptied_when_asked(pg):
    """EV3: Run settings say where the runs write - a folder and its files - and whether it is emptied before a round.
    E1: a folder with files this study did not write is never emptied, and it is said. *Ask*, in the study's own folder: one
    folder for every round holds files from before when round 2 comes - it asks, with how many; *Empty it* deletes those
    (only the pattern's files), and the round's results are read from the folder."""
    import json
    folder = os.path.join(pg.env["out"], "my_results")
    r = pg.evaluate("async ([s, f]) => (await (await fetch('/api/sweeps/demo/copy', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                    "body: JSON.stringify({study_path: s, folder: f})})).json())", [DEMO, folder])
    pg.evaluate("p => window.__svRequestStudy(p)", r["path"])
    pg.locator(".cp-main", has_text="Nothing has run yet").wait_for()
    _flow(pg, "next")
    from test_sweeps_workspace import _field
    R = "window.__svStudy.state().study.launcher.results"
    assert pg.locator(".su-clean").count() == 0                                    # the older glob: nothing to empty
    place = os.path.join(folder, "results", "A")
    os.makedirs(place, exist_ok=True)
    with open(os.path.join(place, "theirs.csv"), "w") as f:
        f.write("x\n1\n")
    _field(pg, ".su-results-dir", "results/{{table}}")
    pg.wait_for_function(f"{R}.dir === 'results/{{{{table}}}}' && {R}.pattern === '*.csv' && {R}.clean === 'ask'")
    assert pg.locator(".su-clean [data-clean=ask]").get_attribute("aria-pressed") == "true"
    pg.locator(".fo-clean-say", has_text="it was not made by this study, so it is never emptied").wait_for()
    # its files moved away: the folder is this study's from round 1 on
    os.remove(os.path.join(place, "theirs.csv"))
    pg.locator(".su-send-btn").click()
    # (by the loop itself: a round that came back is shown in Results, the Run screen is left)
    done = "(() => { const p = window.__svStudy.state().loopProgress; return p && !p.running && p.points.length === %s })()"
    pg.wait_for_function(done % 1, timeout=180000)
    for n, text in (("stale_1.csv", "x\n1\n"), ("notes.txt", "kept")):
        with open(os.path.join(place, n), "w") as f:
            f.write(text)
    # (table A's file count; the question counts every table's folder)
    before = {n for n in os.listdir(place) if n.endswith(".csv")}
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)            # it goes there by itself first
    _flow(pg, "next")
    pg.locator(".rc-run[aria-disabled=false]").click()
    dlg = pg.locator(".dialog.small", has_text="Empty before round 2?")
    dlg.wait_for()
    assert "files (*.csv)" in dlg.inner_text()
    dlg.locator(".prompt-choice").select_option("empty")
    dlg.locator(".btn.primary").click()
    pg.wait_for_function(done % 2, timeout=180000)
    left = os.listdir(place)
    assert "stale_1.csv" not in left and "notes.txt" in left and not before & set(left) and len(left) > 1
    with open(r["path"], encoding="utf-8") as f:
        assert json.load(f)["launcher"]["results"]["clean"] == "ask"


PROG_EV4 = r'''
import json, os, sys
p = json.load(open(sys.argv[1]))
print("run", p["run_id"], "a =", p["a"])
if p["a"] == 3 and not os.path.exists(os.path.join(p["study_dir"], "fixed")):
    print("cannot open the licence file")
    sys.exit(2)
os.makedirs(os.path.dirname(p["out"]), exist_ok=True)
open(p["out"], "w").write("a,y,run_id\n%s,%s,%s\n" % (p["a"], (p["a"] - 2) ** 2, p["run_id"]))
'''


def test_the_rounds_runs_live_and_re_run_failed(pg):
    """EV4: *This round's runs* - each run's state, its time and its own log; the round's check; *Re-run failed*
    sends only the failed run again; *Read the results again*."""
    import json
    import sys
    folder = os.path.join(pg.env["out"], "ev4_live")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "prog.py"), "w") as f:
        f.write(PROG_EV4)
    study = {"version": 1, "name": "ev4", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                      "objective": {"expr": "y", "sense": "min"}}],
             "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1, 2, 3, 4", "values": [1, 2, 3, 4]}}},
             "start": {"grid": 4, "scenarios": {"T1": {}}, "pick": {"how": "all"}},
             "launcher": {"submit": [sys.executable, "{{study_dir}}/prog.py", "{{params_file}}"], "submit_mode": "run", "local_workers": 2,
                          "params_name": "{{table}}/{{run_id}}.json",
                          "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "study_dir": "{{study_dir}}", "out": "{{results_file}}"}',
                          "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", "clean": "never"}}}
    path = os.path.join(folder, "ev4.svstudy.json")
    with open(path, "w") as f:
        json.dump(study, f)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    _flow(pg, "next")
    pg.locator(".su-send-btn").click()
    pg.wait_for_function(ONE_IN,
                         timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)   # the first results shown at once, in Results (SR11: a goal)
    _flow(pg, "next")
    _next_round(pg, "sent")
    runs = pg.locator(".nr-runs")
    pg.wait_for_function("document.querySelectorAll('.nr-runs tr[data-live=done]').length === 3")
    bad = runs.locator("tr[data-live=failed]")
    assert bad.count() == 1 and "(2)" in bad.inner_text()
    assert "sent 4 · back 3 · failed 1" in runs.locator(".nr-report").inner_text()
    bad.locator(".nr-log").click()
    pg.locator(".nr-log-text", has_text="cannot open the licence file").wait_for()
    open(os.path.join(folder, "fixed"), "w").close()
    runs.locator(".nr-rerun").click()
    pg.wait_for_function("document.querySelectorAll('.nr-runs tr[data-live=done]').length === 4", timeout=60000)
    pg.wait_for_function("document.querySelector('.nr-runs .nr-report')?.innerText.includes('back 4')", timeout=30000)
    runs.locator(".nr-merge").click()
    pg.wait_for_function("document.body.innerText.includes('Read again: 4 of 4 runs have results.')")
    rep = json.load(open(os.path.join(folder, "next", "round_1", "round_report.json")))
    assert rep["back"] == 4 and rep["failed"] == []


def test_failed_runs_sent_again_stay_in_front_when_they_are_in(pg):
    """The page may or may not see a short re-run while it goes; when it did, its end took the round's table off the screen
    (the next round's came in its place) and the report of what came back with it. Here the re-run is long enough to be seen."""
    import json
    import sys
    folder = os.path.join(pg.env["out"], "ev4_stays")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "prog.py"), "w") as f:
        # the run that failed waits, when it is sent again, until the test has seen the page say it runs
        f.write(PROG_EV4.replace("os.makedirs", """import time
while p["a"] == 3 and not os.path.exists(os.path.join(p["study_dir"], "go")): time.sleep(0.1)
os.makedirs""", 1))
    study = {"version": 1, "name": "stays", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                        "objective": {"expr": "y", "sense": "min"}}],
             "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1, 2, 3, 4", "values": [1, 2, 3, 4]}}},
             "start": {"grid": 4, "scenarios": {"T1": {}}, "pick": {"how": "all"}},
             "launcher": {"submit": [sys.executable, "{{study_dir}}/prog.py", "{{params_file}}"], "submit_mode": "run", "local_workers": 2,
                          "params_name": "{{table}}/{{run_id}}.json",
                          "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "study_dir": "{{study_dir}}", "out": "{{results_file}}"}',
                          "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", "clean": "never"}}}
    path = os.path.join(folder, "stays.svstudy.json")
    with open(path, "w") as f:
        json.dump(study, f)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    _flow(pg, "next")
    pg.locator(".su-send-btn").click()
    pg.wait_for_function(ONE_IN, timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)
    _flow(pg, "next")
    _next_round(pg, "sent")
    runs = pg.locator(".nr-runs")
    pg.wait_for_function("document.querySelectorAll('.nr-runs tr[data-live=done]').length === 3")
    open(os.path.join(folder, "fixed"), "w").close()
    runs.locator(".nr-rerun").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.running === true", timeout=60000)     # the page has seen it go
    open(os.path.join(folder, "go"), "w").close()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.running === false", timeout=60000)
    pg.wait_for_function("document.querySelector('.nr-runs .nr-report')?.innerText.includes('back 4')", timeout=30000)
    assert pg.locator(".nr-runs tr[data-live=done]").count() == 4


def test_a_round_by_hand_then_a_stop_by_rounds(pg):
    """EV5 / SX2: *Chosen by* - a new envelope by hand (edited in Next runs, kept in the round's record; a value beyond the space
    widens it in Columns when asked), then the
    envelope's next part with *Stop when: rounds 1* - *Run until a stop condition* stops after one round and says so."""
    import json
    import sys
    folder = os.path.join(pg.env["out"], "ev5_choice")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "prog.py"), "w") as f:
        f.write(PROG_EV4)
    open(os.path.join(folder, "fixed"), "w").close()
    study = {"version": 1, "name": "ev5", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"y": "output"},
                                                      "objective": {"expr": "y", "sense": "min"}}],
             "shared": [{"name": "a"}], "search": {"params": {"a": {"text": "1, 2, 3, 4, 5, 6, 7, 8", "values": [1, 2, 3, 4, 5, 6, 7, 8]}}},
             "start": {"grid": 4, "scenarios": {"T1": {}}, "pick": {"how": "first", "n": 2}}, "next": {"batch": 2},
             "launcher": {"submit": [sys.executable, "{{study_dir}}/prog.py", "{{params_file}}"], "submit_mode": "run", "local_workers": 2,
                          "params_name": "{{table}}/{{run_id}}.json",
                          "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "study_dir": "{{study_dir}}", "out": "{{results_file}}"}',
                          "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv", "clean": "never"}}}
    path = os.path.join(folder, "ev5.svstudy.json")
    with open(path, "w") as f:
        json.dump(study, f)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    _flow(pg, "next")
    pg.locator(".su-send-btn").click()
    # (by the loop itself: a round that came back is shown in Results, the Run screen is left)
    came = "k => { const p = window.__svStudy.state().loopProgress; return p && !p.running && p.points.length === k }"
    pg.wait_for_function(came, arg=1, timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)   # SR11: shown in Results (the study has a goal)
    _flow(pg, "next")
    pg.locator(".lp-strategy").select_option("manual")
    pg.wait_for_function("window.__svStudy.state().study.next.strategy === 'manual'")
    assert "narrow a range" in pg.locator(".lp-choice-hint").inner_text()
    # SX2: the round's envelope is edited here, filled from the space (Columns) - not in a prompt when it is sent
    from test_sweeps_workspace import _field
    hand = pg.locator(".lp-hand tr[data-col='a'] .lp-hand-in")
    assert hand.get_attribute("placeholder") == "1, 2, 3, 4, 5, 6, 7, 8"
    _field(pg, ".lp-hand tr[data-col='a'] .lp-hand-in", "5, 6")
    pg.wait_for_function("window.__svStudy.state().study.next.manual?.envelope?.a === '5, 6'")
    pg.wait_for_selector(".lp-hand-count[data-runs='2']")
    pg.locator(".lp-next").click()
    if pg.locator(".dialog.small", has_text="Save").count():                     # the edit first saved, as Send does
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_function(came, arg=2, timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)
    _flow(pg, "next")
    with open(path, encoding="utf-8") as f:
        rnd = json.load(f)["history"][1]
    assert rnd["strategy"] == "manual" and rnd["envelope"] == {"a": "5, 6"} and sorted(p["values"]["a"] for p in rnd["proposals"]) == [5, 6]
    assert pg.evaluate("window.__svStudy.state().study.search.params.a.text") == "1, 2, 3, 4, 5, 6, 7, 8"     # the space as it was
    _field(pg, ".lp-hand tr[data-col='a'] .lp-hand-in", "9")                     # beyond the space: widen it first?
    dlg = pg.locator(".dialog.small", has_text="Add to the values to run")
    dlg.locator(".btn.primary").click()
    pg.wait_for_function("window.__svStudy.state().study.search.params.a.text === '1, 2, 3, 4, 5, 6, 7, 8, 9'")
    # the space where it is edited (Columns' envelope, with a table of the study open too; Run holds no copy of it)
    _flow(pg, "columns")
    pg.wait_for_function("document.querySelector(\".pl-cols tr[data-col='a'] .pl-text\")?.value === '1, 2, 3, 4, 5, 6, 7, 8, 9'")
    _flow(pg, "next")
    pg.locator(".lp-strategy").select_option("pool")
    pg.locator(".lp-run-mode [value=converge]").check()
    pg.locator(".lp-stop-when").evaluate("d => { d.open = true }")
    _field(pg, ".lp-stop-rounds", "1")
    pg.wait_for_function("window.__svStudy.state().study.next.stop?.max_rounds === 1")
    pg.locator(".lp-run").click()
    if pg.locator(".dialog.small", has_text="Save").count():
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_function(came, arg=3, timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=60000)            # every round ends in Results
    _flow(pg, "next")
    pg.wait_for_function("document.querySelector('.lp')?.dataset.state === 'max_rounds'", timeout=30000)
    assert pg.locator(".lp").get_attribute("data-points") == "3"
    assert "its rounds are done" in pg.locator(".lp-state").inner_text()
    # EV6: a round bred by the genetic algorithm, its settings in the study's own `next.genetic`
    pg.locator(".lp-genetic-on").check()                                       # genetic is Advanced's
    pg.wait_for_function("window.__svStudy.state().study.next.strategy === 'genetic'")
    _field(pg, ".lp-gen-seed", "7")
    pg.wait_for_function("window.__svStudy.state().study.next.genetic?.seed === 7")
    pg.locator(".lp-run-mode [value=round]").check()
    pg.locator(".lp-next").click()
    if pg.locator(".dialog.small", has_text="Save").count():
        pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_function(came, arg=4, timeout=120000)
    with open(path, encoding="utf-8") as f:
        rnd = json.load(f)["history"][3]
    assert rnd["strategy"] == "genetic" and rnd["genetic"]["seed"] == 7
    assert {p["values"]["a"] for p in rnd["proposals"]} <= {7, 8, 9} and {p["reason"] for p in rnd["proposals"]} == {"genetic"}


def test_a_study_from_a_template_saved_with_its_program_then_kept_as_a_template(pg):
    """EV7: Run from the app ▸ From a template ▾ (the examples' studies, then the user's): a new study with the
    template's Columns, Goal and how it runs - saved, the program it runs is written beside it; File ▾ ▸ Save the
    study as a template… keeps it (without its rounds) for the next study."""
    from test_features import save_as
    from test_sweeps_flow import _bar_menu
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.locator(".sw-from-template").click()
    pg.locator(".menu.ctx button", has_text="PID in wind: an exe per run (example)").click()
    pg.wait_for_function("window.__svStudy.state().study?.next?.strategy === 'genetic' && !!window.__svStudy.state().fromTemplate")
    assert pg.evaluate("window.__svStudy.state().path") == ""                       # a new study: no file yet
    folder = os.path.join(pg.env["out"], "from_template")
    os.makedirs(folder, exist_ok=True)
    _bar_menu(pg, "Study", "Save the study")
    save_as(pg, "my_pid.svstudy.json", folder)
    pg.wait_for_function("!!window.__svStudy.state().path && !window.__svStudy.state().fromTemplate")
    assert os.path.isfile(os.path.join(folder, "pid_run.py"))                        # the program it runs, beside it
    _bar_menu(pg, "Study", "Save the study as a template")
    save_as(pg, "My PID.svstudy.json", os.path.join(pg.env["home"], ".signalviewer", "study_templates"))
    pg.wait_for_selector(".toast:has-text('My PID')")
    tpl = os.path.join(pg.env["home"], ".signalviewer", "study_templates", "My PID.svstudy.json")
    with open(tpl, encoding="utf-8") as f:
        d = json.load(f)
    assert "history" not in d and "pid_run.py" in d["template"]["files"]


def test_the_envelope_example_and_its_guide(pg):
    """EV7: Help ▸ Examples ▸ an envelope run round after round - it opens from its own copy (it writes its rounds
    beside the study); the guide sends round 1 (60 runs, statistics files), then genetic rounds until the stop."""
    open_example(pg, "runEnvelope")
    pg.wait_for_function("(window.__svStudy.state().path || '').endsWith('pid.svstudy.json')", timeout=30000)
    path = pg.evaluate("window.__svStudy.state().path")
    assert os.path.join(".signalviewer", "examples_work", "run_envelope") in path
    nxt = pg.locator(".demo-guide[data-demo='runEnvelope'] .demo-next")
    nxt.wait_for(timeout=30000)
    assert nxt.inner_text() == "Run round 1"
    nxt.click()
    pg.wait_for_selector(".demo-guide[data-demo='runEnvelope'][data-step='2'] .demo-next", timeout=180000)
    res = os.path.join(os.path.dirname(path), "next", "round_1", "results")
    assert len([f for f in os.listdir(res) if f.startswith("statistics_")]) == 60
    pg.locator(".demo-guide[data-demo='runEnvelope'] .demo-next").click()
    pg.wait_for_selector(".demo-guide[data-demo='runEnvelope'][data-step='done']", timeout=300000)
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    assert [r.get("strategy") for r in d["history"]] == ["pool"] + ["genetic"] * 5
    assert pg.evaluate("window.__svStudy.state().loopProgress.state") == "max_rounds"
