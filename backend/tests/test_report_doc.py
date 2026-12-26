"""RE1: the report the user writes - Markdown with plots and values. The values are computed on every sample
(a needle in five million is found), formulas / conditions / variables work, a bad field says why and never
stops the rest; the same document makes the page, a PDF and a Word file."""
import re
import json
import zipfile

import numpy as np
import pytest

from app.reportdoc import build_doc_docx, build_doc_html, build_doc_pdf, parse, parse_inline, resolve
from app.store import Store
from svcore.docfields import format_value


@pytest.fixture()
def st(tmp_path):
    n = 5_000_000
    t = np.arange(n) * 0.001
    roll = np.sin(t / 10.0)
    roll[3_333_333] = 42.0                                  # the needle: one sample in five million
    des = np.zeros(n)
    mode = (t > 1000).astype(float)                         # "Auto" from 1000 s on
    p = tmp_path / "flight.parquet"
    import pandas as pd
    pd.DataFrame({"Time": t, "Roll": roll, "RollDes": des, "Mode": mode}).to_parquet(p)
    s = Store()
    s.rid = s.open_file(str(p)).id
    return s


def val(expr, sources, **kw):
    return {"kind": "value", "expr": expr, "sources": sources, **kw}


def plot_spec(rid):
    return {"title": "Roll", "caption": "the roll", "mode": "time", "range": None,
            "signals": [{"id": f"{rid}/Roll", "label": "Roll", "color": "#3D8BFD", "width": 1.5, "scale": 1, "offset": 0, "state": False, "tOffset": 0}]}


def test_values_on_all_the_data(st):
    r = f"{st.rid}/Roll"
    req = {"text": "max ⟦0⟧ at ⟦1⟧ s; rms of the error while auto ⟦2⟧; ⟦3⟧⟦4⟧; n=⟦5⟧ held ⟦6⟧ s; ⟦7⟧",
           "items": [val("max(v0)", [r]), val("tmax(v0)", [r]),
                     val('rms(v0 - v1, when="Auto")', [r, f"{st.rid}/RollDes"], conds={"Auto": {"text": "{Mode} > 0.5"}}),
                     val("max(v0, 0, 100)", [r], assign="early"), val("early * 2", [], fmt=".2f"),
                     val('stretches("Auto")', []), val('holds("Auto", v0)', [r], conds={}), val("nope(v0)", [r])]}
    req["items"][5]["conds"] = req["items"][6]["conds"] = {"Auto": {"text": "{Mode} > 0.5"}}
    _, items = resolve(st, req)
    assert items[0]["text"] == "42"                         # every sample, not a decimated line
    assert items[1]["value"] == pytest.approx(3333.333, abs=1e-3) and items[1]["text"] == "3333"
    t = np.arange(5_000_000) * 0.001
    roll = np.sin(t / 10.0); roll[3_333_333] = 42.0
    m = t > 1000
    assert items[2]["value"] == pytest.approx(np.sqrt(np.mean(roll[m] ** 2)), rel=1e-3)
    assert items[3]["text"] == "" and items[4]["text"] == "2.00"                # max over 0..100 s is 1
    assert items[5]["text"] == "1" and items[6]["value"] == pytest.approx(4000.0 - 0.001, abs=0.01)
    assert "Unknown function nope()" in items[7]["error"]


def test_field_errors_are_words(st):
    r = f"{st.rid}/Roll"
    _, items = resolve(st, {"text": "", "items": [
        val("v0", [r], names={"v0": "Roll"}), val("max(v0)", ["zz/Roll"]), val("peak", []), val('mean(v0, when="X")', [r]),
        val("max(v0, 10)", [r]), val("max(v0) :.2f", [r])]})
    assert "take one: max(Roll)" in items[0]["error"]
    assert "not open" in items[1]["error"]
    assert 'Define it first' in items[2]["error"]
    assert 'no condition named "X"' in items[3]["error"]
    assert "time window" in items[4]["error"]
    assert items[5].get("error")


def test_the_pages_own_error_reaches_the_report(st):
    _, items = resolve(st, {"text": "", "items": [{"kind": "value", "error": "Unknown signal: sim.alt. Did you mean sim.alt [m]?", "src": "max(sim.alt)"}]})
    assert items[0]["error"] == "Unknown signal: sim.alt. Did you mean sim.alt [m]?"


def test_format_value():
    assert format_value(12.3456) == "12.35" and format_value(0.012345) == "0.01235" and format_value(123456.7) == "123457"
    assert format_value(5_000_000) == "5,000,000" and format_value(3.0) == "3" and format_value(1e-7) == "1e-07"
    assert format_value(2.5, ".1f") == "2.5"


def test_markdown_subset():
    b = parse("# T\n\nA **b** and *i*\nnext\n\n- one\n  - two\n1. three\n\n| a | b |\n|---|--:|\n| 1 | 2 |\n\n"
              "> [!WARNING] careful\n> more\n\n```\ncode *x*\n```\n$$x^2$$\n---\n\\newpage\n⟦0⟧")
    kinds = [x["t"] for x in b]
    assert kinds == ["heading", "para", "list", "list", "table", "quote", "code", "math", "hr", "pagebreak", "para"]
    assert b[1]["text"] == "A **b** and *i* next" and b[2]["items"][1]["depth"] == 1
    assert b[4]["align"] == ["", "right"] and b[5]["kind"] == "WARNING"
    nodes = parse_inline("x **b** *i* `c` $a_1$ [l](http://x) ⟦3⟧ snake_case_name 5$")
    assert [n[0] for n in nodes if n[0] != "text"] == ["b", "i", "code", "math", "link", "field"]
    assert "snake_case_name 5$" in nodes[-1][1]


def test_the_page_pdf_and_word(st, tmp_path):
    r = f"{st.rid}/Roll"
    text = ("# דוח טיסה 12\n\nהגלגול הגיע ל-⟦0⟧ מעלות.\n\n⟦1⟧\n\n⟦2⟧\n\n## Math\n$$\\omega = \\sqrt{k/m}$$\n\n"
            "| what | value |\n|---|---|\n| max | ⟦0⟧ |\n\n> [!FINDING] a finding\n\n⟦3⟧\n\n⟦4⟧")
    req = {"text": text, "lang": "he", "words": {"calloutFINDING": "ממצא"}, "items": [
        val("max(v0)", [r]), {"kind": "plots", "plots": [plot_spec(st.rid)]},
        {"kind": "plots", "plots": [plot_spec(st.rid)], "table": "only"},
        {"kind": "notes", "notes": [{"t": 12.5, "text": "gust"}]}, {"kind": "error", "error": "There is no tab Nav."}]}
    page = build_doc_html(st, req)
    assert "<title>דוח טיסה 12</title>" in page and '<span class="val"' in page and ">42<" in page
    assert page.count('class="plot"') == 1 and "tableonly" in page and "gust" in page and "There is no tab Nav." in page
    assert '<svg class="math"' in page and "ממצא" in page
    build_doc_pdf(st, req, str(tmp_path / "r.pdf"))
    assert (tmp_path / "r.pdf").stat().st_size > 5000
    build_doc_docx(st, req, str(tmp_path / "r.docx"))
    xml = zipfile.ZipFile(tmp_path / "r.docx").read("word/document.xml").decode()
    assert "42" in xml and "gust" in xml and "w:bidi" in xml and len(zipfile.ZipFile(tmp_path / "r.docx").namelist()) > 5


def test_markup_is_escaped(st):
    page = build_doc_html(st, {"text": "<script>alert(1)</script> [x](javascript:alert(1))", "items": []})
    assert "<script>alert(1)" not in page and "javascript:" not in page


def test_the_zoom_hint_only_beside_the_first_live_plot(st):
    """R48-C7: a report with no plot has no 'Drag to zoom' line; with plots it is once, just above the first."""
    page = build_doc_html(st, {"text": "# R\n\nJust words.", "items": [], "lang": "en"})
    assert 'class="hint"' not in page
    page = build_doc_html(st, {"text": "# R\n\nWords.\n\n⟦0⟧\n\n⟦1⟧", "lang": "en",
                               "items": [{"kind": "plots", "plots": [plot_spec(st.rid)]}, {"kind": "plots", "plots": [plot_spec(st.rid)]}]})
    assert page.count('class="hint"') == 1
    body = page[page.index("<main>"):]
    assert body.index("Words.") < body.index('class="hint"') < body.index('<section class="plot"')


def test_a_plot_whose_signals_are_not_open_is_said(st):
    spec = plot_spec(st.rid)
    spec["signals"][0]["id"] = "gone/Roll"                           # a session being reopened: the file not back yet
    page = build_doc_html(st, {"text": "⟦0⟧", "items": [{"kind": "plots", "plots": [spec]}]})
    assert "its signals are not open" in page and 'class="plot"' not in page


def test_hebrew_is_ordered_once(monkeypatch):
    """Matplotlib with libraqm (3.11+) orders Hebrew itself: reordering it again printed every Hebrew line of
    the PDF reports backwards."""
    import app.report as R
    monkeypatch.setattr(R, "_NATIVE_BIDI", True)
    assert R._bidi("דוח 12") == "דוח 12"
    monkeypatch.setattr(R, "_NATIVE_BIDI", False)
    pytest.importorskip("bidi")
    assert R._bidi("דוח 12") != "דוח 12"


SHOWN = [("-9.82 ב-35.4 ש'", "'ש 35.4-ב -9.82"), ("עד (+3.1) ו-2", "2-ו (+3.1) דע"), ("קובץ ניסוי_3.csv, 230 שניות", "תוינש 230 ,3_יוסינ.csv ץבוק"),
         ("קובץ \u2068ניסוי_3.csv\u2069 נגמר", "רמגנ 3_יוסינ.csv ץבוק"), ("הקבצים \u2066nav.csv\u2069, \u2066ניסוי_3.csv\u2069", "3_יוסינ.csv ,nav.csv םיצבקה"),
         ("מדרגה \u20660.05 → 0.055\u2069 כאן", "ןאכ 0.05 → 0.055 הגרדמ"), ("הזווית -5° בסוף", "ףוסב -5° תיווזה"), ("הסטייה \u2066-1.5e-06\u2069 שם", "םש -1.5e-06 הייטסה")]


@pytest.mark.parametrize("text, shown", SHOWN)
def test_a_picture_or_a_pdf_line_shows_as_the_page_does(monkeypatch, text, shown):
    """What a reader sees, from left to right: a sign stays before its number, a file's name ends with its ending, a step goes from
    left to right - and no mark is left in the line (matplotlib's PDF draws the letters around one over each other)."""
    import app.report as R
    display = pytest.importorskip("bidi.algorithm").get_display
    monkeypatch.setattr(R, "_NATIVE_BIDI", True)
    out = R._bidi(text, True)
    assert out[0] == "\u200f" and not re.search("[\u200e\u200f\u2066-\u2069]", out[1:]) and display(out[1:], base_dir="R") == shown
    monkeypatch.setattr(R, "_NATIVE_BIDI", False)
    assert R._bidi(text, True) == shown
    assert R._bidi("-1") == "-1" and R._bidi("x-1") == "x-1"


def test_formulas_drawn_at_once_by_several_previews():
    """Two previews at once (typing, then the pause) drew the same formula in two threads: matplotlib's mathtext is
    not thread-safe, a good formula failed and the failure was kept (the page showed TeX's or an error). One at a time."""
    import threading
    from app import reportdoc as D
    res = []

    def go(i):
        D._math_cache.pop(("svg", "v = \\frac{d}{t}", 14 + i % 4), None)
        res.append(D.math_svg("v = \\frac{d}{t}", 14 + i % 4).startswith('<svg class="math"'))
    ts = [threading.Thread(target=go, args=(i,)) for i in range(32)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert res == [True] * 32


def test_a_hebrew_reports_paragraph_that_opens_with_a_name_is_still_right_to_left():
    from app.reportdoc import _hebrew_dirs, para_rtl
    assert para_rtl("pump_run_07.parquet - 7 סיגנלים", "he") and not para_rtl("pump_run_07.parquet - 7 signals", "he")
    assert not para_rtl("pump_run_07.parquet - 7 סיגנלים", "en")          # an English report: by the first letter, as before
    out = _hebrew_dirs('<p dir="auto">MotorTemp: 30 חריגות</p><p dir="auto">MotorTemp [°C]</p><td dir="auto" class="num">5</td>')
    assert out == '<p dir="rtl">MotorTemp: 30 חריגות</p><p dir="auto">MotorTemp [°C]</p><td dir="auto" class="num">5</td>'


def test_a_state_beside_values_is_a_band_and_statuses_are_dots(st, tmp_path):
    """RP1: a state next to values goes out with its codes and its end (the page draws it as a band of states, the
    app's colours), a plot's title is a caption - not a heading of the page's outline -, a status mark a dot."""
    spec = plot_spec(st.rid)
    spec["signals"].append({"id": f"{st.rid}/Mode", "label": "Mode", "color": "#F58518", "width": 1.5, "scale": 1, "offset": 0,
                            "state": True, "tOffset": 0})
    page = build_doc_html(st, {"text": "# R\n\n## Control\n\n◐ limitation: slow\n\n⟦0⟧", "lang": "en",
                               "items": [{"kind": "plots", "plots": [spec]}]})
    data = json.loads(page.split('<script type="application/json" id="sv-data">')[1].split("</script>")[0])
    mode = data["tabs"][0]["plots"][0]["signals"][1]
    assert [p[2] for p in mode["states"]] == [0.0, 1.0] and mode["statesEnd"] == pytest.approx(4999.999)
    assert '<p class="ptitle">Roll</p>' in page and "<h2>Roll</h2>" not in page
    assert '<span class="st st-limit" aria-hidden="true">◐</span> limitation</span>' in page
    out = tmp_path / "r.pdf"                                 # the picture's band, in the PDF too
    build_doc_pdf(st, {"text": "# R\n\n⟦0⟧", "lang": "en", "items": [{"kind": "plots", "plots": [spec]}]}, str(out))
    assert out.stat().st_size > 1000


def test_sections_fold_under_their_status_and_first_sentence(st):
    """RP2: the delivered page - the answer open, each ## (and ### inside it) a closed <details> with the worst status
    its text holds and its first sentence; the page being written (preview) keeps everything open."""
    text = ("# R\n\nThe answer: two faults.\n\n## Sensors\n\nThe magnetometer is off by 8 degrees. More words.\n\n"
            "✖ error: bias\n\n### GPS\n\n◐ limitation: a gap of 4 s.\n\n## Control\n\nEvery loop follows. ✔ sound\n\n## Notes\n\nNothing.")
    page = build_doc_html(st, {"text": text, "items": [], "lang": "en"})
    body = page[page.index("<main>"):]
    assert body.index("The answer: two faults.") < body.index('<details class="sec sec2">')
    assert body.count('<details class="sec sec2">') == 3 and body.count('<details class="sec sec3">') == 1
    sensors = body[body.index('<details class="sec sec2">'):body.index('<details class="sec sec3">')]
    assert "st-error" in sensors.split("</summary>")[0]                     # the worst under it: the error
    assert '<span class="sec-gist" dir="auto" data-gist="The magnetometer is off by 8 degrees."></span>' in sensors
    gps = body[body.index('<details class="sec sec3">'):]
    assert "st-limit" in gps.split("</summary>")[0]
    control = body[body.index('id="h-control"'):]
    assert "st-ok" in control.split("</summary>")[0]
    notes = body[body.index('id="h-notes"'):]
    assert "sec-st" not in notes.split("</summary>")[0]                    # nothing to say: no mark
    assert 'data-sec="open"' in body and "Open all" in body
    preview = build_doc_html(st, {"text": text, "items": [], "lang": "en", "preview": True})
    assert "<details" not in preview[preview.index("<main>"):]
    he = build_doc_html(st, {"text": text, "items": [], "lang": "he"})
    assert "לפתוח הכול" in he


def test_a_section_with_a_live_page_stays_open_and_its_script_is_no_gist():
    """RP2 fix (the round's e2e, sweeps_decision): the Sweeps report's decision page (a live page in an iframe, its
    sizing script beside it) is the answer itself - its section opens, and its gist is the first words, not the script."""
    from app.reportdoc import _fold
    html_of = {"h": '<h2 id="h-the-decision">The decision</h2>',
               "pic": '<p><span class="pic-live"><iframe class="sv-dec"></iframe><script>(function(s){var f=1;})</script></span></p>',
               "p": "<p>Tune for 2 / 6 / 20 and keep it. More.</p>", "h2": "<h2>Other</h2>", "q": "<p>Plain.</p>"}
    blocks = [{"t": "heading", "level": 2, "k": "h"}, {"t": "para", "k": "pic"}, {"t": "para", "k": "p"},
              {"t": "heading", "level": 2, "k": "h2"}, {"t": "para", "k": "q"}]
    out = _fold(blocks, 2, lambda bs: "".join(html_of[b["k"]] for b in bs))
    first, second = out.split("</details>")[:2]
    assert first.startswith('<details class="sec sec2" open>') and '<details class="sec sec2">' in second
    assert '<span class="sec-gist" dir="auto" data-gist="Tune for 2 / 6 / 20 and keep it."></span>' in first and "function" not in first.split("</summary>")[0]


def test_a_plots_title_is_not_its_sections_gist():
    """RG5: the gist of a folded section is its own first sentence - a plot's title and caption are skipped (the
    navigation's gist was "ins: the IMU alone against the solutionthe IMU integrated alone ...")"""
    from app.reportdoc import _fold
    html_of = {"h": "<h2>Navigation</h2>", "plot": '<p><section class="plot"><p class="ptitle">ins vs IMU</p><p class="caption">off by 14 m</p></section></p>',
               "p": "<p>Two solutions, both within their bound. More.</p>"}
    out = _fold([{"t": "heading", "level": 2, "k": "h"}, {"t": "para", "k": "plot"}, {"t": "para", "k": "p"}], 2,
                lambda bs: "".join(html_of[b["k"]] for b in bs))
    assert '<span class="sec-gist" dir="auto" data-gist="Two solutions, both within their bound."></span>' in out


def test_a_whole_tab_keeps_its_grid(st, tmp_path):
    """RP5: a tab of 2 by 2 in the report is 2 by 2 on the page, with its column sizes; one plot (or a one-column tab)
    is a plot per row as before."""
    four = [plot_spec(st.rid) for _ in range(4)]
    grid = {"rows": 2, "cols": 2, "colSizes": [2, 1], "cells": [0, 1, 2, 3]}
    page = build_doc_html(st, {"text": "# R\n\n⟦0⟧\n\n⟦1⟧", "lang": "en", "preview": True,
                               "items": [{"kind": "plots", "plots": four, "grid": grid}, {"kind": "plots", "plots": [plot_spec(st.rid)]}]})
    body = page[page.index("<main>"):]
    assert body.count('class="pgrid pgrid2"') == 1 and "grid-template-columns:minmax(0,2fr) minmax(0,1fr)" in body
    inside = body[body.index('class="pgrid'):]
    assert inside.count('<section class="plot"') == 5 and body.count('data-p="4"') == 1   # the 5th plot follows the grid
    bad = build_doc_html(st, {"text": "⟦0⟧", "lang": "en", "items": [{"kind": "plots", "plots": four[:2], "grid": {"cols": "x"}}]})
    assert "pgrid" not in bad[bad.index("<main>"):]
    paper = {"text": "# R\n\n⟦0⟧", "lang": "en", "items": [{"kind": "plots", "plots": four[:3], "grid": grid}]}
    build_doc_docx(st, paper, str(tmp_path / "g.docx"))                   # on paper: two plots a row
    xml = zipfile.ZipFile(tmp_path / "g.docx").read("word/document.xml").decode()
    first = xml[xml.index("<w:tbl>"):xml.index("</w:tbl>")]
    assert first.count("<w:tr") == 2 and first.count("<pic:pic") == 3
    build_doc_pdf(st, paper, str(tmp_path / "g.pdf"))
    assert (tmp_path / "g.pdf").stat().st_size > 5000


def test_ly4_a_plot_spanning_a_row_spans_it_on_the_page_and_on_paper(st, tmp_path):
    """LY4: a tab of 2 by 2 whose first plot took the whole row (3 plots) - on the page it is placed over both columns,
    on paper it has its row alone (a Word table row of one merged cell), the two others share a row."""
    three = [plot_spec(st.rid) for _ in range(3)]
    grid = {"rows": 2, "cols": 2, "cells": [0, 2, 3], "spans": [[1, 2], [1, 1], [1, 1]]}
    page = build_doc_html(st, {"text": "⟦0⟧", "lang": "en", "preview": True, "items": [{"kind": "plots", "plots": three, "grid": grid}]})
    body = page[page.index("<main>"):]
    assert '<div class="pcell" style="--gr:1 / span 1;--gc:1 / span 2">' in body
    assert '--gr:2 / span 1;--gc:1 / span 1' in body and '--gr:2 / span 1;--gc:2 / span 1' in body
    plain = build_doc_html(st, {"text": "⟦0⟧", "lang": "en", "preview": True,
                                "items": [{"kind": "plots", "plots": three, "grid": {**grid, "spans": [[1, 1]] * 3}}]})
    assert 'class="pcell"' not in plain[plain.index("<main>"):]                 # no span: as before
    paper = {"text": "⟦0⟧", "lang": "en", "items": [{"kind": "plots", "plots": three, "grid": grid}]}
    build_doc_docx(st, paper, str(tmp_path / "s.docx"))
    xml = zipfile.ZipFile(tmp_path / "s.docx").read("word/document.xml").decode()
    first = xml[xml.index("<w:tbl>"):xml.index("</w:tbl>")]
    assert first.count("<w:tr") == 2 and first.count('w:gridSpan w:val="2"') == 1 and first.count("<pic:pic") == 3
    build_doc_pdf(st, paper, str(tmp_path / "s.pdf"))
