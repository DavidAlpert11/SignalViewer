"""SM-E8 / E9 (owner, 2026-12-22): Run settings - the program folder, a relative results folder and a file for each
variable, seen at once in the command that is really sent; the file's field and value said."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_workspace import _field, _flow  # noqa: E402

CMD = "document.querySelector('.su-cmds .su-cmd').textContent"


def test_a_file_per_variable_the_program_folder_and_a_relative_path(pg, tmp_path):
    (tmp_path / "bin" / "cfg").mkdir(parents=True)
    (tmp_path / "bin" / "cfg" / "scen.xml").write_text("<cfg><distance>30</distance></cfg>")
    pg.set_viewport_size({"width": 1500, "height": 1000})
    _open_case(pg, "own_format")
    _flow(pg, "next")
    pg.locator(".sw-run .rc-how").evaluate("d => { d.open = true }")
    pg.wait_for_selector(".su-cmds[data-runs='3']")
    folder = str(tmp_path / "bin").replace(os.sep, "/")
    _field(pg, ".su-program-folder", folder)
    pg.wait_for_function(f"window.__svStudy.state().study.launcher.workdir?.folder === {json.dumps(folder)}")
    pg.locator(".su-send-path [data-path=relative]").click()
    pg.wait_for_function(f"/-o [.][.].*stat.round_1 /.test({CMD})")
    pg.locator(".su-sources summary").click()
    assert pg.locator(".su-source").count() == 3                       # not the Monte Carlo seed: it goes by -seed
    _field(pg, ".su-source[data-source=distance] .su-source-file", "cfg/scen.xml")
    pg.wait_for_function(f"{CMD}.includes(' cfg/scen.xml:distance ')")
    pg.wait_for_function("document.querySelector('.su-source[data-source=distance] .su-source-say')?.textContent.includes('30')")
    _field(pg, ".su-source[data-source=azimuth] .su-source-file", "cfg/scen.xml")            # no such field in it
    pg.wait_for_selector(".su-source[data-source=azimuth] .su-source-say[data-ok='0']")
    _field(pg, ".su-source[data-source=wind] .su-source-file", "no.xml")
    pg.wait_for_function("document.querySelector('.su-source[data-source=wind] .su-source-say')?.textContent.includes('no.xml')")
    pg.locator(".su-sources").scroll_into_view_if_needed()
    pg.screenshot(path="/tmp/src_en.png")
    set_language(pg, "he")
    pg.wait_for_function("document.querySelector('.su-sources summary').textContent.includes('קובץ לכל משתנה')")
    pg.locator(".su-sources").scroll_into_view_if_needed()
    pg.screenshot(path="/tmp/src_he.png")
    pg.locator(".su-send-path").scroll_into_view_if_needed()
    pg.screenshot(path="/tmp/src_he2.png")
    _field(pg, ".su-source[data-source=azimuth] .su-source-file", "")
    pg.wait_for_function("!('azimuth' in window.__svStudy.state().study.launcher.sources)")
