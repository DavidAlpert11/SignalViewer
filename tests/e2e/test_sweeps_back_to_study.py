"""SF-1b (rule I.3; the owner, 2026-12-23: opening an example "in the middle of building" ran over everything): a
half-built study with no file yet waits while an example is opened and run, and is back whole - after a reload too."""
import json
import time
import urllib.request

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_workspace import _to_sweeps  # noqa: E402

STUDY = "window.__svStudy.state()"


def _on_disk(pg, ok):
    end = time.time() + 30
    st = {}
    while time.time() < end:
        st = json.loads(urllib.request.urlopen(pg.env["url"] + "/api/sweep/autosave").read()).get("state") or {}
        if ok(st):
            return
        time.sleep(0.3)
    raise AssertionError(json.dumps(st)[:2000])


def _reload(pg, until=".app"):
    """(never `_to_sweeps`: it closes the tables it finds, and after a reload those are the study's own, on their way back. The table came some 20 - 150 ms
    after it had looked; on a loaded computer before it, and the test closed the table it then waited for)"""
    pg.reload()
    pg.wait_for_selector(until)
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_selector(".sw-welcome, .sw-study-wrap")


def test_an_example_in_the_middle_of_building_loses_nothing(pg):
    _to_sweeps(pg)
    pg.locator(".sw-start-nothing").click()
    pg.wait_for_function(f"{STUDY}.study")
    pg.evaluate("""() => window.__svStudy.edit((s) => ({ ...s, shared: [{ name: 'mass' }, { name: 'gain' }],
        search: { params: { mass: { text: '1:1:3', values: [1, 2, 3] }, gain: { text: '5, 7', values: [5, 7] } } },
        launcher: { ...s.launcher, submit: ['my.exe', '-m', '{{mass}}', '-g', '{{gain}}'] } }))""")
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".sw-flow[data-flow=next] .sw-run")
    mine = pg.evaluate(f"{STUDY}.study")
    assert not pg.evaluate(f"{STUDY}.path")

    _open_case(pg, "one_at_a_time", again=True)                               # no question on the way
    line = pg.locator(".sw-back-to")
    assert "mass, gain" in line.inner_text()
    pg.locator(".sw-case[data-case=one_at_a_time] .cs-send").click()
    pg.wait_for_selector(".sw-case[data-case=one_at_a_time] li[data-step='1'].done", timeout=120000)

    _on_disk(pg, lambda st: any(k["name"] == "mass, gain" for k in st.get("kept") or []))
    _reload(pg)                                                              # it waits after the window is opened again too
    line.wait_for()
    line.click()
    pg.wait_for_function(f"{STUDY}.study?.shared?.[0]?.name === 'mass'")
    assert pg.evaluate(f"{STUDY}.study") == mine
    pg.wait_for_selector(".sw-flow[data-flow=next] .sw-run")                  # the step it was left at
    assert pg.evaluate("window.__svSweeps.idle()") is not None and not pg.evaluate(f"{STUDY}.loopProgress")
    assert "one_at_a_time" in line.inner_text()                               # the example ran a round: it waits in turn

    # (the study is on the disk at once, the step it is at a moment later: a reload in between opens it at Data)
    _on_disk(pg, lambda st: (st.get("draft") or {}).get("name") == "mass, gain" and st.get("step") == "next")
    _reload(pg)                                                              # and in hand, with no file: as it was
    pg.wait_for_function(f"{STUDY}.study?.shared?.[0]?.name === 'mass'")
    assert pg.evaluate(f"{STUDY}.study") == mine
    pg.wait_for_selector(".sw-flow[data-flow=next] .sw-run")


def test_a_study_opens_with_its_table_by_itself(pg, tmp_path):
    """J25: opened by its path, or after the window is opened again, Results said "no table is open" with a button."""
    from test_sweeps_strip import _open, _study
    _study(tmp_path, 2)
    _open(pg, tmp_path)                                                      # (no button pressed on the way)
    pg.locator(".sw-tbl-pill .x").click()
    pg.wait_for_function("document.querySelectorAll('.sw-tbl-pill').length === 0")
    _on_disk(pg, lambda st: (st.get("draft") or {}).get("path", "").endswith("strip.svstudy.json") and not st.get("studies"))
    _reload(pg)
    pg.wait_for_selector(".sw-tbl-pill.on:has-text('strip')")
    pg.locator(".sw-step-btn[data-flow=results]").click()
    pg.wait_for_selector(".rv-body")
    _on_disk(pg, lambda st: (st.get("draft") or {}).get("path", "").endswith("strip.svstudy.json"))
    _reload(pg, until=".sw-tbl-pill.on:has-text('strip')")                   # ... and it is there before Sweeps is pressed: it stays
    assert pg.locator(".sw-tbl-pill.on", has_text="strip").count() == 1


def test_a_study_opened_from_the_recent_ones_keeps_what_waits_in_it(pg, tmp_path):
    """The start screen's list opened it as an example is opened: the edits that waited were gone."""
    from test_sweeps_strip import _open, _study
    _study(tmp_path, 2)
    _open(pg, tmp_path)
    pg.evaluate("window.__svStudy.edit((s) => ({ ...s, next: { ...s.next, batch: 7 } }))")
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="Clear").first.hover()
    pg.locator(".menu.ctx button", has_text="Close the study").first.click()
    while pg.locator(".sw-tbl-pill").count():
        pg.locator(".sw-tbl-pill .x").first.click()
        pg.wait_for_timeout(200)
    pg.locator(".ss-recent button", has_text="strip").first.click()
    pg.wait_for_function(f"{STUDY}.path.endsWith('strip.svstudy.json') && {STUDY}.study")
    assert pg.evaluate(f"{STUDY}.study.next.batch") == 7
