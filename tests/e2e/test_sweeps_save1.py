"""SAVE-1: nothing lost and nothing carried along in silence - *Save as* asks about the rounds, a template carries no old
result, a missing file is located and the numbers come back, a typed mistake is said."""
import json
import os
import shutil
import zipfile

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain, until  # noqa: E402
from test_features import env, goto_folder, pg, save_as, set_language  # noqa: E402,F401
from test_sweeps_flow import _bar_menu, _to_sweeps  # noqa: E402
from test_sweeps_strip import _open, _study  # noqa: E402

STUDY = "window.__svStudy.state()"
PICS = os.environ.get("SV_PICS", "")


def _pic(pg, name):
    if PICS:
        os.makedirs(PICS, exist_ok=True)
        pg.screenshot(path=os.path.join(PICS, name + ".png"))


def _save_as(pg, name, folder):
    pg.locator(".sw-save-as").click()
    save_as(pg, name, str(folder))


def _on_disk(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def made(tmp_path):
    old = tmp_path / "old"
    old.mkdir()
    _study(old, 2)
    return old


@pytest.mark.parametrize("answer", ["take", "leave", "none"])
def test_save_as_into_another_folder_asks_what_of_the_rounds_goes(pg, made, tmp_path, answer):
    new = tmp_path / f"new_{answer}"
    new.mkdir()
    _open(pg, made)
    _save_as(pg, "strip.svstudy.json", new)
    ask = pg.locator(".sv-ask")
    ask.wait_for()
    assert "2 rounds, 5 runs done" in plain(ask.inner_text()) and ask.locator("[data-answer]").count() == 3
    assert "copies" in plain(ask.locator("[data-answer=take]").inner_text())
    if answer == "take":
        _pic(pg, "save_as_rounds_en")
    ask.locator(f"[data-answer={answer}]").click()
    ask.locator(".sv-ask-ok").click()
    ask.wait_for(state="detached")
    pg.wait_for_function("(p) => window.__svStudy.state().path.includes(p)", arg=new.name)
    d = _on_disk(new / "strip.svstudy.json")
    paths = d["tables"][0]["paths"]
    if answer == "take":
        assert (new / "next" / "round_2" / "collected_T1.csv").is_file() and paths == ["next/round_*/collected_T1.csv"] and len(d["history"]) == 2
    elif answer == "leave":
        assert not (new / "next").exists() and paths[0] == "../old/next/round_*/collected_T1.csv" and len(d["history"]) == 2
    else:
        assert not (new / "next").exists() and not d.get("history")
    assert _on_disk(made / "strip.svstudy.json")["history"]                                   # the old one is as it was
    pg.wait_for_function(f"(n) => ({STUDY}.study.history?.length ?? 0) === n", arg=0 if answer == "none" else 2)
    # the open table is the new place's (it went on reading the old folder's file until the study was opened again)
    pg.wait_for_function("""([a, dir]) => { const own = window.__svSweeps.state().studies.filter((t) => t.studyTable);
        return a === 'none' ? own.length === 0 : a === 'take' ? own.every((t) => t.path.includes(dir)) : true; }""", arg=[answer, new.name])


def test_a_template_of_a_study_with_rounds_starts_a_study_with_nothing_old(pg, made):
    _open(pg, made)
    _bar_menu(pg, "Save", "Save the study as a template")
    pg.locator(".dialog:has(.savename) .savename input").fill("mine-1.svstudy.json")
    pg.click(".dialog:has(.savename) .dialog-foot .btn.primary")
    pg.wait_for_selector(".toast-text:has-text('Not in it')")
    assert "its 2 rounds" in plain(pg.locator(".toast-text", has_text="Not in it").inner_text())
    _pic(pg, "template_saved_en")
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="New study").click()
    pg.locator(".sw-from-template").click()
    pg.locator(".menu.ctx button", has_text="mine-1").click()
    pg.wait_for_function(f"{STUDY}.study && !{STUDY}.path")
    _save_as(pg, "second.svstudy.json", made)
    pg.wait_for_function(f"{STUDY}.path.endsWith('second.svstudy.json')")
    d = _on_disk(made / "second.svstudy.json")
    assert not d.get("history") and d["tables"][0]["paths"] == ["next/strip/round_*/collected_T1.csv"]      # folders of its own
    pg.locator(".sw-step-btn[data-flow=results]").click()
    pg.wait_for_selector("[data-empty=results], .sw-flow-empty, .empty-note")
    until(pg, **{"no rows of the old study": "!document.querySelector('.sv-missing')"})


def test_a_missing_file_is_located_and_the_numbers_are_back(pg, made, tmp_path):
    moved = tmp_path / "moved"
    shutil.move(str(made / "next"), str(moved))
    _to_sweeps(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, str(made))
    pg.locator(".dialog .fs-row", has_text="strip.svstudy.json").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function(f"{STUDY}.study")
    pg.locator(".sw-step-btn[data-flow=data]").click()
    box = pg.locator(".sv-missing")
    box.wait_for()
    said = plain(box.inner_text())
    assert "1 file is missing" in said and "was not found at" in said and "collected_T1.csv" in said
    _pic(pg, "missing_en")
    box.locator(".sv-locate").click()
    goto_folder(pg, str(moved))
    pg.click(".dialog-foot .btn.primary")
    box.wait_for(state="detached")
    pg.wait_for_function(f"{STUDY}.study.tables[0].paths[0] === '../moved/round_*/collected_T1.csv'")
    pg.wait_for_selector(".sw-tbl-pill")
    pg.wait_for_function("window.__svSweeps.state().studies[window.__svSweeps.state().active].rows === 6")


def test_a_typed_mistake_is_said_until_answered(pg, made):
    path = made / "strip.svstudy.json"
    d = _on_disk(path)
    d["tables"][0]["constrains"] = d["tables"][0].pop("constraints")
    path.write_text(json.dumps(d))
    _to_sweeps(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, str(made))
    pg.locator(".dialog .fs-row", has_text="strip.svstudy.json").click()
    pg.click(".dialog-foot .btn.primary")
    line = pg.locator(".sv-typo")
    line.wait_for()
    assert "tables[0].constrains: not known. Did you mean constraints?" in plain(line.inner_text())
    _pic(pg, "typo_en")
    pg.locator(".sw-step-btn[data-flow=columns]").click()
    line.wait_for()                                                                            # it stays on every step
    line.locator(".sv-use").click()
    line.wait_for(state="detached")
    pg.wait_for_function(f"{STUDY}.study.tables[0].constraints.length === 1 && !('constrains' in {STUDY}.study.tables[0])")


def test_a_study_is_packed_to_one_zip_and_found_again_among_all(pg, made, tmp_path):
    out = tmp_path / "send"
    out.mkdir()
    _open(pg, made)
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="Pack the study to send").click()
    ask = pg.locator(".sv-ask")
    ask.wait_for()
    assert ask.locator("[data-answer]").count() == 2 and "Without the results" in plain(ask.inner_text())
    _pic(pg, "pack_en")
    ask.locator(".sv-ask-ok").click()
    save_as(pg, "strip.zip", str(out))
    pg.wait_for_selector(".toast-text:has-text('Packed')")
    with zipfile.ZipFile(out / "strip.zip") as z:
        assert {"strip.svstudy.json", "next/round_2/collected_T1.csv"} <= set(z.namelist())
    _to_sweeps(pg)
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="New study").click()
    pg.locator(".sw-all-studies").click()
    box = pg.locator(".sv-all")
    box.locator("input[type=search]").fill("no-such-thing")
    box.locator(".empty-note").wait_for()
    box.locator("input[type=search]").fill(made.name)
    _pic(pg, "all_studies_en")
    box.locator(".sv-all-row", has_text="strip").first.click()
    pg.wait_for_function("(p) => window.__svStudy.state().path.includes(p)", arg=made.name)


def test_the_new_dialogs_in_hebrew(pg, made, tmp_path):
    new = tmp_path / "new_he"
    new.mkdir()
    path = made / "strip.svstudy.json"
    d = _on_disk(path)
    d["tables"][0]["constrains"] = []
    d["tables"][0]["paths"].append("gone.csv")
    path.write_text(json.dumps(d))
    _open(pg, made)
    set_language(pg, "he")
    pg.locator(".sv-typo").wait_for()
    pg.locator(".sw-step-btn[data-flow=data]").click()
    pg.locator(".sv-missing").wait_for()
    _pic(pg, "missing_and_typo_he")
    pg.locator(".sw-save-as").click()
    save_as(pg, "strip.svstudy.json", str(new))
    pg.locator(".sv-ask").wait_for()
    _pic(pg, "save_as_rounds_he")
    pg.locator(".sv-ask .dialog-foot .btn.outline").click()
    pg.locator(".sv-ask").wait_for(state="detached")
    assert not (new / "strip.svstudy.json").exists()                                           # cancelled: nothing written
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="לארוז").click()
    pg.locator(".sv-ask").wait_for()
    _pic(pg, "pack_he")
    pg.keyboard.press("Escape")
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="שמירה").filter(has_text="תבנית").first.click()
    pg.locator(".dialog:has(.savename) .savename input").fill("he-1.svstudy.json")
    pg.click(".dialog:has(.savename) .dialog-foot .btn.primary")
    pg.wait_for_selector(".toast-text:has-text('אין בה')")
    _pic(pg, "template_saved_he")
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="מחקר חדש").click()
    _pic(pg, "start_he")
    pg.locator(".sw-all-studies").click()
    pg.locator(".sv-all").wait_for()
    _pic(pg, "all_studies_he")
