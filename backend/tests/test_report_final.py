"""The automatic report, second pass: counts that read right, no editing hints in a delivered file, one unit style, and the
other findings of the audit (autoreport2)."""
from app.reportparts_base import Part
from app.reportparts_chain import _table
from app.reportparts_health import sentence, _count
from app.report_words import WORDS


def test_a_count_of_one_reads_in_the_singular_in_both_languages():
    f = {"code": "stepResponse", "level": "ok", "vals": {"meas": "Alt", "n": 1, "os": 3, "settle": 2}}
    assert sentence(f, "en") == "Alt: 1 step – overshoot up to 3 %, settled within 2 s"
    assert "מדרגה אחת" in sentence(f, "he")
    f["vals"]["n"] = 4
    assert "4 steps" in sentence(f, "en") and "4 מדרגות" in sentence(f, "he")
    f = {"code": "logErrors", "level": "error", "vals": {"n": 1, "first": "x"}}
    assert sentence(f, "en") == "1 error in the log – first: x"
    f = {"code": "gpsFix", "level": "error", "vals": {"n": 1}}
    assert sentence(f, "en") == "GPS 3D fix lost once"
    assert _count(WORDS["en"], "healthProblems", 1) == "1 problem" and _count(WORDS["en"], "healthWarnings", 5) == "5 warnings"
    assert _count(WORDS["he"], "healthProblems", 1) == "בעיה אחת"


def _verdict(lang, bad, lim, dbt):
    p = Part(None, [], {}, lang)
    rows = [{"stage": "control", "label": "x", "status": s, "text": "t"} for s, n in (("error", bad), ("limit", lim), ("doubt", dbt)) for _ in range(n)]
    _table(p, {"table": rows, "statusWords": {"error": "e", "limit": "l", "doubt": "d", "ok": "o"}}, lang, "", False)
    return p.md[-1]


def test_the_chain_verdict_has_plurals():
    assert _verdict("en", 1, 2, 0).startswith("**Verdict: 1 error, 2 limitations, 0 doubtful**")
    assert _verdict("en", 6, 1, 1).startswith("**Verdict: 6 errors, 1 limitation, 1 doubtful**")
    assert "שגיאה אחת, 2 מגבלות" in _verdict("he", 1, 2, 0)


# ---------------------------------------------------------------- editing hints: the preview keeps them, a delivered file has none
import numpy as np
import pandas as pd
import pytest

from app import autoreport
from app.reportparts import expand_all
from app.store import Store

HINTS = ("| top N", "| plots N", "[[runs max", "| ref NAME", "| ref שם", "ליותר")


@pytest.fixture()
def many(tmp_path):
    st, rids = Store(), []
    t = np.arange(0, 20, 0.05)
    rng = np.random.default_rng(3)
    for k in range(6):
        df = pd.DataFrame({"time": t, **{"s%d" % j: np.sin(t * (1 + j / 7) + k) + rng.normal(0, 0.01, len(t)) for j in range(90)}})
        p = tmp_path / ("run%d.csv" % k)
        df.to_csv(p, index=False)
        rids.append(st.open_file(str(p)).id)
    return st, rids


def _expand(st, rids, final, lang="en"):
    items = [{"kind": "part", "part": x, "arg": "", "opts": o, "runs": rids[:1] if x == "overview" else rids} for x, o in (("overview", ["top 10", "plots 2"]), ("runs", []))]
    return expand_all(st, "⟦0⟧\n\n⟦1⟧", items, lang, final)[0]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_preview_keeps_the_editing_hints_and_a_final_part_has_none(many, lang):
    st, rids = many
    preview, final = _expand(st, rids, False, lang), _expand(st, rids, True, lang)
    assert "[[runs max" in preview and "| top N" in preview and "| plots N" in preview
    assert not any(h in final for h in HINTS), [h for h in HINTS if h in final]
    assert "{h}" not in final


def test_the_command_line_report_has_no_editing_hints(many, tmp_path):
    st, rids = many
    out = str(tmp_path / "r.html")
    autoreport.make(st, rids[:1], out, "html", "en", "light", None, "# R\n\n[[overview | top 10, plots 2]]")
    page = open(out, encoding="utf-8").read()
    assert "runs max" not in page and "top N" not in page and "plots N" not in page
    assert "more signals are not plotted here" in page          # the sentence stays, only its hint goes


def test_only_the_preview_request_keeps_the_hints(many):
    from app.reportdoc import build_doc_html
    st, rids = many
    req = {"text": "# R\n\n⟦0⟧", "lang": "en", "items": [{"kind": "part", "part": "overview", "arg": "", "opts": ["top 10", "plots 2"], "runs": rids[:1]}]}
    assert "| top N" in build_doc_html(st, {**req, "preview": True})
    assert "| top N" not in build_doc_html(st, req)
