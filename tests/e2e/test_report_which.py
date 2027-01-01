"""The report of several open recordings, on the screen: one of them can be chosen, the automatic report takes the place of the one
that was there (Undo brings it back) and covers its page while it is written, and a recording that was closed leaves it.

    python -m pytest tests/e2e/test_report_which.py -q
"""
import os
import re

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import edit_report, S, env, open_files, pg  # noqa: E402,F401

plain = lambda s: re.sub("[\u2060-\u2069]", "", s or "")                                                 # noqa: E731


def _two(pg):
    d, r = pg.env["data"], np.random.default_rng(2)
    t = np.arange(0, 120, 0.02)
    p = 6 + r.normal(0, 0.02, t.size)
    p[(t > 70) & (t < 72)] -= 2
    np.savetxt(os.path.join(d, "rig_p.csv"), np.c_[t, p, 40 + r.normal(0, 0.2, t.size)], delimiter=",", header="time,Pressure,Flow", comments="", fmt="%.4f")
    np.savetxt(os.path.join(d, "motor_q.csv"), np.c_[t, r.normal(1, 0.1, t.size), r.normal(24, 0.1, t.size)], delimiter=",", header="time,Current_A,Bus_V", comments="", fmt="%.4f")
    open_files(pg, "rig_p.csv", "motor_q.csv")
    pg.locator(".areas button[data-area=report]").click()


def _page(pg, want, timeout=90000):
    pg.wait_for_function("(w) => !window.__sv.state().reportWriting && (window.__sv.state().reportPreviewHtml || '').replace(/[\\u2060-\\u2069]/g, '').includes(w)", arg=want, timeout=timeout)
    return plain(S(pg, "s.reportPreviewHtml"))


def test_one_of_the_open_files_replaced_covered_and_undone(pg):
    _two(pg)
    pg.locator(".rd-which select").select_option(label="rig_p.csv")
    assert "rig_p.csv" in pg.locator(".rd-start-auto-go").inner_text()
    pg.click(".rd-start-auto-go")
    one = _page(pg, "Pressure went from")
    assert "motor_q" not in one and S(pg, "s.ws.report.doc.about").__len__() == 1
    # all of them: written again in its place, the old page covered until the new one is there
    pg.locator(".rd-which select").select_option("")
    pg.wait_for_selector(".rd-writing")
    assert pg.locator("iframe.rd-frame").count() == 0
    if os.environ.get("SV_SHOT"):
        pg.screenshot(path=os.path.join(os.environ["SV_SHOT"], "which_writing.png"))
    both = _page(pg, "2 recordings that hold different things")
    text = S(pg, "s.ws.report.doc.text")
    assert text.count("\n# ") == 0 and len(re.findall(r"(?m)^# ", text)) == 1 and "## motor_q.csv" in text and "No signal differs" not in both
    if os.environ.get("SV_SHOT"):
        pg.wait_for_timeout(2500)
        pg.screenshot(path=os.path.join(os.environ["SV_SHOT"], "which_both.png"))
    # the automatic report again over a text of one's own: in its place, never over it; Undo brings the text back
    mine = "# Mine\n\nwritten by hand\n"
    edit_report(pg)                                                  # read until now: the ready report was chosen to be read
    pg.locator(".rd-text").fill(mine)
    pg.wait_for_function("(t) => window.__sv.state().ws.report.doc.text === t", arg=mine)
    pg.locator(".rd-ready .rd-lib-item", has_text="Automatic report").click()
    _page(pg, "2 recordings that hold different things")
    assert "written by hand" not in S(pg, "s.ws.report.doc.text")
    pg.locator(".toast", has_text="took the place").get_by_role("button", name="Undo").click()
    pg.wait_for_function("(t) => window.__sv.state().ws.report.doc.text === t", arg=mine)
    pg.wait_for_function("(t) => document.querySelector('.rd-text').value === t", arg=mine)          # (the box is drawn a moment after the state)


def test_a_closed_file_leaves_a_report_nobody_wrote_in(pg):
    _two(pg)
    pg.click(".rd-start-auto-go")
    _page(pg, "2 recordings that hold different things")
    pg.evaluate("window.__sv.setState({ area: 'recordings', panel: null })"); pg.wait_for_selector(".rd", state="detached")             # closed while the report was not on the screen
    pg.evaluate("(async () => { const s = window.__sv.state(), r = s.runs.find((x) => x.name === 'motor_q.csv'); await fetch('/api/runs/' + r.id, { method: 'DELETE' }); const runs = (await (await fetch('/api/runs')).json()); window.__sv.setState({ runs: (runs.runs ?? runs) }); })()")
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_function("!window.__sv.state().ws.report.doc.text.includes('motor_q')", timeout=60000)
    h = _page(pg, "Pressure went from")
    assert "motor_q" not in h and 'class="field-err' not in h
