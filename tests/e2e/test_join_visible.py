"""MR6 (owner, 2026-12-16): joining files of one flight made visible. He did not know files can be joined (1.57.0, RG).
Now: select two or more files in the file list (Ctrl+click their rows) -> right-click -> *These are one recording
(join)*, also Ctrl+K; when the automatic offer went without a Join, a small *Join?* chip stays on those files' rows; a
joined recording shows its files under it, folded, with *Split into its files*.

    python -m pytest tests/e2e/test_join_visible.py -q
"""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, open_files, pg  # noqa: E402,F401

GROUPS = "window.__sv.state().runs.filter((r) => r.format === 'group')"
HEADS = ".tree .run-head:not(.ugroups-head)"


def _csv(path, header, start, rows, f):
    if os.path.exists(path):
        return
    lines = [",".join(header)] + [",".join([f"{start + i / 10:.1f}"] + [f"{v:.4f}" for v in f(i)]) for i in range(rows)]
    with open(path, "wb") as fh:
        fh.write(("\n".join(lines) + "\n").encode())


@pytest.fixture(autouse=True)
def _files(pg):
    d = pg.env["data"]
    # one flight in two files (the same time, a shared name, other signals): the app offers to join them
    _csv(os.path.join(d, "flt3_6dof.csv"), ["Time", "lat", "lon", "alt"], 0, 300, lambda i: (32 + i * 1e-5, 34 + i * 1e-5, i * 0.3))
    _csv(os.path.join(d, "flt3_nav.csv"), ["Time", "nav_lat", "nav_lon"], 0, 300, lambda i: (32 + i * 1.1e-5, 34 + i * 0.9e-5))
    # two files the app does not take for one recording (other times, other names) - joined by hand
    _csv(os.path.join(d, "cruise.csv"), ["Time", "speed"], 0, 300, lambda i: (20 + i * 0.01,))
    _csv(os.path.join(d, "landing.csv"), ["Time", "flaps"], 100, 300, lambda i: (i % 3,))
    yield


def test_select_files_right_click_join_parts_folded_split_and_ctrl_k(pg):
    open_files(pg, "cruise.csv", "landing.csv")
    assert S(pg, "s.toasts.filter((x) => x.key === 'rg-offer').length") == 0            # not offered: by hand
    heads = pg.locator(HEADS)
    heads.nth(1).wait_for()
    assert heads.count() == 2
    heads.nth(0).click(modifiers=["Control"])
    heads.nth(1).click(modifiers=["Control"])
    pg.wait_for_function("window.__sv.state().fileSel.length === 2")
    assert pg.locator(".run-head.file-picked").count() == 2
    heads.nth(1).click(button="right")
    pg.locator(".menu.ctx button", has_text="These are one recording").click()
    pg.wait_for_function(GROUPS + ".length === 1", timeout=20000)
    ids = S(pg, "s.runs.filter((r) => r.format !== 'derived' && r.format !== 'group').map((r) => r.id).sort()")
    assert sorted(S(pg, "s.ws.recordingGroups[0].members")) == ids
    assert S(pg, "s.fileSel.length") == 0
    # the joined recording lists its files under it, folded: they are not listed again at the top
    pg.wait_for_function(f"document.querySelectorAll('{HEADS}').length === 1")
    parts = pg.locator(".rg-parts")
    assert "Its files (2)" in parts.inner_text()
    assert pg.locator(".run-head.rg-part").count() == 0
    parts.click()
    pg.wait_for_function("document.querySelectorAll('.run-head.rg-part').length === 2")
    # Split into its files: two files at the top again
    parts.locator(".rg-split").click()
    pg.wait_for_function(GROUPS + ".length === 0", timeout=20000)
    pg.wait_for_function(f"document.querySelectorAll('{HEADS}').length === 2")
    assert pg.locator(".rg-parts").count() == 0
    # Ctrl+K: the selected files joined the same way
    heads.nth(0).click(modifiers=["Control"])
    heads.nth(1).click(modifiers=["Control"])
    pg.wait_for_function("window.__sv.state().fileSel.length === 2")
    pg.evaluate("document.activeElement && document.activeElement.blur && document.activeElement.blur()")
    pg.keyboard.press("Control+k"); pg.fill(".palette-input", "These are one recording"); pg.keyboard.press("Enter")
    pg.wait_for_function(GROUPS + ".length === 1", timeout=20000)


def test_the_join_chip_stays_after_the_offer_went(pg):
    open_files(pg, "flt3_6dof.csv", "flt3_nav.csv")
    toast = pg.locator(".toast", has_text="look like they go together")
    toast.wait_for(timeout=30000)
    assert pg.locator(".mrj-chip").count() == 0                       # the offer speaks for itself while it is up
    toast.locator("button[aria-label='Dismiss']").click()             # dismissed without Join
    chips = pg.locator(".mrj-chip")
    chips.nth(1).wait_for(timeout=5000)
    assert chips.count() == 2 and "6dof, nav" in chips.first.get_attribute("title")      # the parts it would join
    chips.first.click()
    # IV4: the chip asks - one recording in parts opens the Join dialog with the set's files ticked
    pg.locator(".toast", has_text="look like they go together").locator("button", has_text="One recording, in parts").click()
    pg.locator("[data-testid=join-go]").click()
    pg.wait_for_function(GROUPS + ".length === 1", timeout=20000)
    assert S(pg, "s.ws.recordingGroups[0].name") == "flt3"
    pg.wait_for_selector(".mrj-chip", state="detached")
    # one Undo: the two files again, the chip back on their rows
    pg.evaluate("document.activeElement && document.activeElement.blur && document.activeElement.blur()")
    pg.keyboard.press("Control+z")
    pg.wait_for_function(GROUPS + ".length === 0", timeout=20000)
    pg.locator(".mrj-chip").nth(1).wait_for(timeout=10000)
