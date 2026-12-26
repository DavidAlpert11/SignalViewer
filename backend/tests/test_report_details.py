"""GEN round 5, D10: three people said the automatic report is too long. The first page, the map and the plot of each finding are the report; every table a
reader looks up is under *Details* - closed in the page, an appendix in a printed one - and nothing is left out."""
import os
import re

import pytest

from app import autoreport, reportdoc
from app.reportparts import scan
from app.store import Store
from test_said_numbers import matrix  # noqa: F401

PLAIN = lambda h: re.sub(r"<[^>]+>", " ", h)                                                         # noqa: E731


def _make(path, out, kind="auto", lang="en", doc=None):
    s = Store()
    rid = s.open_file(path).id
    autoreport.make(s, [rid], out, lang=lang, kind=kind, doc=doc)
    return s, rid


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_page_opens_with_the_findings_and_their_plots_and_the_rest_is_closed(matrix, tmp_path, lang):  # noqa: F811
    out = str(tmp_path / "r.html")
    s, rid = _make(matrix["05"], out, lang=lang)
    page = open(out, encoding="utf-8").read()
    top = re.findall(r'<details class="sec sec2[^"]*"( open)?><summary><h2[^>]*>([^<]*)', page)
    assert [bool(o) for o, _h in top].count(True) == 1 and top[0][0], top          # what went off, with its plots
    assert [h for o, h in top if h.strip() in reportdoc.DETAILS and not o], top
    text = autoreport.ready_text("auto", scan(s, [rid]), lang)
    head, rest = re.split(r"\n## (?:Details|פרטים)[^\n]*", text)
    assert all(x not in head for x in ("[[tracking]]", "[[overview", "[[chain table", "[[moments", "[[health", "[[method]]"))
    assert all(x in rest for x in ("[[tracking]]", "[[overview | table]]", "[[chain table | recorded]]", "[[moments | run, quiet]]", "[[health | quiet]]", "[[method]]"))


def test_the_stages_tables_are_closed_in_the_page_also_while_it_is_written(matrix, tmp_path):  # noqa: F811
    s = Store()
    rid = s.open_file(matrix["04"]).id
    text = autoreport.ready_text("chain", scan(s, [rid]), "en")
    body, items, _ = autoreport.prepare(s, text, [rid], "en")
    base = {"title": "", "lang": "en", "theme": "light", "text": body, "notes": [], "assets": {}}
    for preview in (True, False):
        page = reportdoc.build_doc(s, {**base, "items": [dict(x) for x in items], "preview": preview}, "html", str(tmp_path / "x.html"))
        got = re.findall(r'<details class="sec sec\d sec-more"( open)?><summary><h4[^>]*>Every check of this stage', page)
        assert len(got) >= 4 and not any(got), (preview, got)
        inner = re.findall(r'sec-more"><summary><h4[^>]*>Every check of this stage.*?</details>', page, re.S)
        assert not any('class="plot' in x for x in inner), "the plot of what is off is shown, not looked up"


def test_a_printed_report_has_them_as_an_appendix_and_loses_nothing():
    text = "# T\n\nanswer\n\n## Guidance\n\nmissed\n\n#### Every check of this stage\n\ntable A\n\n### Sub\n\nkept\n\n## Details - the numbers behind these pages\n\n### Loops\n\ntable B\n\n## Conclusion\n\nmine"
    blocks = reportdoc.parse(text)
    got = reportdoc.appendix(blocks)
    words = lambda bs: [b.get("text", b["t"]) for b in bs]                                           # noqa: E731
    assert words(got) == ["T", "answer", "Guidance", "missed", "Sub", "kept", "Conclusion", "mine", "pagebreak", "Appendix - details", "Guidance", "table A", "Loops", "table B"]
    mine = reportdoc.parse("# T\n\n## Results\n\nx\n\n#### A table\n\ny")
    assert reportdoc.appendix(mine) == mine              # a report with headings of its own is as it was


def test_the_printed_files_hold_every_table(matrix, tmp_path):  # noqa: F811
    docx = pytest.importorskip("docx")
    out = str(tmp_path / "r.docx")
    _make(matrix["07"], out)
    d = docx.Document(out)
    heads = [p.text for p in d.paragraphs if p.style.name.startswith("Heading")]
    k = heads.index("Appendix - details")
    assert any("Departures" in h for h in heads[:k]) and any("Commanded vs actual" in h for h in heads[k:]) and any("How it was checked" in h for h in heads[k:]), heads


def test_a_response_is_whole_and_its_command_dashed_in_every_plot(matrix):  # noqa: F811
    """The command was blue in one chart of a report and orange in the next."""
    for k in ("04", "05"):
        s = Store()
        rid = s.open_file(matrix[k]).id
        body, items, _ = autoreport.prepare(s, "[[gaps]]\n\n[[tracking]]\n\n[[chain]]", [rid], "en")
        from app.reportparts import expand_all
        expand_all(s, body, items, "en")
        looks = {}
        for pl in [q for it in items for q in it.get("plots") or []]:
            for x in pl["signals"]:
                if x["id"].startswith(rid + "/") and len(pl["signals"]) > 1 and re.search(r"(cmd|command|fin2( \[deg\])?|steerAngleDeg)$|_cmd \[|Cmd", x["id"]):
                    looks.setdefault(x["id"], set()).add((x["color"], x.get("lineStyle") or x.get("style") or x.get("dash") or ""))
        assert looks and all(len(v) == 1 for v in looks.values()), looks
