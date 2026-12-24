"""WA-5 (owner, 2026-12-24: "I run. First of all I see the map on its own ..."): a file opens drawn - a run with its
navigation and control on the map, then the stages in the order he checks them; another file as a quick look; Settings
brings the empty plot back.

    python -m pytest tests/e2e/test_open_drawn.py -q
"""
import os
import re

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg  # noqa: E402,F401
from test_align_once import _run  # noqa: E402

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "gnc_end_to_end", "mission_run.csv")


@pytest.fixture()
def drawn(pg):
    pg.evaluate("fetch('/api/settings', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({changes: {'sv3.openView': 'drawn'}})})")
    pg.wait_for_timeout(300)
    pg.reload()
    pg.wait_for_selector(".app")
    return pg


@pytest.mark.parametrize("model", ["6dof", "sixdof"])
def test_a_run_opens_on_the_map_and_its_stages_follow_the_check(drawn, model):
    pg = drawn
    head, rest = open(EX, encoding="utf-8").read().split("\n", 1)
    with open(os.path.join(pg.env["data"], f"run_{model}.csv"), "w", encoding="utf-8") as f:
        f.write(head.replace("6dof.", model + ".") + "\n" + rest)
    open_files(pg, f"run_{model}.csv", clear=False)
    pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.name.includes('6-DOF on its own'))", timeout=60000)
    pg.wait_for_function("(() => { const s = window.__sv.state(); return s.ws.tabs.find(t => t.id === s.ws.activeTab).name === 'Map'; })()", timeout=60000)
    names = [n.lstrip("✔✖◐?– ") for n in S(pg, "s.ws.tabs.map(t => t.name)")]
    assert names[:5] == ["Map", "Navigation check", "Sensors", "Guidance", "Control"] and names[-1] == "6-DOF on its own", names
    objs = S(pg, "s.ws.tabs[0].plots.flatMap(p => (p.objects || []).map(o => o.name))")
    assert {model, "ins", "ekf", "wp", "target"} <= set(objs) and "gps" not in objs, objs
    plot = S(pg, "s.ws.tabs[0].plots.find(p => p.objects?.length)")
    by = {o["id"]: o["name"] for o in plot["objects"]}
    # WA-6: the bottom line over the map - the largest text; the black button goes on by what was found
    pg.locator(".run-answer[data-step=map]").wait_for(timeout=30000)
    said = re.sub("[\u2066-\u2069]", "", pg.locator(".run-answer").inner_text())
    assert "ends 12 m from the target, still closing" in said and "ins was off by up to 26 m, at 200 s" in said, said
    assert "took waypoint 3 for reached (2.5 m) when it was 150 m away" in said, said
    assert pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.ra-head')).fontSize)") >= 23
    pg.locator(".ra-next", has_text="navigation").click()
    pg.locator(".run-answer[data-step=navigation]").wait_for()
    assert (by.get(plot.get("primaryObject")), by.get((plot.get("relatedObjects") or [None])[0])) == (model, "ins"), plot


def test_any_recording_says_what_stands_out_and_shows_it(drawn):
    """WA-8: nothing about this file is known to the app - a level lost for a second is found, said and shown."""
    pg = drawn
    r = np.random.default_rng(9)
    t = np.arange(0, 200, 0.05)
    p = 6 + r.normal(0, 0.02, t.size)
    p[(t > 130) & (t < 131.5)] -= 2
    np.savetxt(os.path.join(pg.env["data"], "any_rig.csv"), np.c_[t, r.normal(0, 1, t.size), np.cumsum(r.normal(0, 0.1, t.size)), p], delimiter=",", header="time,q1,q2,line_7", comments="", fmt="%.4f")
    open_files(pg, "any_rig.csv", clear=False)
    pg.locator(".run-answer[data-step=look]").wait_for(timeout=30000)
    said = re.sub("[\u2066-\u2069]", "", pg.locator(".run-answer").inner_text())
    assert "line_7 went from " in said and "s and came back, at 130" in said and "Looked at 3 of 3 signals" in said, said
    pg.locator(".ra-next").click()
    pg.wait_for_function("(() => { const s = window.__sv.state(), c = s.cursor; return c.on && Math.abs(c.t1 - 130) < 0.2; })()")
    assert S(pg, "s.ws.tabs.find(t => t.id === s.ws.activeTab).plots.some(p => p.signals.some(x => x.sig.endsWith('/line_7')))")


def test_another_file_opens_as_a_quick_look_and_settings_bring_the_empty_plot_back(drawn):
    pg = drawn
    _run(os.path.join(pg.env["data"], "plain.csv"), 0.0, 0.05, 0.0)
    open_files(pg, "plain.csv", clear=False)
    pg.wait_for_function("window.__sv.state().ws.tabs.flatMap(t => t.plots).some(p => p.signals.length)", timeout=30000)
    pg.locator(".topbar button[aria-label='Settings'], .topbar button[title^='Settings']").first.click()
    pg.locator(".set-open-view button", has_text="Empty plot").click()
    pg.wait_for_timeout(1200)
    assert pg.evaluate("fetch('/api/settings').then(r => r.json()).then(r => r.settings['sv3.openView'])") == "empty"
