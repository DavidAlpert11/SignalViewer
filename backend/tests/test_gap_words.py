"""The report's words of a gap are the map's (gap_words.json; the page's side: frontend/src/components/globe/gap.test.ts)."""
import json
import os

import pytest

import gap_words

with open(os.path.join(os.path.dirname(__file__), "gap_words.json"), encoding="utf-8") as _f:
    KEPT = json.load(_f)["cases"]


@pytest.mark.parametrize("case", sorted(KEPT))
def test_the_report_says_it_as_the_map_does(case):
    c = KEPT[case]
    assert c["gaps"] == gap_words.CASES[case] and [gap_words.said(c["gaps"], x) for x in ("en", "he")] == [c["en"], c["he"]]


def test_nothing_for_no_gap():
    from app.gap_seen import line
    assert line([], str) == ""
