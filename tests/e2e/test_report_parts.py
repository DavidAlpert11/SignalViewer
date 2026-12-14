"""RE2: the report's ready-made parts - the library beside the text shows what the open files have (commanded /
measured pairs, objects with the guessed reference, states, files to compare), a ready report is one click and is
made of parts, each part one click; a table pasted from Word and a picture go into the text and stay in the
session; a report kept as the user's own template comes back. On the demo recordings (examples/report_demo).

    python -m pytest tests/e2e/test_report_parts.py -q
"""
import base64
import os
import shutil

import pytest

pw = pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg  # noqa: E402,F401
from test_report_doc import preview_has  # noqa: E402

DEMO = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "report_demo")
SHOT = os.environ.get("SV_SHOTS")             # a folder: pictures of the screen for the owner (not needed by the test)
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGP4z8DAwMDAwMDAwMDAAAANBAEAv0WzLwAAAABJRU5ErkJggg==")


def shot(pg, name):
    if SHOT:
        os.makedirs(SHOT, exist_ok=True)
        pg.screenshot(path=os.path.join(SHOT, name))


def committed(pg, *parts, timeout=15000):
    pg.wait_for_function("ps => ps.every(p => (window.__sv.state().ws.report?.doc?.text || '').includes(p))", arg=list(parts), timeout=timeout)


@pytest.fixture()
def demo(pg):
    for f in ("mission_ref.csv", "mission_gust.csv"):
        shutil.copy(os.path.join(DEMO, f), os.path.join(pg.env["data"], f))
    open_files(pg, "mission_ref.csv", "mission_gust.csv")
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd-parts .rd-cat-tracking")
    return pg


def test_a_ready_report_made_of_parts(demo):
    pg = demo
    lib = pg.locator(".rd-parts")
    assert "8 pairs found" in lib.locator(".rd-cat-tracking summary").inner_text()
    assert "6 objects" in lib.locator(".rd-cat-navigation summary").inner_text()
    assert "2 files open" in lib.locator(".rd-cat-compare summary").inner_text()
    ref = lib.locator(".rd-cat-navigation select")
    assert "guessed" in ref.locator("option:checked").inner_text()          # the truth guessed as the reference
    lib.locator(".rd-ready .rd-lib-item", has_text="Automatic report").click()
    committed(pg, "[[bottomline]]", "[[verdicts]]", "[[tracking]]", "[[navigation]]", "[[states]]", "[[moments | quiet]]", "[[differences]]")
    preview_has(pg, "Automatic - not reviewed", "Checked against:", "commanded / measured pairs", "Navigation errors against", "mission.phase",
                "The central region of the change: 141.0", "First to diverge", 'class="plot',
                "At a glance:", 'id="h-commanded-vs-actual"', "The tracks on the map",
                "Δnorth - Position error [m]")
    shot(pg, "re2_ready_report.png")
    # a part at the caret: one pair's tracking, after the title
    ed = pg.locator(".rd-text")
    ed.click()
    pg.evaluate("() => { const e = document.querySelector('.rd-text'); const i = e.value.indexOf('\\n') + 1; e.setSelectionRange(i, i); }")
    lib.locator(".rd-cat-tracking .rd-lib-item", has_text="ctrl.roll [deg] ← ").click()
    committed(pg, "[[tracking ctrl.roll | top 1]]")
    # the baseline changed: the part is written with it
    lib.locator(".rd-cat-compare select").select_option("mission_gust.csv")
    lib.locator(".rd-cat-compare .rd-lib-item", has_text="tables only").click()
    committed(pg, "[[differences | base mission_gust.csv, table]]")
    # TR18: the top N and the change tolerance - Settings' defaults in the fields, changed here for this report
    pg.evaluate("() => window.__sv.setState({ diffTop: 9 })")
    pg.wait_for_function("() => document.querySelector('.rd-diff-top input')?.value === '9'")
    lib.locator(".rd-diff-top input").fill("3")
    lib.locator(".rd-diff-small input").fill("5")
    lib.locator(".rd-cat-compare .rd-lib-item", has_text="Main differences").click()
    committed(pg, "[[differences | base mission_gust.csv, top 3, small 5%]]")
    preview_has(pg, "the same (under 5 % of how much each moves)")


def test_paste_a_word_table_and_a_picture_and_keep_a_report_template(demo):
    pg = demo
    pg.locator(".rd-text").fill("# Bench\n\n")
    pg.locator(".rd-text").click()
    pg.keyboard.press("Control+End")
    # what Word puts on the clipboard: a table with a merged cell and Hebrew
    html = ("<html><body><p class=MsoNormal><b>Results</b></p><table><tr><td><b>Run</b></td><td>תוצאה</td><td>Max</td></tr>"
            "<tr><td rowspan=2>A</td><td>עבר</td><td>12.5</td></tr><tr><td>נכשל</td><td>9</td></tr></table></body></html>")
    pg.evaluate("""h => { const dt = new DataTransfer(); dt.setData('text/html', h); dt.setData('text/plain', 'Run תוצאה Max');
        document.querySelector('.rd-text').dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); }""", html)
    committed(pg, "**Results**", "| **Run** | תוצאה | Max |", "| A | עבר | 12.5 |", "| A | נכשל | 9 |")
    # a picture from a file: kept in the session, written asset:<id>, drawn in the page
    pg.locator(".rd-editor input[type=file]").set_input_files({"name": "rig.png", "mimeType": "image/png", "buffer": PNG})
    pg.wait_for_function("() => Object.keys(window.__sv.state().ws.report?.assets || {}).length === 1", timeout=10000)
    committed(pg, "![rig](asset:")
    preview_has(pg, "data:image/png;base64,", "<table")
    shot(pg, "re2_paste.png")
    # the user's own report template, offered again
    pg.locator(".rd-save-mine").click()
    pg.locator(".dialog input").fill("Bench report")
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_selector(".rd-mine .rd-lib-item:has-text('Bench report')")
    # my own part: the selected text kept under a name, one click into the text again
    pg.evaluate("() => { const e = document.querySelector('.rd-text'); const i = e.value.indexOf('**Results**'); e.focus(); e.setSelectionRange(i, i + 11); }")
    pg.locator(".rd-save-part").click()
    pg.locator(".dialog input").fill("Results line")
    pg.locator(".dialog .btn.primary").click()
    item = pg.locator(".rd-cat-mine .rd-lib-item", has_text="Results line")
    item.wait_for()
    n = pg.evaluate("() => (window.__sv.state().ws.report.doc.text.match(/\\*\\*Results\\*\\*/g) || []).length")
    pg.evaluate("() => { const e = document.querySelector('.rd-text'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); }")
    item.click()                                   # (with text selected the part replaces it, as any insert)
    pg.wait_for_function("n => (window.__sv.state().ws.report.doc.text.match(/\\*\\*Results\\*\\*/g) || []).length === n + 1", arg=n, timeout=10000)
    assert S(pg, "s.ws.report.assets") and len(S(pg, "Object.keys(s.ws.report.assets)")) == 1
    # REV B1: my templates and parts to a file, deleted here, back from the file
    from test_features import goto_folder, save_as
    pg.locator(".rd-lib-export").click()
    save_as(pg, "my_library")
    lib = os.path.join(pg.env["out"], "my_library.json")
    pg.wait_for_function("() => [...document.querySelectorAll('.toast')].some(t => t.innerText.includes('my_library.json'))", timeout=10000)
    assert os.path.isfile(lib)
    pg.locator(".rd-mine:has-text('Bench report') .rd-mine-del").click()
    pg.locator(".rd-cat-mine .rd-mine:has-text('Results line') .rd-mine-del").click()
    pg.wait_for_function("() => !document.querySelector('.rd-mine .rd-lib-item')")
    pg.locator(".rd-lib-import").click()
    goto_folder(pg, pg.env["out"])
    pg.locator(".dialog .dialog-body .fs-row", has_text="my_library.json").first.click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_selector(".rd-mine .rd-lib-item:has-text('Bench report')")
    pg.wait_for_selector(".rd-cat-mine .rd-lib-item:has-text('Results line')")


def test_the_report_demo_example_opens_its_written_report(pg):
    """EX: the welcome card *a report and its template* - the two runs on their layout, the report already written with
    it (from the parts that fit them) but not on screen before the click; the line's first step opens it on the Report
    screen, filled from the two recordings. (Keeping it as a template and the Sweeps table: test_report_templates.py.)"""
    from test_features import open_example
    open_example(pg, "reportDemo")
    pg.wait_for_selector(".demo-guide[data-demo=reportDemo] .demo-next", timeout=30000)
    assert S(pg, "s.panel") != "report"                                               # nothing shown before the click
    assert S(pg, "s.ws.report.doc.text").startswith("# Test mission: two runs, one report")
    pg.locator(".demo-guide .demo-next").click()                                       # 1: read the report
    pg.wait_for_selector(".rd .rd-text", timeout=30000)
    pg.wait_for_selector(".rd .demo-guide[data-step='2'] .demo-next")
    committed(pg, "**The answer:**", "[[requirements]]", "[[tracking]]", "[[navigation]]", "[[differences]]", timeout=30000)
    preview_has(pg, "The central region of the change", "commanded / measured pairs")
    # [[requirements]]: each run judged by the requirements file beside it - the verdict's table names the requirements
    preview_has(pg, "Bank angle at most 25 deg", "Cruise speed 15 - 27 m/s")


def test_the_editors_tools_one_row_and_one_undo(pg):
    """UR12 (2026-11-29): the editor had a second ↶ ↷ beside the top row's, and its tools wrapped ("?" alone on a row).
    Now one row - those past its width in its ⋯ - and undo is the top row's (Ctrl+Z in the text)."""
    open_files(pg, "run_a.csv")
    pg.click("nav.areas button[data-area=report]")
    pg.wait_for_selector(".rd-toolbar .rd-tool")
    assert pg.locator(".rd-toolbar [aria-label='Undo'], .rd-toolbar .rd-undo, .rd-toolbar .rd-redo").count() == 0
    for w in (1411, 1024):
        pg.set_viewport_size({"width": w, "height": 800})
        pg.wait_for_timeout(300)
        tools = pg.locator(".rd-toolbar > .rd-tool")
        tops = {round(tools.nth(i).bounding_box()["y"]) for i in range(tools.count())}
        assert len(tops) == 1, (w, tops)
    more = pg.locator(".rd-tool-more")
    if more.count():                                                    # narrow: the rest in its menu, still at hand
        more.click()
        assert pg.locator(".menu.ctx button").count() >= 1
        pg.keyboard.press("Escape")
    # UR21: what is put into the text is one Insert ▾ menu in words, first on the row (never cut into the ⋯)
    pg.set_viewport_size({"width": 1411, "height": 800})
    for glyph in ("↧", "⇥", "∑", "TeX", "<!>"):
        assert pg.locator(".rd-toolbar > .rd-tool", has_text=glyph).count() == 0, glyph
    pg.locator(".rd-toolbar .rd-insert").click()
    words = pg.locator(".menu.ctx button").all_inner_texts()
    assert any("Table" in w for w in words) and any("Page break" in w for w in words) and any("Comment" in w for w in words)
    pg.locator(".menu.ctx button", has_text="Page break").click()
    pg.wait_for_function("(document.querySelector('.rd-editor textarea')?.value || '').includes('\\\\newpage')")


def test_from_sweeps_the_sweeps_report_is_offered_first(pg):
    """R48-C8: the Report opened from Sweeps with a table open, on the report nobody wrote, offers the Sweeps report
    in one click (one Undo back); Recordings' tool rail is not beside the Report; a report already written is kept."""
    from test_features import open_example
    from test_sweeps_flow import _idle
    open_example(pg, "sweepTable")
    pg.wait_for_selector(".sw-study-wrap", timeout=30000)
    _idle(pg)
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    assert not pg.locator("nav.rail").is_visible()                       # the rail's tools do not act on a report
    pg.locator(".rd-start-sweeps").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[sweep]]')")
    preview_has(pg, "parameter sets hold")                               # R48-C1: the answer in words
    pg.locator(".rd-text").press("Tab")
    pg.evaluate("() => window.__sv.state().undo()")                       # one Undo: the empty report again
    pg.wait_for_function("!(window.__sv.state().ws.report?.doc?.text || '').includes('[[sweep]]')")
    pg.locator(".rd-text").fill("# Mine\n\nMy own words.")
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('My own words')", timeout=10000)
    assert pg.locator(".rd-start-sweeps").count() == 0                    # a report written is never replaced
    pg.locator(".areas .area-btn", has_text="Recordings").click()
    pg.wait_for_selector("nav.rail", state="visible")                    # back in Recordings: its rail


def test_a_saved_report_keeps_chart_text_readable_at_420(pg):
    """R48-H1: at 420 px a live chart of the saved page is not shrunk to 4 px text: it keeps its minimum width and
    scrolls inside its own box; the page itself does not scroll sideways."""
    page = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "sweeps", "payload_transfer_report.html"))
    pg.set_viewport_size({"width": 420, "height": 800})
    pg.goto("file://" + page)
    r = pg.evaluate("""() => { const s = document.querySelector('.svl svg'); const b = s.parentElement;
        return {w: s.getBoundingClientRect().width, vb: s.viewBox.baseVal.width, box: b.clientWidth,
                sw: document.documentElement.scrollWidth, iw: innerWidth, scrolls: b.scrollWidth > b.clientWidth}; }""")
    assert r["w"] >= r["vb"] - 1                      # at least 1 px per point: a 10 pt label is 10 px
    assert r["sw"] <= r["iw"]


def test_the_automatic_report_of_a_general_recording(pg):
    """1.50 (owner: "how it looks on a general recording, not only ArduPilot"): a pump's bench run with its checks
    file - the automatic report has the verdict against the requirements, the app's own check, every signal plotted,
    each signal's mean in each phase, and What to look at names the pressure burst the spike rule now finds."""
    bench = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "bench")
    for f in ("pump_run_07.parquet", "checks.json"):
        shutil.copy(os.path.join(bench, f), os.path.join(pg.env["data"], f))
    open_files(pg, "pump_run_07.parquet")
    pg.locator(".areas button[data-area=report]").click()
    lib = pg.locator(".rd-parts")
    lib.locator(".rd-ready .rd-lib-item", has_text="Automatic report").click()
    committed(pg, "[[bottomline]]", "[[requirements | failures, plots]]", "[[overview]]", "[[health | quiet]]", "[[states]]", "[[moments | quiet]]")
    text = S(pg, "s.ws.report.doc.text")      # spec ★ B: the verdict, the results, method, the observations, the statistics last
    assert text.index("[[bottomline]]") < text.index("[[requirements | failures, plots]]") < text.index("[[health | quiet]]") < text.index("[[overview]]") and "[[chain" not in text
    preview_has(pg, "Failed:", "Pressure below 16 bar", "Evidence: ",
                "Each signal's mean in each state of Phase", "STEADY", "Pressure [bar] spike")
    h = S(pg, "s.reportPreviewHtml")
    assert h.count('class="plot') >= 7                               # RPM, flow, pressure, current, temperature, vibration + the phase
    shot(pg, "auto_general.png")
    if SHOT:
        with open(os.path.join(SHOT, "auto_general.html"), "w", encoding="utf-8") as fh:
            fh.write(h)


def test_the_automatic_check_of_a_flight_log_in_the_report(pg):
    """1.50: [[health]] - the Checks panel's findings in the report's text, and in What to look at."""
    shutil.copy(os.path.join(os.path.dirname(__file__), "..", "..", "examples", "copter_flight.bin"), os.path.join(pg.env["data"], "copter_flight.bin"))
    open_files(pg, "copter_flight.bin")
    pg.locator(".areas button[data-area=report]").click()
    lib = pg.locator(".rd-parts")
    lib.locator(".rd-cat-summary .rd-lib-item", has_text="The automatic check").click()
    committed(pg, "[[health]]")
    pg.evaluate("() => window.__sv.state().commit(w => { w.report.doc.text = '# T\\n\\n[[summary]]\\n\\n' + w.report.doc.text; return w; })")
    preview_has(pg, "Vibration above 30", "accelerometer clipping events", "GPS kept its 3D fix", "⚠ 138.4 – 140.4 s", "Finding")
    if SHOT:
        with open(os.path.join(SHOT, "health_copter.html"), "w", encoding="utf-8") as fh:
            fh.write(S(pg, "s.reportPreviewHtml"))


def test_several_runs_what_sets_the_different_ones_apart(pg):
    """1.50 (owner: "why is a result different in some of the runs - what characterises those runs"): ten flights open,
    the ready report *Several runs* puts them side by side and finds a split by itself; a result written with a rule
    names the runs, and what else is different in exactly those runs - a signal's name with brackets in the part."""
    folder = os.path.join(os.path.dirname(__file__), "..", "..", "examples", "folder_of_flights")
    names = sorted(f for f in os.listdir(folder) if f.endswith(".bin"))
    for f in names:
        shutil.copy(os.path.join(folder, f), os.path.join(pg.env["data"], f))
    open_files(pg, *names)
    pg.locator(".areas button[data-area=report]").click()
    lib = pg.locator(".rd-parts")
    lib.locator(".rd-ready .rd-lib-item", has_text="Several runs").click()
    committed(pg, "[[bottomline]]", "[[campaign]]", "[[runs]]", "[[runs why]]", "[[differences]]", "[[campaign cpk]]")
    preview_has(pg, "Across the runs", "10 runs, 6 checks", "The runs side by side", "10 runs, ", "stands apart from the other runs", "What sets the different runs apart",
                "splits the runs most clearly", "by luck")
    pg.evaluate("() => window.__sv.state().commit(w => { w.report.doc.text = '# T\\n\\n[[summary]]\\n\\n[[runs mean VIBE[0].VibeZ > 20 | pattern {vehicle}_{date}]]\\n'; return w; })")
    preview_has(pg, "The different ones are where mean VIBE[0].VibeZ [m/s/s] &gt; 20", "3 of the 10 runs", "X8-A_2026-10-07.bin",
                "The different runs", "VIBE[0].VibeX [m/s/s] · mean", "● different", "is different in 3 of 10 runs")
    h = S(pg, "s.reportPreviewHtml")
    assert 'class="field-err"' not in h and h.count('class="plot') >= 2
    shot(pg, "runs_why.png")
    if SHOT:
        with open(os.path.join(SHOT, "runs_why.html"), "w", encoding="utf-8") as fh:
            fh.write(h)


def test_a_report_in_the_other_language_says_its_parts_follow_it(demo):
    """Review D-8: the app in English, the report in Hebrew - one line says the parts are in the report's language."""
    pg = demo
    assert pg.locator(".rd-lang-hint").count() == 0
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.report = { ...(ws.report || {}), lang: 'he' }; return ws; })")
    pg.locator(".rd-lang-hint", has_text="the report's language (עברית)").wait_for()


def test_a_lab_sheet_is_a_ready_report(demo):
    """Lecturer review 4: *Lab sheet* writes the question, an empty answer and the requirements."""
    pg = demo
    pg.locator(".rd-parts .rd-ready .rd-lib-item", has_text="Lab sheet").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').startsWith('# Lab sheet')")
    text = pg.evaluate("window.__sv.state().ws.report.doc.text")
    assert "## Your answer" in text and "[[requirements]]" in text and "[[tracking]]" in text
