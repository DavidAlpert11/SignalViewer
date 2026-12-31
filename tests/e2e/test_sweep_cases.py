"""SX8 (owner, 2026-12-13): Run from the app - a guided example for every case, working with its defaults. Each case
is opened from *Try it with an example*, run with the buttons of its checklist only, to its end state: the rounds
done (the study's stop), the best set shown in Results. Here the cases whose screen differs from the others'; the other
study cases run to the same end through the page's routes (backend/tests/test_sweep_cases_route.py)."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _panel  # noqa: E402
from test_sweeps_workspace import _more, _folds, _run_tab, _to_sweeps  # noqa: E402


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
    pg.wait_for_selector(".sw-flow[data-flow=results] .rv-body:not([data-state=wait])", timeout=60000)
    assert pg.locator(f".sw-case[data-case={case}] li[data-step='2'].done").count() == 1
    box.locator(".cs-until").click()                                         # 3: until the study's stop
    _answer_clean(pg, case)
    done = f".sw-case[data-case={case}] li[data-step='3'].done"
    while case == "failing" and not pg.locator(done).count():                # U6: a round whose first five fail alike asks: gone on
        go = pg.locator(".sw-run button", has_text="Go on anyway")
        if go.count() and pg.evaluate("!!window.__svStudy.state().loopProgress?.running"):
            go.first.click()
        pg.wait_for_timeout(500)
    try:
        pg.wait_for_selector(done, timeout=180000)
    except Exception:                                                        # (seen on GitHub only, one case a night: what the page and the rounds said then)
        said = pg.evaluate("""() => { const s = window.__svStudy.state(), p = s.loopProgress; return { error: s.error, running: p?.running, starting: p?.starting, state: p?.state, now: p?.now,
          points: p?.points?.length, unsaved: JSON.stringify(s.study) !== s.saved, step: document.querySelector('.sw-step-btn.on')?.dataset.flow, case: document.querySelector('.sw-case')?.innerText,
          toasts: [...document.querySelectorAll('.toast')].map((x) => x.innerText), dialog: document.querySelector('[role=dialog]')?.innerText }; }""")
        runs = pg.evaluate("() => fetch('/api/sweeps/running').then((r) => r.json())")
        raise AssertionError(f"{case} did not end in 180 s: {said}; runs: {runs}") from None
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=30000)       # (the last round opens Results by itself)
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
    _panel(pg, "Plan round 2")
    pg.wait_for_selector(".sw-flow[data-flow=next]")
    pg.locator(".lp-next").first.click()
    pg.wait_for_function(came, arg=2, timeout=120000)
    pg.wait_for_selector(".sw-flow[data-flow=results]", timeout=30000)
    pg.wait_for_function("n => (window.__svSweeps.col('Kp')?.values.length ?? 0) > n", arg=n1, timeout=30000)
    n1 = len(pg.evaluate("window.__svSweeps.col('Kp').values"))
    # another step chosen while it runs: no jump, a notice
    _panel(pg, "Plan round 3")
    pg.wait_for_selector(".sw-flow[data-flow=next]")
    pg.locator(".lp-next").first.click()
    pg.locator(".sw-step-btn[data-flow=columns]").click()
    pg.wait_for_selector(".sw-flow[data-flow=columns] .pl-cols")
    pg.wait_for_function(came, arg=3, timeout=120000)
    pg.locator(".toast button", has_text="Show in Results").wait_for(timeout=30000)
    assert pg.locator(".sw-flow[data-flow=columns]").count() == 1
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
        _run_tab(pg, "rounds")              # RN-2: the best run so far is with the rounds
        card.wait_for(timeout=30000)
        assert int(card.get_attribute("data-holds")) > 0 and card.get_attribute("data-state") in ("ok", "luck") and card.locator(".card-title").inner_text().startswith("★")
        card.locator(".sw-best-run-show").click()
        pg.wait_for_selector(".sw-flow[data-flow=results] .sw-detail", timeout=60000)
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
    pg.locator(".sw-tbl-pill").first.click()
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


# the question with the folder, the runs that fail, the checklist folded and the Decide note, the tree of design choices
STUDY_CASES = ["bin_xml", "clean_ask", "failing", "options"]


@pytest.mark.parametrize("case", STUDY_CASES)
def test_a_case_with_its_own_screen_runs_to_its_end(pg, case):
    """A case whose screen is its own, with the checklist's buttons only, to its stop and a best set."""
    _open_case(pg, case)
    p = _run_to_the_end(pg, case, 0)
    if case == "failing":                                                    # failures are counted, the loop went on
        assert p["runs"]["failed"] > 0 and p["state"] == "max_rounds"
    if case == "bin_xml":
        # SM-E20: every step ticked - the checklist folded by itself to its ticks and the line about the user's own
        # program; it opens again when asked
        box = pg.locator(".sw-case[data-case=bin_xml]")
        pg.wait_for_selector(".sw-case.folded[data-case=bin_xml]")
        assert box.locator(".cs-send").count() == 0 and box.locator("li.done.mini").count() == 3
        assert "Your own program" in box.locator("li[data-step='4']").inner_text()
        box.locator(".sw-case-fold").click()
        box.locator(".cs-send").wait_for()
        # the steps keep their place, whichever is on
        x = {}
        for step in ("data", "columns", "results", "next"):
            pg.locator(f".sw-step-btn[data-flow={step}]").click()
            pg.wait_for_selector(f".sw-flow[data-flow={step}]")
            x[step] = pg.locator(".sw-step-btn[data-flow=data]").bounding_box()["x"]
        assert len(set(x.values())) == 1, x
        # Decide, for a goal of two outputs with weights: what the goal is and the way to its ranking - no dead end
        pg.locator(".sw-step-btn[data-flow=results]").click()
        _panel(pg, "Decide, in full")
        note = pg.locator("[data-testid=across-several]")
        note.wait_for()
        assert "weighted score" in note.inner_text() and "miss_m ×3" in note.inner_text()
        note.locator(".sw-across-to-sets").click()
        pg.wait_for_selector(".sw-flow[data-flow=results] .sw-sets-table")
    if case == "options":                                                    # Results' tree: each branch's best
        pg.locator(".sw-step-btn[data-flow=results]").click()
        _panel(pg, "The design choices, compared")
        pg.wait_for_selector("[data-testid=sw-options-tree]")


def test_design_choices_in_a_table_are_recognised(pg):
    _open_case(pg, "options_table")
    box = pg.locator(".sw-case[data-case=options_table]")
    pg.locator(".sw-opt-found [data-answer=yes]").click()                         # Columns: the tree found - Use it
    pg.wait_for_selector(".sw-case[data-case=options_table] li[data-step='1'].done")
    box.locator(".cs-results").click()
    pg.wait_for_selector(".sw-flow[data-flow=results]")
    _panel(pg, "The design choices, compared")
    pg.wait_for_selector("[data-testid=sw-options-tree]")
    pg.wait_for_selector(".sw-case[data-case=options_table] li[data-step='2'].done")


def test_each_choice_says_what_it_does_and_no_example_takes_the_place_of_the_study(pg):
    """SX9: a hint beside each way of choosing the next round and each run setting. I2: no *Try it* on the Run screen - an
    example opened from there took the place of the study; the "?" of a field says what goes in it."""
    _open_case(pg, "one_at_a_time")
    if not pg.locator(".lp-genetic-on").count():                             # genetic is chosen in Advanced
        _more(pg, "Advanced:")
    pg.locator(".lp-genetic-on").check()
    pg.wait_for_selector(".lp-choice[data-strategy=genetic] .lp-choice-hint")
    pg.locator(".lp-strategy").select_option("external")
    pg.wait_for_selector(".lp-choice[data-strategy=external] .lp-choice-hint")
    assert pg.locator(".su-then button[data-then=stop]").get_attribute("title")
    assert pg.locator(".sw-run .sw-try").count() == 0
    pg.locator(".sw-run .fh-open[data-help=time_limit]").click()             # (how many at a time is not asked where runs go one by one)
    pg.wait_for_selector(".fh-box .fh-what")
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".fh-box", state="detached")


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
    assert pg.locator(".sw-work-name").inner_text().startswith(pg.evaluate("window.__svStudy.state().study.name") or "one_at_a_time")
