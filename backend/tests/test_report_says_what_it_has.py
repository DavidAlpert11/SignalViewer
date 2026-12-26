"""A report of a servo bench said "what departed, in this order: aims, navigation, control", "where the mode changed, a position that jumped", "in 1 of 2 runs"
of two files that have nothing in common, and called an ordinary step the largest error. A sentence comes from what the recording has."""
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

from app.autoreport import prepare, ready_text
from app.reportparts import expand_all, scan
from app.store import Store

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tools", "recordings"))
from test_one_step_number import _bench  # noqa: E402


def _text(s, rids, kind="auto", lang="en"):
    body, items, _ = prepare(s, ready_text(kind, scan(s, rids), lang, {}, for_file=True), rids, lang)
    out = expand_all(s, body, items, lang)[0]
    assert not [it for it in items if it.get("kind") == "error"], items
    return re.sub("[\u2066-\u2069]", "", out)


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    import variants
    d = tmp_path_factory.mktemp("two")
    at = _bench(5, noise=0.05)[3]
    a = float(at[14])
    for name, stuck in (("bench.csv", (a - 0.02, a + 3.3)), ("bench_ok.csv", None)):
        t, cmd, pos, _ = _bench(5, stuck, 0.05)
        pd.DataFrame({"Time": t, "Arm_Command_deg": cmd, "Arm_Response_deg": pos}).to_csv(d / name, index=False, float_format="%.5f")
    variants.faulty(2)[3].iloc[::4].to_csv(d / "flight.csv", index=False, float_format="%.6f")
    return d


def test_a_bench_reads_as_a_bench(files):
    s = Store()
    rid = s.open_file(str(files / "bench.csv")).id
    text = _text(s, [rid])
    for word in ("aims", "navigation, control", "mode changed", "jumped", "leaving the ground", "GNSS"):
        assert word not in text, word
    assert "what stands out:" in text and "in time order: what stood out and when it was over." in text
    cap = next(ln for ln in _plots(s, rid) if "RMS" in ln)                    # the plot of the pair: the fault first, the step called a step
    assert re.match(r"\**Arm_Response_deg", cap) and "is the command's own step" in cap and "Largest error" not in cap


def _plots(s, rid):
    items = [{"kind": "part", "part": "tracking", "arg": "", "opts": [], "runs": [rid]}]
    expand_all(s, "⟦0⟧", items, "en")
    return [re.sub("[\u2066-\u2069]", "", str(p.get("caption") or "")) for it in items for p in it.get("plots") or []]


def test_two_files_that_have_nothing_in_common_are_not_two_runs(files):
    s = Store()
    rids = [s.open_file(str(files / n)).id for n in ("bench.csv", "flight.csv")]
    text = _text(s, rids)
    assert " of 2 runs" not in text and "[[comparison" not in text
    assert "**bench.csv** - One departure: Arm_Response_deg" in text and "**flight.csv** - " in text and "At a glance" not in text.split("\n## ")[0]          # (whose distance?)


def test_two_runs_of_one_bench_are(files):
    s = Store()
    rids = [s.open_file(str(files / n)).id for n in ("bench.csv", "bench_ok.csv")]
    assert "in 1 of 2 runs: bench.csv" in _text(s, rids)


def test_a_comparison_with_nothing_to_compare_says_nothing_in_a_file(files):
    s = Store()
    rid = s.open_file(str(files / "bench.csv")).id
    for final, want in ((True, ""), (False, "open two or more")):
        items = [{"kind": "part", "part": "comparison", "arg": "", "opts": [], "runs": [rid]}]
        md, _ = expand_all(s, "⟦0⟧", items, "en", final=final)
        assert items[0]["kind"] != "error" and (want in md if want else not md.strip())
