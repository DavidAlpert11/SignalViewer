"""WA-4: a report written about two recordings does not change when others are opened later (it said "5 of 5 signals differ
a lot", and after two more files were opened "The files are the same in every compared signal").

    python -m pytest tests/e2e/test_report_about.py -q
"""
import os
import re

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_files, pg  # noqa: E402,F401
from test_align_once import _run  # noqa: E402


def _preview(pg, want):
    """The report's own text once it says `want` (the preview is built again a moment after a change)."""
    f = pg.frame_locator("iframe.rd-frame").locator("body")
    f.get_by_text(re.compile(want)).first.wait_for(timeout=60000)
    return f.inner_text()


def test_a_recording_opened_later_is_not_in_the_report(pg):
    for name, later, dt, bias in (("ab_a", 0.0, 0.01, 0.0), ("ab_b", 0.0, 0.02, 4.0), ("ab_c", 0.0, 0.05, 0.0), ("ab_d", 0.0, 0.05, 0.0)):
        _run(os.path.join(pg.env["data"], name + ".csv"), later, dt, bias)
    open_files(pg, "ab_a.csv", "ab_b.csv")
    pg.get_by_role("tab", name="Report").or_(pg.get_by_role("button", name="Report", exact=True)).first.click()
    pg.click(".rd-start-auto-go")
    before = _preview(pg, "Differences between the files")
    assert "ab_a.csv" in before and "Compared" in before
    said = re.search(r"Compared .*", before).group(0)
    assert pg.locator(".rd-about").count() == 0                       # nothing to say while its files are the open ones
    open_files(pg, "ab_c.csv", "ab_d.csv")
    pg.locator(".rd-about").wait_for()
    assert "ab_c.csv" in pg.locator(".rd-about").inner_text()
    pg.wait_for_timeout(2500)                                          # the preview had time to be built again
    after = _preview(pg, "Differences between the files")
    assert said in after and "ab_c.csv" not in after
    pg.click(".rd-about-add")
    _preview(pg, r"ab_c\.csv")
    assert pg.locator(".rd-about").count() == 0
