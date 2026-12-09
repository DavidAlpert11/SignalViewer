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
