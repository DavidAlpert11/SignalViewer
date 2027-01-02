"""RL-H - loading and small UI from the reviews (docs/dev/review_lecturer.md 3.7 / 3.8, review_student.md N3 / N6,
the CSV unit ending, TASKS' "Later" 7 / 9).

    python -m pytest tests/e2e/test_rl_loading.py -q
"""
import json
import os
import shutil

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, env, frames, goto_folder, open_files, pg, sig  # noqa: E402,F401


def test_open_dialog_starts_in_a_folder_that_is_there(pg):
    """lecturer 3.7: the folder it last showed is gone (a session's folder moved) - the nearest folder still there"""
    parent = os.path.join(pg.env["out"], "rl_parent")
    gone = os.path.join(parent, "moved", "lab")
    os.makedirs(gone, exist_ok=True)
    shutil.copy(os.path.join(pg.env["data"], "run_a.csv"), os.path.join(parent, "here.csv"))
    pg.keyboard.press("Control+o")
    goto_folder(pg, gone)
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog .crumbs", state="detached")
    shutil.rmtree(os.path.join(parent, "moved"))
    pg.keyboard.press("Control+o")
    want = os.path.abspath(parent)
    pg.wait_for_function(f"document.querySelector('.crumbs input') && document.querySelector('.crumbs input').value === {json.dumps(want)}",
                         timeout=20000)
    pg.locator(".dialog .dialog-body .fs-row", has_text="here.csv").wait_for()
    assert "not found" not in pg.locator(".dialog").first.inner_text()


def test_the_folder_is_there_when_the_page_has_read_its_answer(pg):
    """goto_folder went on at the first bytes of the answer: closed and opened again at once, the dialog was in the folder of before (seen on
    GitHub as a request with no answer). Here the page reads the listing of this folder a while after its first bytes."""
    lab = os.path.join(pg.env["out"], "rl_read")
    os.makedirs(lab, exist_ok=True)
    pg.evaluate("""() => { const json = Response.prototype.json; Response.prototype.json = async function () {
        const r = await json.call(this);
        if (this.url.endsWith('/api/fs/list') && r.path?.endsWith('rl_read')) { await new Promise((go) => setTimeout(go, 700)); window.__read = true; }
        return r; }; }""")
    pg.keyboard.press("Control+o")
    goto_folder(pg, lab)
    assert pg.evaluate("window.__read === true")


def test_a_late_completion_does_not_open_the_list_over_the_folder(pg):
    """The completion asked for a typed path is answered after Enter listed that folder: its list is not opened over it (it took
    the Esc meant for the dialog)."""
    lab = os.path.join(pg.env["out"], "rl_late", "lab")
    os.makedirs(lab, exist_ok=True)
    held = []
    pg.keyboard.press("Control+o")
    pg.wait_for_function("document.querySelector('.crumbs input') && document.querySelector('.crumbs input').value !== ''")
    pg.route("**/api/fs/complete", lambda route: held.append(route))
    with pg.expect_request("**/api/fs/complete"):
        pg.fill(".crumbs input", lab)
    with pg.expect_response("**/api/fs/list"):
        pg.press(".crumbs input", "Enter")
    pg.wait_for_function("document.querySelectorAll('.dialog .dialog-body .fs-row').length === 0")          # the empty folder is listed
    with pg.expect_response("**/api/fs/complete") as late:
        held[0].continue_()
    late.value.finished()
    frames(pg)
    assert not pg.locator("#fs-complete").count()
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog .crumbs", state="detached")


def test_copy_as_matlab_code(pg):
    """N3 (student review): Copy as MATLAB code beside Copy as pandas code - a CSV through readtable"""
    open_files(pg, "run_a.csv")
    sig(pg, "Speed").click()
    pg.locator(".plot-more").first.click(); pg.locator(".menu.ctx button", has_text="Save / export").hover()
    pg.click("text=Copy as MATLAB code")
    pg.wait_for_selector(".toast:has-text('MATLAB')")
    clip = pg.evaluate("navigator.clipboard.readText()")
    assert 'run_a.csv", "VariableNamingRule", "preserve");' in clip and '"Speed"' in clip and "head(T)" in clip


def test_strip_says_its_length_is_one_files(pg):
    """N6 (student review): with two files, the strip's length is said to be this file's, not the time bar's"""
    open_files(pg, "run_a.csv", "run_c.csv")
    pg.locator(".ov-strip .ov-sum").wait_for(timeout=15000)
    assert pg.locator(".ov-strip .ov-sum").inner_text().startswith("this file:")
    assert "every open file" in (pg.locator(".ov-strip .ov-file").get_attribute("title") or "")


def test_one_shortcut_spelling(pg):
    """D-7: the palette, Help and the File menu write a shortcut one way (Ctrl+Shift+O)"""
    pg.keyboard.press("Control+k"); pg.keyboard.type("open session")
    pg.locator(".pal-item", has_text="Open session").first.wait_for()
    assert pg.locator(".pal-item", has_text="Open session").first.locator(".pal-keys").inner_text().strip() == "Ctrl+Shift+O"
    pg.keyboard.press("Escape")
    pg.keyboard.press("?")
    pg.wait_for_selector("table.keys tr")
    assert pg.locator(".help-filter").input_value() == ""                # "?" opens Help, it is not typed into its filter
    keys = pg.locator("table.keys").first.inner_text()
    assert "Ctrl+Shift+O" in keys and "⇧" not in keys and "Ctrl O" not in keys
