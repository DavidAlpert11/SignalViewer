"""SM-E15 / rule Q: *From a template…* reads all that Columns' *Load / save* and Next runs' *My commands* read - the user's
columns file (and says the line that is wrong in one), a columns file and another study's file from anywhere, a saved
command, a study template; and Save ▾ ▸ Export writes the columns as a CSV that comes back the same."""
import json
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, goto_folder, pg, save_as, set_language  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_workspace import _flow  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
EX = os.path.join(ROOT, "examples", "run_envelope")
STUDY = "window.__svStudy.state().study"
SUBMIT = f"JSON.stringify({STUDY}.launcher.submit)"


def _kept(pg, kind, name, text):
    d = os.path.join(pg.env["home"], ".signalviewer", kind)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, name), "w", encoding="utf-8") as f:
        f.write(text)


def _from(pg, setup=None, file=None):
    pg.locator(".sa-open").click(); pg.locator(".sa-row[data-save=from]").click()
    if setup:
        pg.locator(f".sw-tpl-item[data-setup='{setup}']").first.click()
        return
    pg.locator(".su-setup-file").click()
    goto_folder(pg, os.path.dirname(file))
    pg.locator(".scrim-top .dialog .fs-row", has_text=os.path.basename(file)).first.click()
    pg.click(".scrim-top .dialog-foot .btn.primary")


def _take(pg, *parts):
    pg.wait_for_selector(".su-setup-does")
    for p in ("columns", "goal", "run"):
        box = pg.locator(f".su-setup-part[data-part={p}] input")
        if box.is_enabled():
            box.set_checked(p in parts)
        else:
            assert p not in parts
    pg.locator(".su-setup-take").click()
    pg.wait_for_selector(".su-setup", state="detached")


def _undo(pg):
    pg.evaluate("document.activeElement?.blur()")
    pg.keyboard.press("Control+z")


def test_every_kind_that_was_saved_is_taken_from_one_place(pg):
    with open(os.path.join(EX, "columns.csv"), encoding="utf-8-sig") as f:
        drone = f.read()
    _kept(pg, "column_templates", "Drone.csv", drone)
    _kept(pg, "column_templates", "Bad.csv", "name,role\nx,parameter\ny,speed\n")
    _kept(pg, "command_templates", "My program.json", json.dumps({"version": 1, "launcher": {"submit": ["P.exe", "{{param_pairs}}"], "submit_mode": "run"}}))
    _open_case(pg, "one_at_a_time")
    _flow(pg, "columns")
    pg.wait_for_selector(".pl-cols tr[data-col=Kp]")
    before, command = pg.evaluate(STUDY), pg.evaluate(SUBMIT)
    # 1 the user's columns file: columns and goal, the command stays; one Undo
    _from(pg, "Drone")
    assert "Kp" in pg.locator(".su-goes").inner_text()
    _take(pg, "columns", "goal")
    pg.wait_for_selector(".pl-cols tr[data-col=distance]")
    st = pg.evaluate(STUDY)
    assert st["launcher"]["sources"] == {"distance": "../model/config.xml"} and pg.evaluate(SUBMIT) == command
    assert st["tables"][0]["constraints"] == ["miss_m <= 30"] and pg.locator(".pl-cols tr[data-col=Kp]").count() == 0
    _undo(pg)
    pg.wait_for_selector(".pl-cols tr[data-col=Kp]")
    assert pg.evaluate(STUDY) == before
    # 2 one with a line wrong says which, and nothing changes
    _from(pg, "Bad")
    pg.wait_for_selector(".su-setup .sw-error:has-text('Line 3')")
    assert "speed" in pg.locator(".su-setup .sw-error").inner_text() and pg.locator(".su-setup-take").is_disabled()
    pg.keyboard.press("Escape")
    # 3 a columns file from anywhere: the columns alone
    _from(pg, file=os.path.join(EX, "columns.csv"))
    _take(pg, "columns")
    pg.wait_for_selector(".pl-cols tr[data-col=distance]")
    assert pg.evaluate(STUDY)["tables"][0].get("constraints") == before["tables"][0]["constraints"]
    _undo(pg)
    pg.wait_for_selector(".pl-cols tr[data-col=Kp]")
    # 4 a saved command
    _from(pg, "My program")
    _take(pg, "run")
    pg.wait_for_function(f"{SUBMIT} === '[\"P.exe\",\"{{{{param_pairs}}}}\"]'")
    _undo(pg)
    pg.wait_for_function("(c) => " + SUBMIT + " === c", arg=command)
    # 5 another study's file: how it runs, its folder with it
    _from(pg, file=os.path.join(EX, "bin_xml.svstudy.json"))
    _take(pg, "run")
    pg.wait_for_function(f"{STUDY}.launcher.workdir?.folder?.includes('run_envelope')")
    _undo(pg)
    pg.wait_for_function("(c) => " + SUBMIT + " === c", arg=command)
    # 6 a study template (this one, kept), into the study after its columns changed
    pg.locator(".sa-open").click()
    pg.locator(".sa-row[data-save=template]").click()
    save_as(pg, "Whole.svstudy.json", os.path.join(pg.env["home"], ".signalviewer", "study_templates"))
    pg.wait_for_selector(".toast:has-text('Whole')")
    _flow(pg, "columns")
    _from(pg, "Drone")
    _take(pg, "columns", "goal")
    pg.wait_for_selector(".pl-cols tr[data-col=distance]")
    _from(pg, "Whole")
    _take(pg, "columns", "goal", "run")
    pg.wait_for_selector(".pl-cols tr[data-col=Kp]")
    back = pg.evaluate(STUDY)
    assert back["search"]["params"] == before["search"]["params"] and back["tables"][0]["constraints"] == before["tables"][0]["constraints"]
    # one of the user's own is deleted from there too
    _from(pg, "Bad")
    pg.locator(".su-setup-del").click()
    pg.locator(".dialog.small .btn.primary").click()
    pg.wait_for_selector(".sw-tpl-item[data-setup=Bad]", state="detached")


def test_the_columns_as_a_csv_and_back(pg):
    _open_case(pg, "bin_xml")
    _flow(pg, "columns")
    assert pg.locator(".pl-file[data-source]").count() == 1                      # the one with a file: a small word under its name
    pg.locator(".sa-open").click()
    pg.locator(".sa-row[data-save=export]").click()                              # before any result: the columns are there to take
    assert pg.locator(".sw-exp-row[data-kind=table] input").is_disabled() and pg.locator(".sw-exp-row[data-kind=columns] input").is_checked()
    pg.locator(".sw-exp-go").click()
    goto_folder(pg, pg.env["out"])
    pg.click(".scrim-top .dialog-foot .btn.primary")
    pg.wait_for_selector(".sw-export-dialog", state="detached")
    path = next(os.path.join(pg.env["out"], x) for x in os.listdir(pg.env["out"]) if x.endswith("_columns.csv"))
    with open(path, encoding="utf-8-sig") as f:
        assert "distance,parameter,500:250:3000,../model/config.xml," in f.read()
    _from(pg, file=path)
    pg.wait_for_selector(".su-setup-does:has-text('stay the same')")
    pg.keyboard.press("Escape")
    set_language(pg, "he")
