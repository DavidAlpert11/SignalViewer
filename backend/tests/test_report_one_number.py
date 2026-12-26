"""REP class 3: in a built report no quantity of one signal appears with two different values under the same words. The report
is walked as a reader reads it: every table cell under its header, every sentence that gives a signal a number."""
import os
import re

import pytest

from app import autoreport
from app.store import Store

HERE = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(HERE, "..", "..", "examples")
FILES = ["gnc_end_to_end/mission_run.csv", "copter_flight.bin", "can_bus/vehicle.log", "bench/pump_run_08.parquet", "report_demo/mission_gust.csv"]
NUM = r"(-?\d+(?:\.\d+)?)"
# what a sentence says of a signal: (the words, the pattern - group 1 the signal, group 2 the number)
SAID = [("largest", r"([\w.\[\]]+)(?: \[[^\]]*\])? was (?:off by )?up to " + NUM), ("largest", r"([\w.\[\]]+) was up to " + NUM + r"[^|]*? away from its command"),
        ("usual error", r"usual (?:for|error of) ([\w.\[\]]+)(?: here)?:? ?(?:with its delay taken out )?\(?" + NUM + " m")]


def _cells(line):
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def quantities(md):
    """{(signal, the words): {the numbers said}}"""
    out = {}

    def put(sig, words, num):
        out.setdefault((sig.replace("\u2068", "").replace("\u2066", "").replace("\u2069", ""), words), set()).add(num)
    text = md.replace("\u2068", "").replace("\u2066", "").replace("\u2069", "").replace("**", "")
    lines = text.split("\n")
    section = ""
    for i, ln in enumerate(lines):
        if ln.startswith("#"):
            section = ln.strip("# ")
        for words, pat in SAID:
            for m in re.finditer(pat, ln):
                more = re.search(r"(?:more|larger gap) \(" + NUM, ln[m.end():])
                put(m.group(1), words, more.group(1) if more and words == "largest" else m.group(2))
        if re.match(r"^\|(?:\s*:?-+:?\s*\|)+$", ln) and i:
            head = _cells(lines[i - 1])
            title = next((x for x in reversed(lines[max(0, i - 4):i - 1]) if x.strip()), "")
            for row in lines[i + 1:]:
                if not row.startswith("|"):
                    break
                c = _cells(row)
                if "Commanded" in head:
                    for h, v in zip(head[2:], c[2:]):
                        if h in ("RMS error", "Max error", "Overshoot", "Settling (s)", "Delay (s)"):
                            put(re.sub(r" \[.*", "", c[1]), {"Max error": "largest"}.get(h, h), v.replace(" %", ""))
                elif head[:1] == ["Object"] and c[1] in ("horizontal error", "horizontal distance") and "Position" in title:
                    put(c[0], "largest", c[head.index("Max")])
                    put(c[0], "RMS", c[head.index("RMS")])
                elif "What was off" in head and " away from " in c[1]:
                    # a larger one, while it answered its command's own step, is said beside it and is then the largest
                    more = re.search(r"(?:more|larger gap) \(" + NUM, c[3])
                    put(c[1].split(" away from ")[0], "largest", (more or re.match(NUM, c[2])).group(1))
    # a stage's row of the chain: its own words for the same things
    for m in re.finditer(r"\| Navigation \| ([\w.]+) \|[^|]*\| up to " + NUM + " m from the truth", text):
        put(m.group(1), "largest", m.group(2))
    return out


def same(a, b):
    """The same number written with fewer digits is the same number."""
    x, y = float(a), float(b)
    d = min(len(q.split(".")[1]) if "." in q else 0 for q in (a, b))
    return abs(x - y) <= 1.01 * 0.5 * 10 ** -d + 1e-9 or abs(x - y) <= 0.006 * max(abs(x), abs(y))


def disagree(md):
    out = []
    for key, vals in quantities(md).items():
        nums = [v for v in vals if re.fullmatch(NUM, v)]
        if any(not same(a, b) for a in nums for b in nums):
            out.append((key, sorted(nums)))
    return out


@pytest.mark.parametrize("name", FILES)
def test_no_quantity_has_two_values_under_the_same_words(tmp_path, name):
    st = Store()
    rid = st.open_file(os.path.join(EX, *name.split("/"))).id
    autoreport.make(st, [rid], str(tmp_path / "r.md"))
    md = (tmp_path / "r.md").read_text(encoding="utf-8")
    assert quantities(md), "the walk reads nothing of this report"
    assert disagree(md) == []


def test_the_walk_sees_a_disagreement():
    md = "ekf was off by up to 25.9 m\n\n| Object | Error | RMS | Max |\n|---|---|---|---|\n| ekf | horizontal error | 3 | 21.2 |\n"
    assert disagree(md.replace("| Object", "Position [m]\n\n| Object")) == [(("ekf", "largest"), ["21.2", "25.9"])]
