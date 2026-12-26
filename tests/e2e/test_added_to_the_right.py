"""GEN round 5: with the cursor on, a difference put on the right axis of a drawn plot replaced the plot by "This plot could not be drawn"
(Cannot read properties of undefined (reading 'ori')): its value at the cursor came before its samples, and was drawn on an axis the
plot was not built with yet.

    python -m pytest tests/e2e/test_added_to_the_right.py -q
"""
import os
import time

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg  # noqa: E402,F401


def test_a_signal_added_to_the_right_axis_with_the_cursor_on(pg):
    t = np.arange(0, 20, 0.01)
    np.savetxt(os.path.join(pg.env["data"], "right.csv"), np.c_[t, 20 * np.sin(t), 20 * np.sin(t - 0.1), 0.3 * np.cos(t)], delimiter=",", header="time,a,b,d", comments="", fmt="%.5f")
    open_files(pg, "right.csv", clear=False)
    rid = S(pg, "s.runs[0].id")
    line = "(id, axis) => ({sig: id, color: '#0072b2', width: 1.5, scale: 1, offset: 0, axis})"
    pg.evaluate("""(rid) => { const line = %s; window.__sv.state().commit((ws) => { const t = ws.tabs.find(t => t.id === ws.activeTab), p = t.plots[0];
        p.mode = 'time'; p.signals = [line(rid + '/a'), line(rid + '/b')]; return ws; }); }""" % line, rid)
    pg.wait_for_selector(".uplot canvas")
    pg.evaluate("() => window.__sv.setState({ cursor: { on: true, dual: false, t1: 7.3, t2: null } })")
    pg.wait_for_function("(id) => window.__sv.state().cvals[id]?.[0] != null", arg=rid + "/b", timeout=20000)

    def late(route):                                     # the samples come after the value at the cursor
        time.sleep(1.5)
        route.continue_()
    pg.route("**/api/data", late)
    pg.evaluate("""(rid) => { const line = %s; window.__sv.state().commit((ws) => { const t = ws.tabs.find(t => t.id === ws.activeTab);
        t.plots[0].signals.push(line(rid + '/d', 'right')); return ws; }); }""" % line, rid)
    pg.wait_for_function("(id) => window.__sv.state().cvals[id]?.[0] != null", arg=rid + "/d", timeout=20000)
    pg.wait_for_timeout(2500)
    said = pg.locator(".app").inner_text()
    assert "could not be drawn" not in said, said[said.find("could not be drawn") - 20:][:200]
    assert pg.locator(".uplot .u-axis").count() == 3     # time, left, and its own on the right
