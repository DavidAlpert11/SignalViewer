"""SM-E15 (owner, 2026-12-22): Columns' Load / save - the columns kept as a template and loaded into another study, one
Undo back; a wrong line said; the File column only when asked for."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_workspace import _flow  # noqa: E402

SRC = "JSON.stringify(window.__svStudy.state().study.launcher.sources ?? {})"


def _menu(pg, text):
    pg.locator(".pl-file-menu").click()
    pg.locator(".menu.ctx button", has_text=text).first.click()


def test_columns_kept_as_a_template_and_loaded(pg):
    _open_case(pg, "bin_xml")
    _flow(pg, "columns")
    assert pg.locator(".pl-files").count() == 0 and pg.locator(".pl-file .su-source").count() == 3       # a file is set: shown
    _menu(pg, "Keep as a template")
    pg.locator(".dialog input").fill("Drone")
    pg.locator(".dialog .btn.primary").click()
    pg.wait_for_function("fetch('/api/sweeps/columns/templates').then((r) => r.json()).then((r) => r.templates.length === 1)")
    folder = pg.evaluate("fetch('/api/sweeps/columns/templates').then((r) => r.json()).then((r) => r.folder)")
    with open(os.path.join(folder, "Drone.csv"), encoding="utf-8-sig") as f:
        assert "distance,parameter,500:250:3000,../model/config.xml," in f.read()
    with open(os.path.join(folder, "Bad.csv"), "w") as f:
        f.write("name,role\nx,parameter\ny,speed\n")
    _open_case(pg, "one_at_a_time", again=True)
    _flow(pg, "columns")
    pg.wait_for_selector(".pl-cols tr[data-col=Kp]")
    assert pg.locator(".pl-file").count() == 0                                   # the File column: only when asked for
    pg.locator(".pl-files").click()
    pg.wait_for_selector(".pl-file .su-source")
    pg.locator(".pl-files").click()
    pg.wait_for_selector(".pl-file", state="detached")
    submit = pg.evaluate("JSON.stringify(window.__svStudy.state().study.launcher.submit)")
    _menu(pg, "Template: Drone")
    pg.wait_for_selector(".pl-cols tr[data-col=distance][data-role=param]")
    assert pg.locator(".pl-cols tr[data-col=Kp]").count() == 0 and "config.xml" in pg.evaluate(SRC)
    assert pg.evaluate("JSON.stringify(window.__svStudy.state().study.launcher.submit)") == submit
    set_language(pg, "he")
    pg.locator(".pl-file-menu").click()
    pg.wait_for_selector(".menu.ctx button")
    pg.screenshot(path="/tmp/cf_he.png")
    pg.keyboard.press("Escape")
    set_language(pg, "en")
    _menu(pg, "Template: Bad")
    pg.wait_for_function("document.body.innerText.includes('Line 3: the role')")
    assert pg.locator(".pl-cols tr[data-col=distance]").count() == 1             # nothing changed
    pg.keyboard.press("Control+z")
    pg.wait_for_selector(".pl-cols tr[data-col=Kp]")
