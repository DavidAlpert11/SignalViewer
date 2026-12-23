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


def _reload(pg):
    pg.reload()
    pg.wait_for_selector(".app")
    _to_sweeps(pg)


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

    _on_disk(pg, lambda st: (st.get("draft") or {}).get("name") == "mass, gain")
    _reload(pg)                                                              # and in hand, with no file: as it was
    pg.wait_for_function(f"{STUDY}.study?.shared?.[0]?.name === 'mass'")
    assert pg.evaluate(f"{STUDY}.study") == mine
    pg.wait_for_selector(".sw-flow[data-flow=next] .sw-run")
