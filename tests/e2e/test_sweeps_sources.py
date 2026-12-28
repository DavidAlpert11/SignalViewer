"""SM-E8 / E9 (owner, 2026-12-22): Run settings - the program folder, a relative results folder and a file for each
variable, seen at once in the command that is really sent; the file's field and value said."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from columns_ui import row_menu  # noqa: E402
from test_features import goto_folder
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
    pg.wait_for_selector(".su-cmds[data-run='1']")
    folder = str(tmp_path / "bin").replace(os.sep, "/")
    os.makedirs(folder, exist_ok=True)
    pg.locator(".su-starts").select_option("pick")                        # Starts in: choose...
    goto_folder(pg, folder)
    pg.locator(".dialog:has(.crumbs) .dialog-foot .btn.primary").click()
    pg.wait_for_function(f"window.__svStudy.state().study.launcher.workdir?.folder === {json.dumps(folder)}")
    pg.locator(".su-send-path [data-path=relative]").click()
    pg.wait_for_function(f"/-o [.][.].*stat.round_1 /.test({CMD})")
    _flow(pg, "columns")                                               # where the variable is defined
    assert pg.locator(".pl-mc-row .pl-row-menu").count() == 0          # not the Monte Carlo seed: it goes by -seed
    row_menu(pg, "distance", "The file it is a field of")
    _field(pg, ".su-source[data-source=distance] .su-source-file", "cfg/scen.xml")
    pg.wait_for_function("document.querySelector('.su-source[data-source=distance] .su-source-say')?.textContent.includes('30')")
    row_menu(pg, "azimuth", "The file it is a field of")
    _field(pg, ".su-source[data-source=azimuth] .su-source-file", "cfg/scen.xml")            # no such field in it
    pg.wait_for_selector(".su-source[data-source=azimuth] .su-source-say[data-ok='0']")
    row_menu(pg, "wind", "The file it is a field of")
    _field(pg, ".su-source[data-source=wind] .su-source-file", "no.xml")
    pg.wait_for_function("document.querySelector('.su-source[data-source=wind] .su-source-say')?.textContent.includes('no.xml')")
    row_menu(pg, "distance", "The file it is a field of")
    pg.locator(".su-source[data-source=distance] .su-source-all").click()
    pg.wait_for_function("JSON.stringify(Object.values(window.__svStudy.state().study.launcher.sources)) === JSON.stringify(Array(3).fill('cfg/scen.xml'))")
    assert pg.locator(".su-source-all").count() == 0
    pg.locator(".pl-file[data-source=wind]").click()                    # the small word under the name
    _field(pg, ".su-source[data-source=wind] .su-source-file", "no.xml")
    pg.locator(".ec-answer").click()                                   # on elsewhere: the word again, red
    pg.wait_for_selector(".pl-file[data-source=wind].sw-error")
    pg.screenshot(path="/tmp/src_en.png")
    set_language(pg, "he")
    pg.locator(".pl-file[data-source=azimuth]").click()
    pg.screenshot(path="/tmp/src_he.png")
    _field(pg, ".su-source[data-source=azimuth] .su-source-file", "")
    pg.wait_for_function("!('azimuth' in window.__svStudy.state().study.launcher.sources)")
    # Next runs: the command has it, and only what is wrong is said there
    set_language(pg, "en")
    _flow(pg, "next")
    pg.wait_for_selector(".su-cmds[data-run='1']")
    pg.wait_for_function(f"{CMD}.includes(' cfg/scen.xml:distance ')")
    pg.wait_for_selector(".su-source-bad")
    assert pg.locator(".su-source-bad").count() == 1 and "no.xml" in pg.locator(".su-source-bad").inner_text()
    pg.locator(".rc-how").screenshot(path="/tmp/src_he2.png")
