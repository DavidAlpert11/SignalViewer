"""E2: a study open in the app while the command line works on it - the page sees the change by itself, a save keeps both
sides, a setting changed on both is asked about, and the second runner is told who runs."""
import json
import os
import subprocess
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, goto_folder  # noqa: E402,F401
from test_sweeps_mid_study import STUDY, _two_rounds  # noqa: E402
from test_sweeps_flow import _bar_menu  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _cli(*args):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "cli.py"), *args], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return r.stdout


def _file(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _edit(pg, batch):
    """An edit of the open study, unsaved: the same action the panels use."""
    pg.evaluate("b => window.__svStudy.edit((s) => ({ ...s, next: { ...(s.next || {}), batch: b } }))", batch)


def _save(pg):
    _bar_menu(pg, "Study", "Save the study")


def test_the_command_line_and_the_page_keep_each_others_changes(pg):
    path = _two_rounds(pg, "e2_two")
    _edit(pg, 5)
    _cli("study-set", path, "--stop-rounds", "7")
    pg.wait_for_function(f"{STUDY}.study.next.stop?.max_rounds === 7", timeout=15000)          # seen by itself
    assert pg.evaluate(f"{STUDY}.study.next.batch") == 5                                        # what was typed stays
    _save(pg)
    pg.wait_for_function(f"JSON.parse({STUDY}.saved).next.batch === 5", timeout=15000)
    d = _file(path)
    assert d["next"]["batch"] == 5 and d["next"]["stop"]["max_rounds"] == 7 and len(d["history"]) == 2


def test_changed_on_both_sides_asks_which(pg):
    path = _two_rounds(pg, "e2_both")
    _edit(pg, 5)
    _cli("study-set", path, "--batch", "9")
    _save(pg)
    dialog = pg.locator(".dialog", has_text="changed in two places")
    dialog.wait_for(timeout=15000)
    assert "how the next round is chosen" in dialog.inner_text()
    assert _file(path)["next"]["batch"] == 9                                                    # nothing written yet
    assert dialog.locator("select option").count() == 2
    dialog.locator("button.primary").click()                                                    # mine is offered first
    pg.wait_for_function(f"JSON.parse({STUDY}.saved).next.batch === 5", timeout=15000)
    assert _file(path)["next"]["batch"] == 5
