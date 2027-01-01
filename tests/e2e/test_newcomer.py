"""NC (2026-12-25): what a pump engineer who had never seen the app met with a file of his own - dates as Excel writes them,
a row of units, a temperature in C and one in F, a vibration sensor that froze. One recording, the whole walk.

    python -m pytest tests/e2e/test_newcomer.py -q
"""
import os
import re
from datetime import datetime, timezone

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import S, env, open_files, pg  # noqa: E402,F401
from test_open_drawn import drawn  # noqa: E402,F401

T0, N = 1793697300, 3600                                     # 2026-11-03 09:15:00, two samples a second


def bench(path):
    r = np.random.default_rng(7)
    k = np.arange(N)
    p, q, base = 6.19 + r.normal(0, 0.03, N), 41 + r.normal(0, 0.5, N), 38 + 3.4 * k / N
    p[1979:1991] -= 1.9
    q[1979:1991] -= 9
    vib = 0.8 + r.normal(0, 0.1, N)
    vib[2600:] = 0.821
    cols = [p, q, base + r.normal(0, 0.15, N), (base - 0.4 + r.normal(0, 0.15, N)) * 1.8 + 32, vib, np.where(k < 1800, 1450, 1750) + np.round(r.normal(0, 3, N))]
    with open(path, "w", encoding="utf-8") as f:
        f.write("Time,Pressure,Flow,Temp in,Temp out,Vibration,Speed\n,bar,l/min,C,F,g,rpm\n")
        for i in range(N):
            t = datetime.fromtimestamp(T0 + i * 0.5, timezone.utc).strftime("%d/%m/%Y %H:%M:%S.%f")[:-5]
            f.write(t + "," + ",".join("%.3f" % c[i] for c in cols) + "\n")


@pytest.fixture()
def pump(drawn):
    pg = drawn
    bench(os.path.join(pg.env["data"], "pump test.csv"))
    open_files(pg, "pump test.csv", clear=False)
    pg.locator(".run-answer[data-step=look]").wait_for(timeout=30000)
    return pg


def no_raw_clock(text):
    assert not re.search(r"17936\d\d\d\d\d|1\.79\d?e", text), re.search(r".{30}(17936|1\.79).{20}", text, re.S)


def test_the_line_and_the_checks_say_all_of_it_in_clock_time(pump):
    pg = pump
    said = plain(pg.locator(".run-answer").inner_text())
    assert "Vibration held 0.821 g and never moved again" in said and "from 09:36:40 to the end of the recording (500 s)" in said, said
    assert "for 6 s and came back, at 09:31:29.5. At the same time: Flow out of its level" in said, said      # the first sample that is down
    no_raw_clock(said)
    assert "Speed went from 1450 to 1750 rpm at 09:30:00" in said and "Temp in (C) and Temp out (F) are one quantity in two units" in said
    assert "Looked at 6 of 6 signals" in said and "Not looked for: a slow drift" in said
    pg.evaluate("window.__sv.setState({ panel: 'log', panelChosen: true })")
    pg.wait_for_selector(".checks[data-checks-ready='1']")
    txt = plain(pg.locator(".checks").inner_text())
    no_raw_clock(txt)
    assert "2 findings" in txt and "At the same moment: Flow" in txt and "09:31:29.5–09:31:35.5" in txt, txt
    assert "Vibration held 0.821 g and never moved again" in txt and "Not looked for: a slow drift" in txt and "went from 1,450 to 1,750 at 09:30:00" in txt, txt
    assert pg.locator(".ov-checks").get_attribute("data-found") == "2"
    # one press on a finding: the average before, during and after it
    pg.locator(".card[data-flag=dip] .chk-ba").click()
    pg.wait_for_function("(document.querySelector('.ba-table tbody tr')?.innerText || '').match(/6\\.[12]\\d*/)")
    row = pg.locator(".ba-table tbody tr", has_text="Pressure").inner_text().split()
    assert [round(float(v), 1) for v in row[1:4]] == [6.2, 4.4, 6.2], row              # (the span's two ends stand on the edges)
    no_raw_clock(pg.locator(".inspector").inner_text())


def test_the_boxes_the_question_and_the_note(pump):
    pg = pump
    pg.evaluate(f"window.__sv.setState({{ inspectorOpen: true, cursor: {{ on: true, dual: true, t1: {T0 + 989.5}, t2: {T0 + 1302.46}, active: 1 }} }})")
    box = pg.get_by_label("T1", exact=True)
    assert box.input_value() == "09:31:29.5"
    box.fill("09:15:00")
    box.press("Enter")
    pg.wait_for_function(f"window.__sv.state().cursor.t1 === {T0}")
    box.fill("a quarter past")
    box.press("Enter")
    assert "write it like 09:" in pg.locator(".moment-err").inner_text()
    box.fill("09:31:29.5")
    box.press("Enter")
    pg.wait_for_function(f"window.__sv.state().cursor.t1 === {T0 + 989.5}")
    # What changed? says the stretch it is about, and a drift that only goes on is not a change
    pg.evaluate("window.__sv.setState({ panel: 'investigate', panelChosen: true })")
    ask = pg.locator(".investigate .inv-wc")
    assert plain(ask.inner_text()) == "What changed, 09:31:29.5 – 09:36:42.46?" or "09:31:29.5 – 09:36:42" in ask.inner_text()
    ask.click()
    pg.wait_for_selector(".wc-section .wc-tally", timeout=30000)
    assert "What changed between 09:31:29.5 and 09:36:42" in pg.inner_text(".wc-head h3")
    said = plain(pg.locator(".wc-section").inner_text())
    no_raw_clock(said)
    assert "likeliest to matter: Temp" not in said, said
    # a note at the cursor is at one moment, with two cursors on the screen too
    pg.evaluate(f"window.__sv.setState({{ panel: 'data', whatChanged: null, cursor: {{ on: true, dual: true, t1: {T0 + 989.5}, t2: {T0 + 1302.5}, active: 1 }} }})")
    pg.keyboard.press("n")
    assert "At 09:31:29.5" in plain(pg.locator(".dialog").inner_text())
    pg.locator(".dialog textarea, .dialog input").first.fill("valve opened")
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_function("(window.__sv.state().ws.notes || []).length === 1")
    note = S(pg, "s.ws.notes[0]")
    assert note["t"] == T0 + 989.5 and "t2" not in note


def test_a_unit_of_its_own_row_is_converted_and_the_axis_says_it(pump):
    pg = pump
    rid = S(pg, "s.runs[0].id")
    pg.evaluate(f"window.__sv.setState({{ transformTargets: ['{rid}/Temp out'] }})")
    pg.wait_for_selector(".tf-dialog")
    opts = pg.locator(".tf-units select option").all_inner_texts()
    assert opts == ["From F to…", "°F → °C", "°F → K"], opts
    at = pg.locator(".tf-dialog .btn.primary").bounding_box()["y"]
    pg.locator(".tf-units select").select_option(index=1)
    assert "Converted" in pg.locator(".tf-conv").inner_text() and pg.locator(".tf-dialog .btn.primary").bounding_box()["y"] == at
    # the axis' name is drawn on the canvas: what the chart writes is read as it writes it
    pg.evaluate("""(() => { window.__said = []; const f = CanvasRenderingContext2D.prototype.fillText;
      CanvasRenderingContext2D.prototype.fillText = function (s, ...a) { window.__said.push(String(s)); return f.call(this, s, ...a); }; })()""")
    pg.locator(".tf-dialog .btn.primary").click()
    pg.wait_for_function("window.__said.includes('°C')")
    pg.wait_for_function("!(document.querySelector('.run-answer')?.innerText || '').includes('Temp out')")
