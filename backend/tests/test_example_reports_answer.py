"""RP 7: every example's report answers on its first screen - its question (or, for the lecture, what is learnt)
and its answer before the first section, which the HTML folds (RP 2); no [[toc]] that only repeats the folded
headings. The reports are written by their generators (svcore/example_data/make_*.py)."""
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
REPORTS = sorted(p for p in EXAMPLES.glob("*/*_report*.md"))


def test_all_fourteen_reports_are_found():
    # RL: the homework's report the fourteenth
    assert len([p for p in REPORTS if not p.name.endswith(".he.md")]) == 14
    assert len(REPORTS) == 28


@pytest.mark.parametrize("path", REPORTS, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_the_answer_comes_before_the_first_section(path: Path):
    text = path.read_text(encoding="utf-8")
    head = text.split("\n## ", 1)[0]
    assert "[[toc]]" not in text
    assert ("**התשובה:**" if path.name.endswith(".he.md") else "**The answer:**") in head
    # two short lines, not a section's worth: the details stay folded below
    answer = [ln for ln in head.splitlines()[1:] if ln.startswith("**")]
    assert 1 <= len(answer) <= 2 and all(len(ln) < 600 for ln in answer)
