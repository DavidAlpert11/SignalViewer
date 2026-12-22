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
    pg.locator(".su-results-more > summary").click()
    pg.locator(".su-send-path [data-path=relative]").click()
    pg.wait_for_function(f"/-o [.][.].*stat.round_1 /.test({CMD})")
    _flow(pg, "columns")                                               # where the variable is defined
    pg.locator(".pl-files").click()
    assert pg.locator(".su-source").count() == 3                       # not the Monte Carlo seed: it goes by -seed
    _field(pg, ".su-source[data-source=distance] .su-source-file", "cfg/scen.xml")
    pg.wait_for_function("document.querySelector('.su-source[data-source=distance] .su-source-say')?.textContent.includes('30')")
    _field(pg, ".su-source[data-source=azimuth] .su-source-file", "cfg/scen.xml")            # no such field in it
    pg.wait_for_selector(".su-source[data-source=azimuth] .su-source-say[data-ok='0']")
    _field(pg, ".su-source[data-source=wind] .su-source-file", "no.xml")
    pg.wait_for_function("document.querySelector('.su-source[data-source=wind] .su-source-say')?.textContent.includes('no.xml')")
    pg.locator(".su-source[data-source=distance] .su-source-all").click()
    pg.wait_for_function("JSON.stringify(Object.values(window.__svStudy.state().study.launcher.sources)) === JSON.stringify(Array(3).fill('cfg/scen.xml'))")
    assert pg.locator(".su-source-all").count() == 0
    _field(pg, ".su-source[data-source=wind] .su-source-file", "no.xml")
    pg.screenshot(path="/tmp/src_en.png")
    set_language(pg, "he")
    pg.wait_for_function("[...document.querySelectorAll('.pl-cols th')].some((x) => x.textContent === 'קובץ')")
    pg.screenshot(path="/tmp/src_he.png")
    _field(pg, ".su-source[data-source=azimuth] .su-source-file", "")
    pg.wait_for_function("!('azimuth' in window.__svStudy.state().study.launcher.sources)")
    # Run settings: the command has it, and only what is wrong is said there
    _flow(pg, "next")
    pg.locator(".sw-run .rc-how").evaluate("d => { d.open = true }")
    pg.wait_for_selector(".su-cmds[data-runs='3']")
    pg.wait_for_function(f"{CMD}.includes(' cfg/scen.xml:distance ')")
    pg.wait_for_selector(".su-source-bad")
    assert pg.locator(".su-source-bad").count() == 1 and "no.xml" in pg.locator(".su-source-bad").inner_text()
    pg.locator(".su-how").screenshot(path="/tmp/src_he2.png")
