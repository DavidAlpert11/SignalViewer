"""D7: one Checks view for any file (limits, data quality, a log's health check as tinted cards under one
verdict), F1 The file (the structure, values at the cursor, click to plot) and F3 a run's parameters with
two runs compared - on CSV files, no flight log needed."""
import os
import re

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import ask, env, open_example, open_files, pg, S, set_language  # noqa: E402,F401


def _write(d, name, gain, gap=False):
    t = np.arange(0, 20, 0.05)
    if gap:
        t = t[(t < 8) | (t > 11)]
    cols = np.column_stack([t, np.full_like(t, gain), np.sin(t) * 10, np.cos(t)])
    np.savetxt(os.path.join(d, name), cols, delimiter=",", header="Time,Gain,Engine_rpm [1/min],Engine_temp", comments="", fmt="%.6g")


def test_checks_file_and_parameters_for_csv_runs(pg):
    _write(pg.env["data"], "bench_run_1.csv", 0.5, gap=True)
    _write(pg.env["data"], "bench_run_2.csv", 0.8)
    open_files(pg, "bench_run_1.csv", "bench_run_2.csv")
    rid = S(pg, "s.runs.find(r => r.name.includes('bench_run_1')).id")
    # a limit on a plotted signal of run 1: it fails (sin * 10 leaves -5 … 5)
    pg.evaluate(f"""window.__sv.state().commit((ws) => {{ const t = ws.tabs.find(x => x.id === ws.activeTab);
        t.plots[0].signals = [{{ sig: '{rid}/Engine_rpm [1/min]', color: '#888', width: 1.5, scale: 1, offset: 0, limits: {{ lo: -5, hi: 5 }} }}];
        return ws; }})""")
    # OR-N1: the Checks button counts what the strip says (a failed limit: red)
    pg.wait_for_selector(".rail [data-testid=checks-mark].error", timeout=20000)
    pg.locator(".rail button[aria-label='Checks']").click()
    panel = pg.locator("aside.log-panel")
    panel.locator("select").first.select_option(rid)
    pg.wait_for_selector("aside.log-panel .checks[data-checks-ready='1']", timeout=20000)
    # the verdict first; a failed limit is a red card, the gap a data-quality card
    assert panel.locator("[data-testid=checks-verdict]").inner_text().startswith("✖ FAIL - 1 of ")
    lim = panel.locator(".card.bad[data-limit='Engine_rpm [1/min]']")
    assert "outside -5 … 5" in lim.inner_text()
    assert panel.locator(".card.warn[data-quality]").count() >= 1
    lim.locator(".pchange.span").first.click()                                  # a span: shown whole
    pg.wait_for_function("window.__sv.state().cursor.on")
    # The file: the Engine group (a column prefix), its gap, its columns with units; a click plots one
    panel.locator(".log-tabs [data-tab=file]").click()
    eng = panel.locator("tr.fv-group[data-group='Engine']")
    eng.wait_for()
    assert "⚠" in eng.inner_text()                                             # the 3 s hole
    eng.locator("button").click()
    col = panel.locator("tr.fv-col[data-column='Engine_temp']")
    assert col.count() == 1
    n0 = S(pg, "s.ws.tabs.find(x => x.id === s.ws.activeTab).plots.flatMap(p => p.signals).length")
    col.locator("button").click()
    pg.wait_for_function(f"window.__sv.state().ws.tabs.find(x => x.id === window.__sv.state().ws.activeTab).plots.flatMap(p => p.signals).length > {n0}")
    # values at the cursor
    pg.evaluate("window.__sv.setState({ cursor: { ...window.__sv.state().cursor, on: true, t1: 1.0 } })")
    pg.wait_for_function("document.querySelector(\"tr.fv-col[data-column='Engine_temp'] td:last-child\").textContent.trim() !== ''")
    # Parameters: Gain is constant (0.5), run is a file-name number; compared with run 2 only they differ
    panel.locator(".log-tabs [data-tab=params]").click()
    pg.wait_for_selector("aside.log-panel tr[data-param='Gain']")
    assert "0.5" in panel.locator("tr[data-param='Gain']").inner_text()
    panel.locator(".runparams select").select_option(index=1)
    pg.wait_for_selector("aside.log-panel tr[data-diff='Gain']")
    assert panel.locator("tr[data-diff]").count() == 2                          # Gain and run - nothing equal listed
    assert "0.8" in panel.locator("tr[data-diff='Gain']").inner_text()


def test_the_checks_file_beside_a_recording_gives_the_verdict(pg):
    """RV2 (review 2026-11-16): the pump read "Checks: 0 failed" while its checks.json fails 2 of 4 in CI. The
    checks file beside a recording now runs in the window; with nothing checked the pill says so."""
    import json, shutil
    d = pg.env["data"]
    shutil.copy(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "bench", "pump_run_07.parquet"), os.path.join(d, "pump.parquet"))
    with open(os.path.join(d, "pump.checks.json"), "w") as fh:
        json.dump({"checks": [{"name": "Temp below 85", "signal": "MotorTemp", "hi": 85}, {"signal": "Vibration", "hi": 0.5}]}, fh)
    _write(d, "plain_run.csv", 0.5, gap=True)
    open_files(pg, "plain_run.csv")
    ask(pg)
    pg.wait_for_selector(".ov-head .ov-checks")
    # US-1: with nothing declared the pill says what was found - not "0 failed", not "no limits set"
    assert pg.locator(".ov-head .ov-checks").inner_text() == "1 finding"
    open_files(pg, "pump.parquet")
    rid = S(pg, "s.runs.find(r => r.name === 'pump.parquet').id")
    pg.locator(".rail button[aria-label='Checks']").click()
    panel = pg.locator("aside.log-panel")
    panel.locator("select").first.select_option(rid)
    pg.wait_for_selector("aside.log-panel .checks[data-checks-ready='1']", timeout=20000)
    assert panel.locator("[data-testid=checks-verdict]").inner_text().startswith("✖ FAIL - 1 of ")
    sec = panel.locator("[data-checks-file='pump.checks.json']")
    assert sec.locator(".card.bad[data-check='Temp below 85']").count() == 1
    assert sec.locator(".card.ok[data-status=pass]").count() == 1
    sec.locator(".card.bad .chk-show").click()                                    # to the worst moment, the limit and the part beyond it on the signal (LEAP C)
    pg.wait_for_selector("canvas[data-answer]", state="attached")
    a, b = S(pg, "s.ws.tabs.find((x) => x.id === s.ws.activeTab).plots[0].xlim")
    assert a < 559.74 < b and "above the limit of 85" in pg.locator(".answer-bar h2").inner_text()


def test_checks_as_a_page_and_back_beside_the_plots(pg):
    """UX5.2: Checks in the one frame - beside the plots by default; its ⤢ makes it a page (the file and its sections in
    the index column, the section in the main one), remembered; a click on an event brings the plots back beside it."""
    _write(pg.env["data"], "bench_run_1.csv", 0.5, gap=True)
    open_files(pg, "bench_run_1.csv")
    pg.locator(".rail button[aria-label='Checks']").click()
    pg.wait_for_selector("aside.log-panel .log-tabs")
    pg.locator("aside.log-panel .panel-fill").click()
    pg.wait_for_selector(".page.log-panel .page-index .log-tabs.vertical")
    pg.wait_for_selector(".page.log-panel .page-main .checks[data-checks-ready='1']", timeout=20000)
    assert pg.locator(".stage .plot").count() == 0                          # the page is in the plots' place
    pg.locator(".page.log-panel .log-tabs button[data-tab='file']").click()
    pg.wait_for_selector(".page.log-panel .page-main .checks[data-checks-ready='1']", state="detached")
    assert S(pg, "s.panelFull.log") is True
    pg.locator(".page-head .panel-fill").click()                            # beside the plots again
    pg.wait_for_selector("aside.log-panel")


def test_no_green_verdict_when_nothing_was_judged(pg):
    """Review 2026-11-25 (C1): with no limits, no checks file and no health check the verdict was the green "Nothing
    outside its limits" - above a motor the app itself flagged flat at its limit. Now: grey "nothing judged" for a
    clean file; the automatic flags counted and listed when there are some."""
    import shutil
    d = pg.env["data"]
    _write(d, "clean_run.csv", 0.5)
    shutil.copy(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "investigate", "heavy_payload.csv"), os.path.join(d, "heavy.csv"))
    open_files(pg, "clean_run.csv", "heavy.csv")
    pg.locator(".rail button[aria-label='Checks']").click()
    panel = pg.locator("aside.log-panel")
    for name, tone in (("clean_run.csv", "none"), ("heavy.csv", "warning")):
        rid = S(pg, f"s.runs.find(r => r.name === '{name}').id")
        panel.locator("select").first.select_option(rid)
        pg.wait_for_function(f"(() => {{ const c = document.querySelector('aside.log-panel .checks[data-checks-ready=\"1\"]'); "
                             f"return c && document.querySelector('aside.log-panel [data-testid=checks-verdict]')?.dataset.tone === '{tone}'; }})()",
                             timeout=20000)
        verdict = panel.locator("[data-testid=checks-verdict]").inner_text()
        assert "Nothing outside its limits" not in verdict
    # CC12: heavy.csv's DesRoll / Roll pair is judged by the "any data" profile (its tracking, 30 % of the range)
    assert re.match(r"^\d+ findings?$", verdict), verdict                     # US-1: one word for what the app found
    assert "any" in panel.locator("[data-profiles]").get_attribute("data-profiles")
    assert panel.locator(".health-list .hrow.calm", has_text="Roll stays away from DesRoll").count() == 1
    # OR-N7: the finding handed over - Markdown on the clipboard for a team's tracker
    pg.context.grant_permissions(["clipboard-read", "clipboard-write"])
    panel.locator(".health-list .hrow.calm", has_text="Roll stays away from DesRoll").locator(".pchange.issue").click()
    pg.locator(".toast", has_text="on the clipboard as Markdown").wait_for(timeout=10000)
    md = pg.evaluate("navigator.clipboard.readText()")
    assert md.startswith("### Roll stays away from DesRoll") and "`heavy.csv`" in md and "**Thresholds:**" in md, md
    # OR-N2: *Not a problem here* - kept in the names file, counted apart, taken back by *Bring back*
    row = panel.locator(".health-list .hrow.calm", has_text="Roll stays away from DesRoll")
    row.locator("[data-testid=aside-here]").click()
    panel.locator("[data-testid=aside-list]").wait_for(timeout=15000)
    assert panel.locator(".health-list .hrow.warning", has_text="Roll stays away from DesRoll").count() == 1   # in the list
    assert "Set aside (1)" in panel.locator("[data-testid=aside-list] summary").inner_text()
    assert '"setAside"' in open(os.path.join(d, "heavy.names.json"), encoding="utf-8").read()
    panel.locator("[data-testid=aside-list] summary").click()
    panel.locator("[data-testid=aside-back]").click()
    panel.locator("[data-testid=aside-list]").wait_for(state="detached", timeout=15000)
    flag = panel.locator(".card[data-finding]", has_text="Motor3")       # Roll away from its command each time Motor3 stood at its limit: one finding, three places
    assert flag.count() == 1 and "Roll" in flag.first.inner_text() and flag.locator(".pchange.span").count() == 3
    flag.first.locator(".pchange.span").first.click()                                   # to its moment
    pg.wait_for_function("window.__sv.state().cursor.on && window.__sv.state().cursor.t1 > 1")


def test_a_logs_own_findings_and_the_short_events_have_names_of_their_own(pg):
    """Review 2026-11-25 (R1, round 2): on the ArduPilot example 19 automatic-flag cards ("a glitch?") came before the
    health check's 3 findings. With a health check (or a checks file) the flags come after it, three shown and "+N
    more"; the strip's chip counts the same parts as the panel."""
    open_example(pg, "ardupilot")
    pg.wait_for_function("window.__sv.state().runs.some(r => r.log)", timeout=60000)
    pg.locator(".rail button[aria-label='Checks']").click()
    pg.wait_for_selector("aside.log-panel .checks[data-checks-ready='1'], .page.log-panel .checks[data-checks-ready='1']", timeout=60000)
    checks = pg.locator(".checks[data-checks-ready='1']").first
    # GEN: what stands out is one list; the short events (a log's many spikes) are folded under a name of their own
    n, quiet = int(checks.get_attribute("data-found-n")), int(checks.get_attribute("data-quiet"))
    assert n >= 1 and quiet > 3 and checks.locator(".card[data-finding]").count() == n
    assert f"{quiet} short events, none unusual" in checks.inner_text() and not checks.locator(".chk-quiet .card").first.is_visible()
    verdict = pg.inner_text("[data-testid=checks-verdict]")
    pg.evaluate("window.__sv.setState({ demoGuide: null, panel: 'data' })")      # the strip's head, not the demo's line
    chip = pg.locator(".ov-head .ov-checks")
    chip.wait_for()
    # US-1: the pill, the verdict and the rail's mark say one number of findings
    found = chip.get_attribute("data-found")
    word = "1 finding" if n == 1 else f"{n} findings"
    assert int(found) == n and word in chip.inner_text() and word in verdict
    assert pg.locator(".rail [data-testid=checks-mark]").inner_text() == (found if int(found) < 100 else "99+")


@pytest.mark.parametrize("steps", [1, 2], ids=["the servo (.mat)", "the tank (HDF5)"])
def test_opening_a_checks_example_logs_no_console_error(pg, steps):
    """R48-G1: Checks asks the health route for a file that has nothing to judge - it answers an empty report, so the
    browser's console stays clean (it was a 404 "Failed to load resource"). EX: the servo and the tank are one example
    (*a simulation against its requirements*): its first step opens Checks on the servo, its second on the tank."""
    from test_features import open_example
    errors = []
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    open_example(pg, "servoStep")
    pg.wait_for_selector(".demo-guide[data-demo='servoStep'] .demo-next", timeout=30000)
    for k in range(steps):
        pg.locator(f".demo-guide[data-step='{k + 1}'] .demo-next").click()
        pg.wait_for_selector(f".demo-guide[data-step='{k + 2}']")
    name = ["servo_step.checks.json", "process_plant.checks.json"][steps - 1]
    pg.wait_for_selector(f"aside.log-panel .checks[data-checks-ready='1'] [data-checks-file='{name}'], aside.log-panel .checks[data-checks-ready='1'][data-checks-file='{name}']", timeout=30000)
    assert errors == [], errors


@pytest.mark.parametrize("lang", ["en", "he"])
def test_no_limits_line_opens_the_inspector_on_a_plotted_signal(pg, lang):
    """R48-G4: "No limits set" is no dead end - one button opens the Inspector (where a limit is set) on a plotted
    signal of the file; there is no second limits control in Checks."""
    if lang == "he":
        set_language(pg, "he")
    # the servo's recording opened as a file with no checks file beside it (with one, the line is not there: LEAP C), one of its signals
    # plotted, Checks beside it
    import shutil
    from test_features import goto_folder
    alone = os.path.join(pg.env["data"], "servo_alone")
    os.makedirs(alone, exist_ok=True)
    shutil.copy(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "simulation", "servo_step.mat"), alone)
    pg.keyboard.press("Control+o")
    goto_folder(pg, alone)
    pg.locator(".dialog .dialog-body .fs-row", has_text="servo_step.mat").first.click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().runs.length === 1", timeout=30000)
    pg.wait_for_function("window.__sv.state().busy === 0")
    if not S(pg, "s.ws.tabs.some(t => t.plots.some(p => p.signals.length))"):
        pg.locator(".sig", has_text="plant.pos").first.click()
        pg.wait_for_function("window.__sv.state().ws.tabs.some(t => t.plots.some(p => p.signals.length))")
    pg.evaluate("window.__sv.setState({ panel: 'log', inspectorOpen: false, selected: null })")
    pg.wait_for_selector("aside.log-panel .checks[data-checks-ready='1']", timeout=20000)
    btn = pg.locator("aside.log-panel [data-testid=chk-set-limits]")
    btn.wait_for(timeout=10000)
    assert S(pg, "s.inspectorOpen") is False and S(pg, "s.selected") is None
    btn.click()
    pg.wait_for_function("window.__sv.state().inspectorOpen && window.__sv.state().selected?.sig")
    pg.wait_for_selector(".inspector .limits", timeout=10000)
    assert pg.locator("aside.log-panel input").count() == 0 or not pg.locator("aside.log-panel .limits").count()


@pytest.mark.answers_500("/health")                      # the test's own route answers it
def test_the_automatic_check_that_did_not_run_is_said_with_try_again(pg):
    """OR-S3 / OR-S7c: when the automatic check fails (the server answers 500) Checks says so in amber with *Try again*
    - not "nothing to check"; Try again runs it again and, answered this time, the notice goes."""
    _write(pg.env["data"], "bench_run_3.csv", 0.5, gap=True)
    fail = {"on": True}
    pg.route("**/api/runs/*/health", lambda route: route.fulfill(status=500, body='{"detail":"boom"}', content_type="application/json")
             if fail["on"] else route.continue_())
    open_files(pg, "bench_run_3.csv")
    pg.locator(".rail button[aria-label='Checks']").click()
    panel = pg.locator("aside.log-panel")
    box = panel.locator("[data-testid=health-failed]")
    box.wait_for(timeout=20000)
    assert "did not run" in box.inner_text()
    fail["on"] = False
    box.locator("button", has_text="Try again").click()
    pg.wait_for_selector("aside.log-panel [data-testid=health-failed]", state="detached", timeout=20000)


def test_a_file_like_one_checked_before_says_what_changed_and_keeps_a_history(pg):
    """OR-N4 / OR-N5 / OR-N3: a recording with the same signals as one opened before is told what changed in one line
    (Compare a click away); Checks lists the recordings of its kind and marks a good run."""
    d = pg.env["data"]
    _write(d, "bench_a.csv", 0.5)
    open_files(pg, "bench_a.csv")
    ask(pg)
    pg.wait_for_function("fetch('/api/runs/' + window.__sv.state().runs[0].id + '/history').then(r => r.ok)")
    _write(d, "bench_b.csv", 2.0, gap=True)
    open_files(pg, "bench_b.csv", clear=False)
    ask(pg)
    toast = pg.locator(".toast", has_text="against bench_a.csv")
    toast.wait_for(timeout=20000)
    assert "Gain 1.5 higher" in toast.inner_text()
    pg.locator(".rail button[aria-label='Checks']").click()
    panel = pg.locator("aside.log-panel")
    rid = S(pg, "s.runs.find(r => r.name === 'bench_b.csv').id")
    panel.locator("select").first.select_option(rid)
    hist = panel.locator("[data-testid=checks-history]")
    hist.wait_for(timeout=20000)
    assert int(hist.get_attribute("data-rows")) >= 2 and "bench_a.csv" in hist.inner_text()   # (the module's other runs too)
    hist.locator("[data-testid=mark-good]").click()
    pg.wait_for_function("document.querySelector('[data-testid=mark-good]')?.getAttribute('aria-pressed') === 'true'", timeout=15000)
    assert "of 3 good runs" in hist.inner_text() or "Baseline from" in hist.inner_text()
