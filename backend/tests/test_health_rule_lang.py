"""RC4 (lecturer 3.6): a profile's limit that failed is said in the report's language in [[health]], as it is in
[[requirements]] - the check writes it in English (the CLI, the logs)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.reportparts_health import sentence  # noqa: E402

REQ = {"status": "fail", "message": "Roll: 3 times outside, first at 1.2 s; worst 4.5 above the upper limit at 2 s",
       "violations": 3, "first": 1.2, "worst": 4.5, "worstT": 2.0}
F = {"code": "rule", "level": "error", "vals": {"profile": "Lab", "name": "Roll", "msg": REQ["message"]}, "req": REQ}


def test_a_failed_limit_reads_in_hebrew_in_a_hebrew_report():
    he = sentence(F, "he")
    assert "times outside" not in he and "חריגות" in he and "1.200" in he
    assert sentence(F, "en").startswith("Roll – Roll: 3 times outside")


def test_a_finding_kept_from_before_has_no_req_and_stays_as_written():
    old = {k: v for k, v in F.items() if k != "req"}
    assert "3 times outside" in sentence(old, "he")
