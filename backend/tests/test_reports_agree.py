"""One recording, one answer: "Flight end to end" said "no problem found" of a flight whose thrust was gone, and the automatic report
put the thrust first. Every ready report of every recording of the matrix (tools/recordings/make.py) opens with the list's first
item (app/departures.py), and says that nothing stands out only where the list is empty."""
import os
import re
import sys

import pytest

from app.autoreport import prepare, ready_list, ready_text
from app.departures import departures
from app.reportparts import expand_all, scan
from app.store import Store

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
import make  # noqa: E402

ALL = ["%02d_" % k for k in range(1, 17)]
SOME = ALL if os.environ.get("SV_ALL") else ["02_", "07_", "12_", "14_", "16_"]
CLEAR = re.compile(r"no problem|nothing departs|no unusual|stands out: nothing|nothing stands out|nothing out of the ordinary|nothing to point out|לא נמצאה? בעיה|שום דבר לא בולט", re.I)


@pytest.fixture(scope="module")
def matrix(tmp_path_factory):
    d = tmp_path_factory.mktemp("matrix")
    was, make.H = make.H, str(d)
    try:
        make.main()
    finally:
        make.H = was
    return {n: next(str(p) for p in sorted(d.rglob("%s*" % n)) if p.is_file()) for n in ALL}


def _text(s, rids, kind, lang="en", **choice):
    body, items, _ = prepare(s, ready_text(kind, scan(s, rids), lang, choice), rids, lang)
    return re.sub("[\u2066-\u2069*]", "", expand_all(s, body, items, lang)[0])


@pytest.mark.parametrize("name", SOME)
def test_every_ready_report_opens_with_the_lists_first(matrix, name):
    s = Store()
    rid = s.open_file(matrix[name]).id
    items = departures(s, rid)["items"]
    kinds = [r["id"] for r in ready_list(scan(s, [rid]))]
    assert "auto" in kinds
    for kind in kinds:
        text = _text(s, [rid], kind)
        first = text.split("\n## ")[0]
        if items:
            head = re.sub("[\u2066-\u2069*]", "", items[0]["head"])
            assert head in first and not CLEAR.search(first), (name, kind, first[:900])
        else:
            assert CLEAR.search(first), (name, kind, first[:900])


def test_two_open_and_a_report_of_one_of_them(matrix):
    """the flight that lost its thrust, open beside a bench: the report of the flight says the flight's, and of both - both"""
    s = Store()
    a, b = s.open_file(matrix["07_"]).id, s.open_file(matrix["12_"]).id
    name, heads = s.get(b).name, [re.sub("[\u2066-\u2069*]", "", departures(s, r)["items"][0]["what"]) for r in (a, b)]
    one = _text(s, [a, b], "chain", flights=[name]).split("\n## ")[0]
    assert heads[1].split(" ")[0] in one and heads[0].split(" ")[0] not in one, one[:900]
    both = _text(s, [a, b], "auto").split("\n## ")[0]
    assert all(h.split(" ")[0] in both for h in heads) and not CLEAR.search(both), both[:1500]


def test_a_sound_flights_report_has_no_mark_of_doubt(matrix):
    """"Every actuator moved as it was told" stood under a half-moon: a mark follows its sentence, in the strip and on the sections"""
    from app.reportdoc import build_doc
    s = Store()
    rid = s.open_file(matrix["02_"]).id
    body, items, _ = prepare(s, ready_text("chain", scan(s, [rid]), "en", {}, for_file=True), [rid], "en")
    page = build_doc(s, {"text": body, "items": items, "lang": "en", "theme": "light", "title": "t", "notes": [], "assets": {}, "deck": "short", "path": "x.html"}, "html", "x.html")
    marks = [m for m in re.findall(r'<summary>.*?</summary>', page, re.S) if "which-part-is-off" not in m]      # (that table's marks are its rows' own)
    assert len(marks) > 5 and not [m for m in marks if re.search(r'sec-st">[^✔]*(?:limit|error|◐|✖)', m)], marks
    strip = page[page.index("The chain:"):][:3000].split("</p>")[0]
    assert "limit" not in strip and "error" not in strip, strip
