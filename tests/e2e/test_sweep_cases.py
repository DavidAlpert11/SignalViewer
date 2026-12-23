"""SX8 (owner, 2026-12-13): Run from the app - a guided example for every case, working with its defaults. Each case
is opened from *Try it with an example*, run with the buttons of its checklist only, to its end state: the rounds
done (the study's stop), the best set shown in Results."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_workspace import _folds, _to_sweeps  # noqa: E402


def _open_case(pg, case, again=False):
    if again:                                                                # File ▸ New study… shows the welcome again
        pg.locator(".topbar .file-menu-btn").click()
        pg.locator(".menu.ctx button", has_text="New study").click()
    else:
        _to_sweeps(pg)
    pg.locator(".sw-cases-open").click()
    pg.locator(f".sw-case-pick[data-case={case}]").click()
    pg.wait_for_selector(f".sw-case[data-case={case}]")
    pg.wait_for_selector(".sw-flow[data-flow=columns]" if case == "options_table" else ".sw-flow[data-flow=next] .sw-run")
    _folds(pg)


def _run_to_the_end(pg, case, runs_per_round):
    box = pg.locator(f".sw-case[data-case={case}]")
    box.locator(".cs-send").click()                                          # 1: round 1 (an empty folder: no question)
    pg.wait_for_selector(f".sw-case[data-case={case}] li[data-step='1'].done", timeout=120000)
    if runs_per_round:
        assert pg.evaluate("window.__svStudy.state().loopProgress.runs.done") == runs_per_round
    box.locator(".cs-results").click()                                       # 2: the best set in Results
    pg.wait_for_selector(".sw-flow[data-flow=results]")
    pg.wait_for_selector(".sw-flow[data-flow=results] [data-testid=sw-best]", timeout=60000)
    assert pg.locator(f".sw-case[data-case={case}] li[data-step='2'].done").count() == 1
    box.locator(".cs-until").click()                                         # 3: until the study's stop
    _answer_clean(pg, case)
    pg.wait_for_selector(f".sw-case[data-case={case}] li[data-step='3'].done", timeout=180000)
    p = pg.evaluate("window.__svStudy.state().loopProgress")
    assert p["state"] in ("max_rounds", "converged", "target") and len(p["points"]) >= 2 and not p["error"], p
    if runs_per_round:
        assert p["runs"]["done"] == len(p["points"]) * runs_per_round and p["runs"]["failed"] == 0
    assert p["best"] is not None, json.dumps(p)[:3000]   # a set that holds was found
    return p


def test_a_round_that_comes_back_is_shown_in_results(pg):
    """SF: every round ends in Results by itself (SR11 before it), whose main button is Plan round N; who went to
    another step meanwhile gets a notice with *Show in Results*."""
    _open_case(pg, "one_at_a_time")
    box = pg.locator(".sw-case[data-case=one_at_a_time]")
    box.locator(".cs-send").click()
    pg.wait_for_selector(".sw-case[data-case=one_at_a_time] li[data-step='1'].done", timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=30000)
    pg.wait_for_function("window.__svSweeps.col('Kp') && window.__svSweeps.idle()", timeout=30000)
    n1 = len(pg.evaluate("window.__svSweeps.col('Kp').values"))
    came = "k => { const p = window.__svStudy.state().loopProgress; return p && !p.running && p.points.length === k }"
    pg.locator(".sw-plan-round", has_text="Plan round 2").click()
    pg.wait_for_selector(".sw-flow[data-flow=next]")
    pg.locator(".lp-next").first.click()
    pg.wait_for_function(came, arg=2, timeout=120000)
    pg.locator(".sw-flow[data-flow=results] .sw-plan-round", has_text="Plan round 3").wait_for(timeout=30000)
    pg.wait_for_function("n => (window.__svSweeps.col('Kp')?.values.length ?? 0) > n", arg=n1, timeout=30000)
    n1 = len(pg.evaluate("window.__svSweeps.col('Kp').values"))
    # another step chosen while it runs: no jump, a notice - clear of a step's foot (SM-E20)
    pg.locator(".sw-plan-round").click()
    pg.locator(".lp-next").first.click()
    pg.locator(".sw-step-btn[data-flow=columns]").click()
    pg.wait_for_selector(".sw-flow[data-flow=columns] .sw-step-foot")
    pg.wait_for_function(came, arg=3, timeout=120000)
    pg.locator(".toast button", has_text="Show in Results").wait_for(timeout=30000)
    assert pg.locator(".sw-flow[data-flow=columns]").count() == 1
    toast, foot = pg.locator(".toast").last.bounding_box(), pg.locator(".sw-step-foot").bounding_box()
    assert toast["y"] + toast["height"] <= foot["y"] or toast["x"] >= foot["x"] + foot["width"], (toast, foot)
    pg.locator(".toast button", has_text="Show in Results").click()            # the notice's way there
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=30000)
    pg.wait_for_function("n => (window.__svSweeps.col('Kp')?.values.length ?? 0) > n", arg=n1, timeout=30000)


def _answer_clean(pg, case):
    if case == "clean_ask":                                                  # the question with the folder: empty it
        dlg = pg.locator(".dialog").last
        dlg.wait_for()
        dlg.locator(".btn.primary").click()


@pytest.mark.parametrize("case, runs, workers", [("one_at_a_time", 24, 1), ("parallel", 60, 4)])
def test_a_case_runs_to_its_end_with_its_defaults(pg, case, runs, workers):
    _open_case(pg, case)
    st = pg.evaluate("window.__svStudy.state()")
    assert os.path.join(".signalviewer", "examples_work", "cases", case) in st["path"]
    assert st["study"]["launcher"]["local_workers"] == workers
    assert st["study"]["launcher"]["submit"][0] == "{{study_cli}}"           # the app's own Python: no setup of the user's
    _run_to_the_end(pg, case, runs)
    if case == "one_at_a_time":                                              # SR10: the best set that holds, in one place
        pg.locator(".sw-step-btn[data-flow=next]").click()
        card = pg.locator("[data-testid=sw-best-run]")
        pg.locator(".nr-tabs [role=tab][data-tab=rounds]").click()              # RN-2: the best run so far is with the rounds
        card.wait_for(timeout=30000)
        assert int(card.get_attribute("data-holds")) > 0 and "holds every condition" in card.inner_text()
        card.locator(".sw-best-run-show").click()
        pg.wait_for_selector(".sw-flow[data-flow=results] .sw-sets-table tbody tr.pinned", timeout=60000)
    # 4: where the user's own program goes - the program itself, to read
    pg.locator(f".sw-case[data-case={case}] .sw-case-src summary").click()
    assert "def simulate" in pg.locator(f".sw-case[data-case={case}] .sw-case-src pre").inner_text()


def test_a_case_shows_its_own_table_when_another_is_open(pg):
    """SM-E20: a table of the user's open in Sweeps, then a guided example: round 1's results are the example's own
    table (shown, with Results) - not the earlier table with the checklist ticked over it."""
    _to_sweeps(pg)
    pg.locator(".sw-examples").click()
    pg.locator(".menu.ctx button", has_text="Try an example").click()
    pg.wait_for_selector(".sw-steps")
    pg.wait_for_function("window.__svSweeps.idle()", timeout=30000)
    assert not pg.evaluate("!!window.__svSweeps.col('Kp')")                   # the user's table: other columns
    _open_case(pg, "one_at_a_time", again=True)
    box = pg.locator(".sw-case[data-case=one_at_a_time]")
    assert box.locator("li.done").count() == 0
    box.locator(".cs-send").click()
    pg.wait_for_selector(".sw-case[data-case=one_at_a_time] li[data-step='1'].done", timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=30000)
    pg.wait_for_function("window.__svSweeps.col('Kp') && window.__svSweeps.idle()", timeout=30000)   # the case's table is the shown one
    pg.locator(".sw-step-btn[data-flow=data]").click()                       # the earlier table chosen again by hand ...
    pg.locator(".sw-nav-table[data-nav=table]").first.click()
    pg.wait_for_function("!window.__svSweeps.col('Kp')")
    box.locator(".cs-results").click()                                       # ... Open Results is still the case's
    pg.wait_for_selector(".sw-flow[data-flow=results]")
    pg.wait_for_function("!!window.__svSweeps.col('Kp')")


def test_a_case_opens_fresh_each_time(pg):
    _open_case(pg, "one_at_a_time")
    pg.locator(".sw-case[data-case=one_at_a_time] .cs-send").click()
    pg.wait_for_selector(".sw-case[data-case=one_at_a_time] li[data-step='1'].done", timeout=120000)
    _open_case(pg, "one_at_a_time", again=True)                              # again: round 1 again
    pg.wait_for_function("window.__svStudy.state().study && !(window.__svStudy.state().study.history || []).length")
    assert pg.locator(".sw-case[data-case=one_at_a_time] li.done").count() == 0


STUDY_CASES = ["wrapper", "envelope_json", "own_format", "bin_xml", "by_number", "merge_program", "clean_ask", "failing", "next_pool", "next_near",
               "next_genetic", "next_optimizer", "next_manual", "options"]


@pytest.mark.parametrize("case", STUDY_CASES)
def test_every_case_runs_to_its_end(pg, case):
    """Each case of the chooser, with the checklist's buttons only, to its stop and a best set."""
    _open_case(pg, case)
    p = _run_to_the_end(pg, case, 0)
    if case == "failing":                                                    # failures are counted, the loop went on
        assert p["runs"]["failed"] > 0 and p["state"] == "max_rounds"
    if case == "next_genetic":
        assert p["state"] in ("target", "max_rounds")
    if case == "bin_xml":
        # SM-E20: every step ticked - the checklist folded by itself to its ticks and the line about the user's own
        # program; it opens again when asked
        box = pg.locator(".sw-case[data-case=bin_xml]")
        pg.wait_for_selector(".sw-case.folded[data-case=bin_xml]")
        assert box.locator(".cs-send").count() == 0 and box.locator("li.done.mini").count() == 3
        assert "Your own program" in box.locator("li[data-step='4']").inner_text()
        box.locator(".sw-case-fold").click()
        box.locator(".cs-send").wait_for()
        # the steps keep their place: the panel toggle's slot is there on the steps that have no panel
        x = {}
        for step in ("data", "columns", "results", "next"):
            pg.locator(f".sw-step-btn[data-flow={step}]").click()
            pg.wait_for_selector(f".sw-flow[data-flow={step}]")
            x[step] = pg.locator(".sw-step-btn[data-flow=data]").bounding_box()["x"]
        assert len(set(x.values())) == 1, x
        # Decide, for a goal of two outputs with weights: what the goal is and the way to its ranking - no dead end
        pg.locator(".sw-step-btn[data-flow=results]").click()
        pg.locator("[data-tab=across]").click()
        note = pg.locator("[data-testid=across-several]")
        note.wait_for()
        assert "weighted score" in note.inner_text() and "miss_m ×3" in note.inner_text()
        note.locator(".sw-across-to-sets").click()
        pg.wait_for_selector(".sw-flow[data-flow=results] .sw-sets-table")
    if case == "options":                                                    # Results' tree: each branch's best
        pg.locator(".sw-step-btn[data-flow=results]").click()
        pg.wait_for_selector("[data-testid=sw-options-tree]")


def test_design_choices_in_a_table_are_recognised(pg):
    _open_case(pg, "options_table")
    box = pg.locator(".sw-case[data-case=options_table]")
    pg.locator(".sw-opt-found .btn.primary").click()                         # Columns: the tree found - Use it
    pg.wait_for_selector(".sw-case[data-case=options_table] li[data-step='1'].done")
    box.locator(".cs-results").click()
    pg.wait_for_selector("[data-testid=sw-options-tree]")
    pg.wait_for_selector(".sw-case[data-case=options_table] li[data-step='2'].done")


def test_each_choice_says_what_it_does_and_opens_its_example(pg):
    """SX9: a hint and *Try it* beside each way of choosing the next round and each run setting."""
    _open_case(pg, "one_at_a_time")
    for by, case in (("genetic", "next_genetic"), ("external", "next_optimizer")):
        pg.locator(".lp-strategy").select_option(by)
        pg.wait_for_selector(f".lp-choice[data-strategy={by}] .sw-try[data-try={case}]")
    assert pg.locator(".su-parallel button[data-par=one]").get_attribute("title")
    pg.locator(".lp-choice .sw-try[data-try=next_optimizer]").click()
    pg.wait_for_selector(".sw-case[data-case=next_optimizer]")
    pg.wait_for_function("window.__svStudy.state().study.next.strategy === 'external'")
    assert pg.locator(".sw-back-to", has_text="one_at_a_time").count() == 1   # SF-1b: the changed one waits, no question


def test_an_open_study_is_offered_again_after_a_reload(pg):
    """RL (the student's review C2): a study run from the app, with no table open yet, is remembered - a reload of the
    window opens it again by itself (as it does the tables)."""
    _open_case(pg, "one_at_a_time")
    # the end state, not a pause: the server's autosave names the study file (its debounce took longer under load)
    import json, time, urllib.request
    end = time.time() + 30
    while time.time() < end:
        st = json.loads(urllib.request.urlopen(pg.env["url"] + "/api/sweep/autosave").read()).get("state") or {}
        if (st.get("studyFile") or "").endswith("one_at_a_time.svstudy.json"):
            break
        time.sleep(0.3)
    assert (st.get("studyFile") or "").endswith("one_at_a_time.svstudy.json"), st
    pg.reload()
    pg.wait_for_selector(".app")
    if not pg.locator(".sw-study-wrap").count():
        pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_function("(window.__svStudy.state().path || '').endsWith('one_at_a_time.svstudy.json') && !!window.__svStudy.state().study", timeout=30000)
    assert "one run at a time" in pg.locator("footer.status").last.inner_text().lower()
