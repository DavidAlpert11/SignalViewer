"""RE1: the report written as a document - the Report button shows the editor in place of the plots; an old
session's report opens as the document its form made; [[tab.plot]] puts a plot in, {{ max(Speed) }} a value
computed on every sample; the preview, undo, a broken reference said, Add to report from a plot, the .html file.

    python -m pytest tests/e2e/test_report_doc.py -q
"""
import os
import sys

import numpy as np
import pytest

pw = pytest.importorskip("playwright.sync_api")
from test_features import menu_item, S, env, open_clear_menu, open_files, pg, report_format, save_as, sig  # noqa: E402,F401

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
from svcore.docfields import format_value  # noqa: E402

SHOT = os.environ.get("SV_SHOTS")             # a folder: pictures of the screen for the owner (not needed by the test)


def speed_max():
    t = np.arange(0, 30, 0.01)
    f = 20 + 10 * np.tanh(t - 5) - 8 * np.tanh(t - 20)
    return float(np.max(np.array([float("%.6g" % v) for v in f])))   # as the CSV holds it


def write(pg, text):
    pg.locator(".rd-text").fill(text)
    pg.wait_for_function("t => (window.__sv.state().ws.report?.doc?.text || '') === t", arg=text, timeout=10000)   # committed after the pause


def preview_has(pg, *parts, timeout=30000):
    try:
        pg.wait_for_function("ps => ps.every(p => (window.__sv.state().reportPreviewHtml || '').includes(p))", arg=list(parts), timeout=timeout)
    except Exception:
        import re
        h = S(pg, "s.reportPreviewHtml") or ""
        print("DBG missing", [p for p in parts if p not in h], re.findall(r'<span class="(?:val|field-err)"[^<]*<', h)[:5], h.count('class="plot"'))
        raise


def test_write_a_report_with_a_plot_and_a_value(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].name = 'Drive'; ws.tabs[0].plots[0].title = 'Speed'; "
                "ws.report = { title: 'Old title', intro: 'Written before 1.31', summary: '', lang: 'en', theme: 'light', scope: 'tab' }; return ws; })")
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    assert pg.locator(".plot").count() == 0                               # the report takes the stage
    text = pg.locator(".rd-text").input_value()
    assert text.startswith("# Old title\n\nWritten before 1.31\n\n[[process]]") and "[[Drive]]" in text
    assert S(pg, "s.ws.report.doc") is None                               # an old session is not changed by opening it
    preview_has(pg, "Old title", "Written before 1.31", 'class="plot"')

    want = format_value(speed_max())
    write(pg, "# Drive test\n\nTop speed **{{ max(Speed) }}** at {{ tmax(Speed) :.1f }} s.\n\n[[Drive.Speed | 0..30]]\n\n- one\n- two\n\n$v = \\frac{d}{t}$")
    preview_has(pg, f">{want}<", "<strong>", "<li", '<svg class="math"', 'class="plot"')
    if SHOT:
        pg.screenshot(path=os.path.join(SHOT, "report_screen.png"))

    # undo: one step back to the document before
    pg.locator(".rd-text").press("Tab")                                   # leave the editor (the editor's own undo stays the browser's)
    pg.evaluate("() => window.__sv.state().undo()")
    pg.wait_for_function("!window.__sv.state().ws.report.doc")               # back to the report its old form made
    pg.wait_for_function("document.querySelector('.rd-text').value.includes('[[process]]')")
    pg.evaluate("() => window.__sv.state().redo()")
    pg.wait_for_function("document.querySelector('.rd-text').value.includes('max(Speed)')")

    # a reference that cannot be filled is said - in the preview and in the head
    write(pg, "# Drive test\n\n[[Nope]] and {{ max(Nothing) }}")
    preview_has(pg, "field-err", "Nope")
    pg.wait_for_selector(".rd-problems")

    # the .html file is the page the preview showed; a ready report's prompt the writer left is in
    # neither (2026-12-25: an engineer read "Write here what was tested and why" in what he was about to send)
    write(pg, "# Drive test\n\nTop speed {{ max(Speed) }}.\n\n[[Drive.Speed]]\n\n## Conclusion\n\nWrite the conclusion here.")
    preview_has(pg, 'id="h-conclusion"')
    assert "Write the conclusion here" not in S(pg, "s.reportPreviewHtml")
    pg.locator(".replay-make").click()
    save_as(pg, "drive.html")
    path = os.path.join(pg.env["out"], "drive.html")
    for _ in range(100):
        if os.path.exists(path):
            break
        pg.wait_for_timeout(200)
    page = open(path, encoding="utf-8").read()
    assert f">{want}<" in page and "<title>Drive test</title>" in page and 'class="plot"' in page
    assert "Write the conclusion here" not in page and "Conclusion" in page


def test_add_to_report_from_a_plot_and_back(pg):
    open_files(pg, "run_a.csv")
    sig(pg, "RPM").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].plots[0].title = 'Engine'; return ws; })")
    pg.locator(".plot-more").first.click()
    menu_item(pg, "Add to report")
    # FINB: above the report's closing Summary (the default report ends with one), not after it
    pg.wait_for_function("/\\.Engine\\]\\]\\n\\n## Summary/.test(window.__sv.state().ws.report?.doc?.text || '')")
    pg.locator(".toast button", has_text="Report").click()                 # the toast's way to the report
    pg.wait_for_selector(".rd .rd-text")
    assert ".Engine]]\n\n## Summary" in pg.locator(".rd-text").input_value()
    # the value form writes a value by name - it starts from the signal on the plot (N5) and says a name it does not know
    assert pg.locator(".rd-value-sig").input_value() == "RPM"
    pg.locator(".rd-value-sig").fill("RPMX")
    pg.locator(".rd-value-insert").click()
    pg.locator(".toast", has_text="No open signal is named RPMX").wait_for()
    pg.locator(".rd-value-sig").fill("RPM")
    pg.locator(".rd-value-stat").select_option("mean")
    pg.locator(".rd-text").click()
    pg.locator(".rd-text").press("Control+End")
    pg.locator(".rd-value-insert").click()
    pg.wait_for_function("document.querySelector('.rd-text').value.includes('{{ mean(RPM) }}')")
    pg.locator(".areas button[data-area=report]").click()                # the same button goes back to the plots
    pg.wait_for_selector(".plot")


def test_clear_and_the_report(pg):
    """CLR1: Clear > All tabs says when the written report pointed at them (and clears it too on request); Clear >
    The report empties only the report (one Undo); the Report screen's reset menu has Empty."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].name = 'Drive'; ws.tabs[0].plots[0].title = 'Speed'; "
                "ws.report = { title: 'T', intro: '', summary: '', lang: 'en', theme: 'light', scope: 'tab', "
                "doc: { v: 1, text: '# Drive test\\n\\n[[Drive]]\\n\\n[[Drive.Speed]]\\n\\n[[toc]]' } }; return ws; })")

    def pick(text):
        open_clear_menu(pg)
        pg.locator(".menu.ctx button", has_text=text).click()

    # all tabs: the toast says the report's 2 references are gone, and offers to clear the report too
    pick("All tabs (1)")
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 0")
    toast = pg.locator(".toast", has_text="refers to 2 plots or tabs")
    toast.wait_for()
    toast.locator("button", has_text="Clear the report too").click()
    pg.wait_for_function("window.__sv.state().ws.report.doc.text === ''")
    assert S(pg, "s.ws.report.title") == "T"                                 # its settings stay
    pg.evaluate("() => window.__sv.state().undo()")
    pg.wait_for_function("window.__sv.state().ws.report.doc.text.includes('[[Drive]]')")

    # the Clear menu's "The report": asks (it has text), empties, one Undo brings it back; the tabs are untouched
    pg.evaluate("() => window.__sv.state().undo()")                          # the tabs back too
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pick("The report")
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().ws.report.doc.text === ''")
    assert S(pg, "s.ws.tabs[0].plots[0].signals.length") == 1
    pg.locator(".toast button", has_text="Undo").click()
    pg.wait_for_function("window.__sv.state().ws.report.doc.text.includes('[[Drive]]')")

    # the Report screen: ↺ > Empty
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    pg.locator(".rd-options").click()                                  # CC8: in the report's ⚙
    pg.locator(".menu.ctx button", has_text="Empty").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().ws.report.doc.text === '' && document.querySelector('.rd-text').value === ''")
    # ↺ > Back to the report made from the open tabs
    pg.locator(".rd-options").click()                                  # CC8: in the report's ⚙
    pg.locator(".menu.ctx button", has_text="Back to the report").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("document.querySelector('.rd-text').value.includes('[[Drive]]')")


def test_latex_report_written_in_latex_typeset_offline(pg):
    """RE3: Written in -> LaTeX converts the report (its [[plots]] and {{values}} kept); the preview is the PDF this
    computer's LaTeX made; an error points to the line of the text; the LaTeX project (.zip) and the PDF (LaTeX)."""
    from svcore import latex as TX
    if TX.best_engine() is None:                    # R48-J3: the app's own pick - this computer's TeX, else the carried Tectonic
        pytest.skip("no TeX engine here (xelatex / lualatex / pdflatex on PATH or the built-in Tectonic): the PDF cannot be typeset")
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].name = 'Drive'; ws.tabs[0].plots[0].title = 'Speed'; return ws; })")
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    write(pg, "# Drive test\n\nTop speed **{{ max(Speed) }}**.\n\n[[Drive.Speed]]\n\n```latex\n\\begin{align} v &= d/t \\end{align}\n```\n")
    if TX.status()["snippets"]:                     # a ```latex block drawn by TeX in the page (the computer's TeX only:
        preview_has(pg, 'class="math tex')          # the built-in Tectonic typesets documents, not snippets - RE4)
    report_format(pg, "tex")
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').startsWith('% Made by Signal Viewer')", timeout=15000)
    text = S(pg, "s.ws.report.doc.text")
    assert "\\begin{document}" in text and "{{ max(Speed) }}" in text and "[[Drive.Speed]]" in text and "\\begin{align}" in text
    try:
        pg.wait_for_selector(".rd-pdf-frame", timeout=60000)
    except Exception:
        print("DBG", pg.locator(".rd-preview").inner_text()[:800])
        raise
    assert "/api/report/tex/pdf/" in pg.locator(".rd-pdf-frame").get_attribute("src")
    if SHOT:
        pg.screenshot(path=os.path.join(SHOT, "report_latex.png"))
    # an error: said at its line, a click selects it in the text
    write(pg, text.replace("\\end{document}", "\\textbf{oops\n\\end{document}"))
    pg.wait_for_selector(".rd-tex-err", timeout=60000)
    assert "Line" in pg.locator(".rd-tex-err").inner_text()
    pg.locator(".rd-tex-err .linklike").click()
    assert "oops" in pg.evaluate("() => { const e = document.querySelector('.rd-text'); return e.value.slice(e.selectionStart, e.selectionEnd); }")
    write(pg, text)
    pg.wait_for_function("!document.querySelector('.rd-tex-err')", timeout=60000)
    # the project for Overleaf, and the PDF typeset here
    pg.locator(".rd-export").click()                                # CC8: every format in Export ▾
    pg.locator(".menu.ctx button", has_text="LaTeX (.zip)").click()
    save_as(pg, "drive.zip")
    pg.locator(".rd-texpdf").click()
    save_as(pg, "drive.pdf")
    import zipfile
    for name in ("drive.zip", "drive.pdf"):
        path = os.path.join(pg.env["out"], name)
        for _ in range(300):
            if os.path.exists(path) and os.path.getsize(path) > 0:
                break
            pg.wait_for_timeout(200)
    with zipfile.ZipFile(os.path.join(pg.env["out"], "drive.zip")) as z:
        assert "main.tex" in z.namelist() and any(n.startswith("figures/plot-") for n in z.namelist())
        assert "\\includegraphics" in z.read("main.tex").decode("utf-8")
    assert open(os.path.join(pg.env["out"], "drive.pdf"), "rb").read(5) == b"%PDF-"


def test_editor_undo_a_comment_and_line_keys(pg):
    """RE4 (owner, 2026-11-23): Ctrl+Z in the report undoes a run of typing at once (not letter by letter) and what the
    app put in (bold); Ctrl+Y brings it back; Ctrl+/ makes the lines a comment, left out of the report, and back."""
    open_files(pg, "run_a.csv")
    pg.locator(".areas button[data-area=report]").click()
    ta = pg.locator(".rd-text")
    ta.wait_for()
    write(pg, "# Title\n\nfirst line\nsecond line")
    ta.click()
    pg.keyboard.press("Control+End")
    pg.keyboard.type(" and more words")
    pg.keyboard.press("Control+z")
    assert ta.input_value() == "# Title\n\nfirst line\nsecond line"            # the whole run of typing at once
    pg.keyboard.press("Control+y")
    assert ta.input_value().endswith("second line and more words")
    pg.keyboard.press("Control+b")
    assert ta.input_value().endswith("words****")
    pg.keyboard.press("Control+z")
    assert ta.input_value().endswith("words")
    # Ctrl+/ on the line with the caret: a comment, not in the preview; again: text
    pg.keyboard.press("Control+z")
    pg.keyboard.press("Control+/")
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('<!-- second line -->')", timeout=10000)
    preview_has(pg, "first line")
    assert "second line" not in (S(pg, "s.reportPreviewHtml") or "")
    pg.keyboard.press("Control+/")
    assert ta.input_value() == "# Title\n\nfirst line\nsecond line"
    pg.keyboard.press("Alt+ArrowUp")                                         # the line moves up
    assert ta.input_value() == "# Title\n\nsecond line\nfirst line"


def test_rp8_export_a_presentation(pg):
    """RP 8 (owner, 2026-12-10): Export > Presentation makes a deck from the same report - a PowerPoint file and one
    HTML page of slides, the plot on a slide."""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 1")
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].name = 'Drive'; ws.tabs[0].plots[0].title = 'Speed'; return ws; })")
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    write(pg, "# Drive test\n\nThe car kept its speed.\n\n## Speed\n\nTop speed {{ max(Speed) }}.\n\n[[Drive.Speed]]\n")
    import zipfile
    for item, name in (("Lecture - PowerPoint", "drive.pptx"), ("Short - slides (HTML)", "drive_slides.html")):
        pg.locator(".rd-export").click()
        pg.locator(".menu.ctx button", has_text="Presentation").hover()
        pg.locator(".menu.ctx button", has_text=item).click()
        save_as(pg, name)
        path = os.path.join(pg.env["out"], name)
        for _ in range(300):
            if os.path.exists(path) and os.path.getsize(path) > 0:
                break
            pg.wait_for_timeout(200)
        pg.wait_for_timeout(500)
    with zipfile.ZipFile(os.path.join(pg.env["out"], "drive.pptx")) as z:
        slides = [n for n in z.namelist() if n.startswith("ppt/slides/slide")]
        assert len(slides) >= 3 and any(n.startswith("ppt/media/") for n in z.namelist())
    html = open(os.path.join(pg.env["out"], "drive_slides.html"), encoding="utf-8").read()
    assert "window.__deck" in html and "Drive test" in html and "data:image/png;base64" in html


def test_rp8_no_slide_goes_past_its_edge(pg, tmp_path):
    """The owner (2026-12-10): parts of the slides went past their edge. The automatic decks of a flight and of a
    Sweeps table, English and Hebrew: every slide fits its frame on a wide screen and a squarer one (the text a little
    smaller, then a long table's last rows out - said in its last row)."""
    import subprocess
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    made = []
    for name, args in (("flight", [os.path.join(root, "examples", "copter_flight.bin")]),
                       ("tuning", ["--sweep", os.path.join(root, "examples", "sweeps", "drone_tuning.csv")])):
        for lang in ("en", "he"):
            out = str(tmp_path / f"{name}.{lang}.html")
            r = subprocess.run([sys.executable, "-m", "signalviewer.cli", "report", "--auto", *args, "--format", "deck", "--deck", "lecture",
                                "--lang", lang, "--out", out], cwd=os.path.join(root, "backend"), capture_output=True, text=True)
            assert r.returncode == 0, r.stderr
            made.append(out)
    for w, h in ((1280, 720), (1000, 800)):
        pg.set_viewport_size({"width": w, "height": h})
        for out in made:
            pg.goto("file://" + out)
            pg.wait_for_function("window.__deck && window.__deck.count > 5")
            assert pg.evaluate("window.__deck.overflow()") == [], (out, w, h)
    pg.goto("file://" + made[0])                       # the flight's table of states / numbers: cut, and said
    pg.wait_for_function("window.__deck && window.__deck.count > 5")
    assert pg.evaluate("[...document.querySelectorAll('tr.cut td')].some(td => /\\d+ more/.test(td.textContent))")


def test_rp158_three_recordings_reach_the_report_as_on_the_screen(pg):
    """RP (1.58): with three recordings, a line is named with its recording's tag; a recording hidden with the eye is
    said under the plot (not silently missing) and a highlighted one drawn as on the screen; the Inspector's button
    puts the numbers between the cursors into the report as values computed on every sample (the Inspector's own
    numbers); Delay and correlation's *Add to report* writes its sentence; Ctrl+K finds "Save the report as PDF"."""
    open_files(pg, "run_a.csv", "run_b.csv", "run_c.csv")
    for k in range(3):
        sig(pg, "Speed", k).click()
    pg.wait_for_function("window.__sv.state().ws.tabs[0].plots[0].signals.length === 3")
    pg.evaluate("() => window.__sv.state().commit(ws => { ws.tabs[0].name = 'Drive'; return ws; })")
    runs = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.id)")
    pid = S(pg, "s.ws.tabs[0].plots[0].id")
    pg.evaluate("([c, b, p]) => window.__sv.setState({ hiddenRecs: [c], highlightRec: { [p]: b }, inspectorOpen: true,"
                " cursor: { on: true, dual: true, t1: 5, t2: 20 } })", [runs[2], runs[1], pid])
    pg.wait_for_function("Object.keys(window.__sv.state().cvals).length >= 2 && Object.values(window.__sv.state().cvals).every(v => v[1] !== null)")
    cv = S(pg, f"s.cvals['{runs[1]}/Speed']")
    pg.locator(".ana-report-cursor").click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('**Between the cursors** - Drive')")
    # Delay and correlation of A and B, then its message's Add to report
    pg.locator(".plot .chip").nth(0).click()
    pg.locator(".plot .chip").nth(1).click(modifiers=["Control"])
    pg.locator(".plot .chip").nth(1).click(button="right")
    menu_item(pg, "Delay and correlation")
    pg.locator(".toast button", has_text="Add to report").click()
    pg.wait_for_function("/move together|follows|leads/.test(window.__sv.state().ws.report?.doc?.text || '')")
    text = S(pg, "s.ws.report.doc.text")
    assert "between 5 and 20 s" in text and "Speed · B run_b.csv" in text
    pg.locator(".areas button[data-area=report]").click()
    pg.wait_for_selector(".rd .rd-text")
    write(pg, "# Three\n\n[[Drive]]\n\n" + text[text.index("**Between the cursors**"):])
    # B's value at T1 / T2 and Δ as the Inspector reads them; the hidden C said; the tags in the legend
    preview_has(pg, f">{format_value(cv[0])}<", f">{format_value(cv[1])}<", "Not drawn: C run_c.csv - hidden with the eye",
                "B run_b.csv highlighted", "Speed · A run_a.csv", "1/ΔT = 0.06667 Hz")
    assert "class=\"field-err" not in S(pg, "s.reportPreviewHtml")
    # Ctrl+K: the report's saves are found by what a user types
    pg.keyboard.press("Control+k")
    pg.keyboard.type("send pdf")
    pg.wait_for_selector(".cmdk [data-cmd=rdpdf], .palette [data-cmd=rdpdf], [data-cmd=rdpdf]")
    pg.keyboard.press("Escape")
