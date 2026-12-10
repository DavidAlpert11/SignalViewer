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
    assert s["slides"][2]["points"] == ["The roll rings twice after each step."]  # a section: its first sentence
    assert "It settles in 2 s." in s["slides"][2]["notes"]                         # the rest in the notes
    lec = outline(blocks, [], "lecture", "")
    titles = [x["title"] for x in lec["slides"]]
    assert titles == ["A test", "In short", "The roll", "The roll · Its cause", "Next"]
    roll = lec["slides"][2]
    assert roll["points"][:3] == ["The roll rings twice after each step.", "a point", "another"]
    assert roll["math"] == ["\\zeta = 0.5"] and roll["table"] == {"head": ["a", "b"], "rows": [["1", "2"]]}


def test_a_short_section_of_subsections_gives_a_slide_each():
    text = "# T\n\nThe answer.\n\n## Stage by stage\n\n### One\n\nFirst stage is fine.\n\n### Two\n\nSecond one fails.\n"
    s = outline(parse(text), [], "short", "")
    assert [x["title"] for x in s["slides"]] == ["T", "Stage by stage · One", "Stage by stage · Two"]


def _make(tmp_path, name, files, doc, fmt, deck, lang="en"):
    st = Store()
    rids = [st.open_file(os.path.abspath(os.path.join(EX, f))).id for f in files]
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
