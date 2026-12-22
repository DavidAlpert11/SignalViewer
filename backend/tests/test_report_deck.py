"""RP 8: the written report as a deck (app/reportdeck.py) - short (the answer, a slide per section with its key plot)
or lecture (every section, its points, formulas, tables and plots; the full text as speaker notes); one offline HTML
page of slides and an editable PowerPoint, from the same Markdown and parts as the page, PDF and Word."""
import os
import re
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app import autoreport  # noqa: E402
from app.reportdeck import outline  # noqa: E402
from app.reportdoc import parse  # noqa: E402
from app.store import Store  # noqa: E402

EX = os.path.join(os.path.dirname(__file__), "..", "..", "examples")
TEXT = """# A test

**The question:** does it hold?

**The answer:** no - the roll rings.

## The roll

The roll rings twice after each step. It settles in 2 s.

- a point
- another

$$ \\zeta = 0.5 $$

| a | b |
|---|---|
| 1 | 2 |

### Its cause

The damping is low. More words here.

## Next

Raise the damping.
"""


def test_the_outline_short_and_lecture():
    blocks = parse(TEXT)
    s = outline(blocks, [], "short", "")
    assert [x["title"] for x in s["slides"]] == ["A test", "In short", "The roll", "Next"]
    assert s["slides"][0]["points"] == ["The question: does it hold?"]           # the title slide: its question
    assert s["slides"][1]["points"] == ["The answer: no - the roll rings."]
    # a section: its first sentence; with no plot, its list's first points and its table too (not one line on an empty slide)
    assert s["slides"][2]["points"] == ["The roll rings twice after each step.", "a point", "another"]
    assert s["slides"][2]["table"]["rows"] == [["1", "2"]]
    assert "It settles in 2 s." in s["slides"][2]["notes"]                         # the rest in the notes
    lec = outline(blocks, [], "lecture", "")
    titles = [x["title"] for x in lec["slides"]]
    assert titles == ["A test", "In short", "The roll", "The roll · Its cause", "Next"]
    roll = lec["slides"][2]
    assert roll["points"][:3] == ["The roll rings twice after each step.", "a point", "another"]
    assert roll["math"] == ["\\zeta = 0.5"] and roll["table"] == {"head": ["a", "b"], "rows": [["1", "2"]], "total": 1}


def test_a_short_section_of_subsections_gives_a_slide_each():
    text = "# T\n\nThe answer.\n\n## Stage by stage\n\n### One\n\nFirst stage is fine.\n\n### Two\n\nSecond one fails.\n"
    s = outline(parse(text), [], "short", "")
    assert [x["title"] for x in s["slides"]] == ["T", "Stage by stage · One", "Stage by stage · Two"]


# RP-1: the automatic report's appendix is the statistics table (no plot per signal) and its states are under The
# scenario - a section of many plots and the states' table are tested on these two written reports
MANY_PLOTS = {"en": "# The recording\n\n## The recording's statistics\n\n[[overview]]\n", "he": "# ההקלטה\n\n## הסטטיסטיקה של ההקלטה\n\n[[overview]]\n"}
STATES = "# T\n\n## S\n\n[[states]]\n"


def _make(tmp_path, name, files, doc, fmt, deck, lang="en"):
    st = Store()
    rids = [st.open_file(os.path.abspath(os.path.join(EX, f))).id for f in files]
    text = None
    if doc and "\n" in doc:              # the report's text itself
        text = doc
    elif doc:
        with open(os.path.join(EX, doc), encoding="utf-8") as f:
            text = f.read()
    out = str(tmp_path / name)
    res = autoreport.make(st, rids, out, fmt, lang, "light", None, text, "auto", deck)
    return out, res


def test_the_end_to_end_example_as_a_short_html_deck(tmp_path):
    out, res = _make(tmp_path, "gnc.html", ["gnc_end_to_end/mission_run.csv"], "gnc_end_to_end/mission_run_report.md", "deck", "short")
    page = open(out, encoding="utf-8").read()
    n = page.count('<section class="slide')
    assert res["format"] == "deck" and 10 <= n <= 18                            # the answer, then a slide per section / stage
    assert "window.__deck" in page and "@media print" in page and "<script src" not in page   # one offline page
    assert "Stage by stage · Navigation" in page and "· details" not in page and "◐" not in page
    assert page.count("<img") >= 5                                              # the stages' key plots


def test_the_ballistics_lecture_as_powerpoint_with_notes(tmp_path):
    pytest.importorskip("pptx")
    from pptx import Presentation
    files = [f"ballistics/{f}" for f in ("vacuum.csv", "model_nominal.csv", "radar_track.csv", "model_with_met.csv")]
    out, _ = _make(tmp_path, "lecture.pptx", files, "ballistics/lecture_report.md", "pptx", "lecture")
    prs = Presentation(out)
    slides = list(prs.slides)
    assert len(slides) >= 15
    first = [sh.text_frame.text for sh in slides[0].shapes if sh.has_text_frame]
    assert first[0].startswith("Exterior ballistics") and "What you will learn" in first[1]
    assert sum(1 for s in slides for sh in s.shapes if sh.shape_type == 13) >= 8   # the plots and the map, as pictures
    assert any(sh.has_table for s in slides for sh in s.shapes)                    # Key numbers
    assert sum(1 for s in slides if s.has_notes_slide and s.notes_slide.notes_text_frame.text.strip()) >= 5


def test_a_hebrew_deck_runs_right_to_left(tmp_path):
    pytest.importorskip("pptx")
    out, _ = _make(tmp_path, "gnc.he.pptx", ["gnc_end_to_end/mission_run.csv"], "gnc_end_to_end/mission_run_report.he.md", "pptx", "short", "he")
    xml = zipfile.ZipFile(out).read("ppt/slides/slide1.xml").decode("utf-8")
    assert 'rtl="1"' in xml and "הקלטה של טייס אוטומטי" in xml
    html_out, _ = _make(tmp_path, "gnc.he.html", ["gnc_end_to_end/mission_run.csv"], "gnc_end_to_end/mission_run_report.he.md", "deck", "short", "he")
    assert re.search(r'<html lang="he" dir="rtl">', open(html_out, encoding="utf-8").read())


def test_every_shape_stays_on_its_slide(tmp_path):
    """The owner (2026-12-10): parts of the slides went past their edge. Every shape inside the slide, a long table cut
    to the rows that fit (said in its last row), a Hebrew table's first column on the right."""
    pytest.importorskip("pptx")
    from pptx import Presentation
    for lang in ("en", "he"):
        tables = []
        for doc in (None, STATES):
            out, _ = _make(tmp_path, f"copter.{lang}.{'s' if doc else 'a'}.pptx", ["copter_flight.bin"], doc, "pptx", "lecture", lang)
            prs = Presentation(out)
            W, H = prs.slide_width, prs.slide_height
            for k, s in enumerate(prs.slides, 1):
                for sh in s.shapes:
                    assert sh.left >= 0 and sh.top >= 0 and sh.left + sh.width <= W and sh.top + sh.height <= H, (lang, k, sh.name)
                    if sh.has_table:
                        tables.append(sh.table)
                        assert sh.top + sum(r.height for r in sh.table.rows) <= H, (lang, k)
        assert tables and any(re.search(r"…|ועוד", t.cell(len(t.rows) - 1, 0 if lang == "en" else len(t.columns) - 1).text) for t in tables)
        if lang == "he":                   # the state table: "#" in the rightmost column
            assert any(t.cell(0, len(t.columns) - 1).text == "#" for t in tables)


def _slides(page: str):
    """(kind, title) of every slide of an HTML deck."""
    import html as H
    return [(m.group(1), H.unescape(m.group(2))) for m in re.finditer(r'<section class="slide (\w+)"[^>]*><h[12][^>]*>(.*?)</h[12]>', page)]


def test_a_lecture_shows_at_most_three_plot_slides_a_section(tmp_path):
    """A2 (review, 2026-12-10): copter_flight.bin made 22 slides, eight of them the overview's plots in a row. Now a
    section's first two plots on slides of their own, the rest on one slide of small multiples, past six named in its
    notes; the short deck as it was."""
    for doc, section, limit in ((None, "Commanded vs actual", 21), (MANY_PLOTS["en"], "The recording's statistics", 8)):
        out, _ = _make(tmp_path, "copter.lec%d.html" % limit, ["copter_flight.bin"], doc, "deck", "lecture")
        page = open(out, encoding="utf-8").read()
        sl = _slides(page)
        per: dict = {}
        for kind, title in sl:
            if kind in ("plot", "plots"):
                sec = title.split(" · ")[0]
                per[sec] = per.get(sec, 0) + 1
        assert per and max(per.values()) <= 3, per
        # the automatic report (RP-1: findings first - no slide per statistic's plot): its four tracking plots are two
        # slides and a grid; the written report of every signal: the grid of six, the rest named in its notes
        assert ("plots", section) in sl and len(sl) <= limit, sl
    grid = page.split('<section class="slide plots"')[-1].split("</section>")[0]      # the statistics' grid, last
    assert 2 <= grid.count("<img") <= 6 and 'class="notes"' in grid and "BARO[0].Press" in grid
    short, _ = _make(tmp_path, "copter.short.html", ["copter_flight.bin"], None, "deck", "short")
    assert '<section class="slide plots"' not in open(short, encoding="utf-8").read()


def test_a_hebrew_lecture_keeps_latin_plot_titles_off_its_titles(tmp_path):
    """A2: "ההקלטה · BARO[0].Press [Pa]" read "[Pa] BARO[0].Press · ההקלטה" - in Hebrew a plot slide is titled by its
    section and the plot's title is on its caption line; a mixed line is set right to left; the counter reads 3 / 16."""
    out, _ = _make(tmp_path, "copter.lec.he.html", ["copter_flight.bin"], "# T\n\n## מול הפקודה\n\n[[tracking]]\n\n" + MANY_PLOTS["he"].split("\n\n", 1)[1], "deck", "lecture", "he")
    page = open(out, encoding="utf-8").read()
    for kind, title in _slides(page):
        if kind in ("plot", "plots"):
            assert not re.search(r"[A-Za-z]", title), title
    assert re.search(r'<figcaption dir="rtl"[^>]*>[^<]*מול הפקודה', page)
    assert re.search(r'<figcaption dir="ltr"[^>]*>BARO\[0\]\.Press', page)
    assert '<span class="no" dir="ltr">3 / ' in page and 'dir="auto"' not in page
