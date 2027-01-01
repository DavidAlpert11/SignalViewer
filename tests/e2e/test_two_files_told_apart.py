"""GEN round 4 (2026-12-25; a bench engineer who saw only the screen): two files' lines on one plot were drawn in pieces, Checks called fine what the headline
accused, a closed file left its made signals, its empty tabs and its name in the report, and a second report was put above the first.

    python -m pytest tests/e2e/test_two_files_told_apart.py -q
"""
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import edit_report, S, env, open_files, pg  # noqa: E402,F401
from test_open_drawn import _drawn  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "..", "backend", "tests"))


@pytest.fixture()
def two(pg):
    import pandas as pd
    import variants
    from test_one_step_number import _bench
    at = _bench(5, noise=0.05)[3]
    a = float(at[14])
    t, cmd, pos, _ = _bench(5, (a - 0.02, a + 3.3), 0.05)
    pd.DataFrame({"Time": t, "Arm_Command_deg": cmd, "Arm_Response_deg": pos}).to_csv(os.path.join(pg.env["data"], "arm_bench.csv"), index=False, float_format="%.5f")
    variants.faulty(2)[3].iloc[1::2].to_csv(os.path.join(pg.env["data"], "sortie.csv"), index=False, float_format="%.6f")
    _drawn(pg, "short")
    open_files(pg, "arm_bench.csv", clear=False)
    pg.wait_for_function("(document.querySelector('.run-answer')?.innerText || '').includes('Arm_Response_deg')", timeout=120000)
    return pg


def _second(pg):
    open_files(pg, "sortie.csv", clear=False)
    pg.wait_for_function("(document.querySelector('.run-answer')?.innerText || '').includes('thrust') && window.__sv.state().ws.tabs.some(t => t.check === 'actuators')", timeout=180000)
    pg.wait_for_function("document.querySelectorAll('.job').length === 0 && window.__sv.state().busy === 0", timeout=90000)
    return dict(S(pg, "s.runs.map(r => [r.name, r.id])"))


def test_checks_say_what_the_headline_says(two):
    pg = two
    rid = S(pg, "s.runs[0].id")
    pg.evaluate("(id) => window.__sv.setState({ panel: 'log', panelChosen: true, checksRun: id })", rid)
    pg.wait_for_selector(".checks[data-checks-ready='1'] .hrow", timeout=60000)
    text = pg.locator(".checks").inner_text()
    assert "follows Arm_Command_deg, except from" in text and "oscillates" not in text and "Problems" not in text, text
    assert pg.locator(".hrow.ok", has_text="Arm_Response_deg").count() == 0
    # Events: each step where the plot shows it
    pg.evaluate("window.__sv.setState({ panel: 'data' })")


def test_two_files_on_one_plot_are_whole_lines(two):
    pg = two
    ids = _second(pg)
    pg.evaluate("""([a, b]) => { const s = window.__sv.state(); s.commit((ws) => { const t = { ...structuredClone(ws.tabs[0]), id: 'tx', name: 'both', check: undefined };
        t.plots = [{ ...t.plots[0], id: 'px', mode: 'time', objects: undefined, title: '', signals: [[a, '#1f6fc4'], [b, '#d55e00']].map(([sig, color]) => ({ sig, color, width: 2, scale: 1, offset: 0 })) }]; t.rows = t.cols = 1; t.active = 0; t.fold = undefined;
        ws.tabs.push(t); ws.activeTab = 'tx'; return ws; }); }""", [ids["arm_bench.csv"] + "/Arm_Response_deg", next(x for x in S(pg, "s.runs.flatMap(r => r.signals.map(x => x.id))") if x.startswith(ids["sortie.csv"]) and x.endswith("roll"))])
    pg.wait_for_selector(".plot canvas", timeout=30000)
    pg.wait_for_timeout(4000)
    # every column between the first and the last of the line has it: no holes
    holes = pg.evaluate("""() => { const c = document.querySelector('.plot .u-wrap canvas, .plot canvas'), g = c.getContext('2d'), o = document.querySelector('.u-over').getBoundingClientRect(), b = c.getBoundingClientRect(), k = c.width / b.width;
        const x0 = Math.round((o.left - b.left) * k) + 2, w = Math.round(o.width * k) - 4, y0 = Math.round((o.top - b.top) * k), h = Math.round(o.height * k), d = g.getImageData(x0, y0, w, h).data;
        const has = []; for (let x = 0; x < w; x++) { let on = false; for (let y = 0; y < h && !on; y++) { const i = 4 * (y * w + x); on = Math.abs(d[i] - 0x1f) < 40 && Math.abs(d[i + 1] - 0x6f) < 40 && Math.abs(d[i + 2] - 0xc4) < 40; } has.push(on); }
        const a = has.indexOf(true), z = has.lastIndexOf(true); let n = 0; for (let x = a; x < z; x++) if (!has[x]) n++; return [a, z, n]; }""")
    assert holes[1] - holes[0] > 300 and holes[2] < 0.05 * (holes[1] - holes[0]), holes


def test_a_closed_file_takes_what_was_made_of_it_and_the_report_follows(two):
    pg = two
    ids = _second(pg)
    pg.wait_for_function("window.__sv.state().runs.find(r => r.format === 'derived')?.signals.length > 3", timeout=60000)
    assert pg.locator(".found-bar").get_attribute("data-run") == ids["sortie.csv"]                     # the two places that name a file name one
    n = S(pg, "s.runs.find(r => r.format === 'derived').signals.length")
    pg.locator(".areas button[data-area=report]").click()
    pg.locator(".rd-start-auto-go").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('sortie.csv')", timeout=60000)
    edit_report(pg)
    pg.locator(".rd-ready .rd-lib-item", has_text="Automatic").first.click()                          # again: it takes the first one's place
    pg.wait_for_timeout(1500)
    assert S(pg, "s.ws.report.doc.text").count("[[bottomline]]") == 1
    pg.evaluate("window.__sv.setState({ area: 'recordings', panel: 'data' })")
    pg.locator(".run-head", has_text="sortie.csv").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Close this file").click()
    pg.wait_for_function(f"!window.__sv.state().runs.some(r => r.id === '{ids['sortie.csv']}')", timeout=30000)
    pg.wait_for_function("!(window.__sv.state().runs.find(r => r.format === 'derived')?.signals.length)", timeout=30000)
    pg.wait_for_function("window.__sv.state().ws.tabs.every(t => t.plots.some(p => p.signals.length || p.objects?.length))", timeout=30000)
    # Undo, in the message: the file, its made signals and its tabs are back
    pg.locator(".toast .btn", has_text="Undo").first.click()
    pg.wait_for_function("(n) => window.__sv.state().runs.find(r => r.format === 'derived')?.signals.length === n && window.__sv.state().runs.some(r => r.name === 'sortie.csv')", arg=n, timeout=90000)
    # closed again: the report nobody wrote in is made again of what is left
    pg.locator(".run-head", has_text="sortie.csv").first.click(button="right")
    pg.locator(".menu.ctx button", has_text="Close this file").click()
    pg.wait_for_function("!window.__sv.state().runs.some(r => r.name === 'sortie.csv')", timeout=30000)
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_function("(() => { const d = window.__sv.state().ws.report.doc; return !d.text.includes('sortie') && !d.text.includes('[[comparison') && d.text.includes('arm_bench.csv'); })()", timeout=60000)
