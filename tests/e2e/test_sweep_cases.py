"""SX8 (owner, 2026-12-13): Run from the app - a guided example for every case, working with its defaults. Each case
is opened from *Try it with an example*, run with the buttons of its checklist only, to its end state: the rounds
done (the study's stop), the best set shown in Results."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_workspace import _to_sweeps  # noqa: E402


def _open_case(pg, case, again=False):
    if again:                                                                # File ▸ New study… shows the welcome again
        pg.locator(".topbar .file-menu-btn").click()
        pg.locator(".menu.ctx button", has_text="New study").click()
    else:
        _to_sweeps(pg)
    pg.locator(".sw-way[data-start=nothing] .sw-cases-open").click()
    pg.locator(f".sw-case-pick[data-case={case}]").click()
    pg.wait_for_selector(f".sw-case[data-case={case}]")
    pg.wait_for_selector(".sw-flow[data-flow=next]")


def _run_to_the_end(pg, case, runs_per_round):
    box = pg.locator(f".sw-case[data-case={case}]")
    box.locator(".cs-send").click()                                          # 1: round 1
    pg.wait_for_selector(f".sw-case[data-case={case}] li[data-step='1'].done", timeout=120000)
    assert pg.evaluate("window.__svStudy.state().loopProgress.runs.done") == runs_per_round
    box.locator(".cs-results").click()                                       # 2: the best set in Results
    pg.wait_for_selector(".sw-flow[data-flow=results]")
    pg.wait_for_selector(".sw-flow[data-flow=results] [data-testid=sw-best]", timeout=60000)
    assert pg.locator(f".sw-case[data-case={case}] li[data-step='2'].done").count() == 1
    box.locator(".cs-until").click()                                         # 3: until the study's stop (2 more rounds)
    pg.wait_for_selector(f".sw-case[data-case={case}] li[data-step='3'].done", timeout=180000)
    p = pg.evaluate("window.__svStudy.state().loopProgress")
    assert p["state"] == "max_rounds" and len(p["points"]) == 3 and not p["error"]
    assert p["runs"]["done"] == 3 * runs_per_round and p["runs"]["failed"] == 0
    assert p["best"] is not None                                             # a set that holds was found


@pytest.mark.parametrize("case, runs, workers", [("one_at_a_time", 24, 1), ("parallel", 60, 4)])
def test_a_case_runs_to_its_end_with_its_defaults(pg, case, runs, workers):
    _open_case(pg, case)
    st = pg.evaluate("window.__svStudy.state()")
    assert os.path.join(".signalviewer", "examples_work", "cases", case) in st["path"]
    assert st["study"]["launcher"]["local_workers"] == workers
    assert st["study"]["launcher"]["submit"][0] == "{{study_cli}}"           # the app's own Python: no setup of the user's
    _run_to_the_end(pg, case, runs)
    # 4: where the user's own program goes - the program itself, to read
    pg.locator(f".sw-case[data-case={case}] .sw-case-src summary").click()
    assert "def simulate" in pg.locator(f".sw-case[data-case={case}] .sw-case-src pre").inner_text()


def test_a_case_opens_fresh_each_time(pg):
    _open_case(pg, "one_at_a_time")
    pg.locator(".sw-case[data-case=one_at_a_time] .cs-send").click()
    pg.wait_for_selector(".sw-case[data-case=one_at_a_time] li[data-step='1'].done", timeout=120000)
    _open_case(pg, "one_at_a_time", again=True)                              # again: round 1 again
    pg.wait_for_function("window.__svStudy.state().study && !(window.__svStudy.state().study.history || []).length")
    assert pg.locator(".sw-case[data-case=one_at_a_time] li.done").count() == 0
