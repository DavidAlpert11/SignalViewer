"""PLAN 2026-11-16 §7b (a friend's request: "like a browser"): the file dialog makes a folder, renames a file and
moves one to the recycle bin - inline, in the dialog; a folder outside the user's own folders is refused, said
plainly. The test's home folder is a temporary one (its bin: ~/.local/share/Trash)."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import S, env, goto_folder, pg, set_language  # noqa: E402,F401


def _open_dialog(pg, folder):
    pg.click("[aria-label='Data']") if pg.locator(".side-head .btn[aria-label='Open files']").count() == 0 else None
    pg.click(".side-head .btn[aria-label='Open files']")
    goto_folder(pg, folder)


def test_new_folder_rename_and_delete_in_the_dialog(pg):
    work = os.path.join(pg.env["home"], "work")
    os.makedirs(work, exist_ok=True)
    with open(os.path.join(work, "flight.csv"), "w") as f:
        f.write("Time,V\n0,1\n1,2\n")
    _open_dialog(pg, work)
    dlg = pg.locator(".fs-dialog")
    dlg.locator(".fs-new-folder").click()                                        # New folder: a name typed in the list
    dlg.locator(".fs-name-in").fill("tests 2026")
    dlg.locator(".fs-name-in").press("Enter")
    dlg.locator(".fs-row", has_text="tests 2026").wait_for()
    assert os.path.isdir(os.path.join(work, "tests 2026"))
    row = dlg.locator(".fs-item", has_text="flight.csv")
    row.locator(".fs-row").click()
    row.hover()
    row.locator(".fs-rename").click()                                            # Rename: the name without its extension chosen
    box = dlg.locator(".fs-name-in")
    box.wait_for()                                                               # the END state: the name chosen in the box
    pg.wait_for_function("() => { const e = document.querySelector('.fs-dialog .fs-name-in');"
                         " return e && e.value.slice(e.selectionStart, e.selectionEnd) === 'flight'; }", timeout=10000)
    pg.keyboard.type("flight_07")
    pg.keyboard.press("Enter")
    dlg.locator(".fs-row", has_text="flight_07.csv").wait_for()
    assert os.path.isfile(os.path.join(work, "flight_07.csv")) and not os.path.exists(os.path.join(work, "flight.csv"))
    dlg.locator(".fs-row.on", has_text="flight_07.csv").wait_for()              # still the one picked
    assert dlg.locator(".fs-row.on", has_text="flight_07.csv").count() == 1
    pg.locator(".fs-dialog").focus()
    pg.keyboard.press("Delete")                                                  # Delete: asked first, in the dialog
    dlg.locator(".fs-confirm", has_text="recycle bin").wait_for()
    dlg.locator(".fs-confirm-ok").click()
    dlg.locator(".fs-note", has_text="recycle bin").wait_for()
    dlg.locator(".fs-row", has_text="flight_07.csv").wait_for(state="detached")  # the list read again
    assert not os.path.exists(os.path.join(work, "flight_07.csv"))
    assert os.path.isfile(os.path.join(pg.env["home"], ".local", "share", "Trash", "files", "flight_07.csv"))   # in the bin
    assert pg.locator(".fs-dialog").count() == 1                                 # the dialog stays open


def test_outside_the_users_folders_is_refused_plainly(pg):
    _open_dialog(pg, pg.env["data"])                                             # the test data: not under the home folder
    dlg = pg.locator(".fs-dialog")
    dlg.locator(".fs-new-folder").click()
    dlg.locator(".fs-name-in").fill("x")
    dlg.locator(".fs-name-in").press("Enter")
    dlg.locator(".fs-note.error", has_text="own folders").wait_for()
    assert not os.path.exists(os.path.join(pg.env["data"], "x"))
    pg.keyboard.press("Escape")


def test_a_click_while_another_folder_loads_is_not_lost(pg):
    """FB1 (2026-11-23, found by test_messages' direction-column test after the serial-link example): Enter on a
    new folder left the old folder's list clickable until the new one arrived; a file clicked there (the same name
    in both folders) was picked, then dropped when the new list came - Open stayed disabled. While another folder
    loads, the old list takes no clicks; the click lands on the new folder's file."""
    a, b = (os.path.join(pg.env["home"], n) for n in ("fb_a", "fb_b"))
    for d in (a, b):
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "same.csv"), "w") as f:
            f.write("Time,V\n0,1\n1,2\n")
    _open_dialog(pg, a)
    pg.locator(".fs-dialog .dialog-body .fs-row", has_text="same.csv").first.wait_for()   # the END state: A is listed
    held = []                                                                    # B's listing waits for the test

    def hold(route):
        if b in (route.request.post_data or ""):
            held.append(route)
        else:
            route.continue_()
    pg.route("**/api/fs/list", hold)
    pg.fill(".crumbs input", b)
    pg.press(".crumbs input", "Enter")
    old = pg.locator(".fs-dialog .dialog-body .fs-row", has_text="same.csv").first
    old.wait_for()                                                               # still folder A's row
    pg.locator(".fs-dialog .dialog-body[aria-busy='true']").wait_for()           # the END state: B is loading (the click
                                                                                 # before it reached a list not yet locked)
    with pytest.raises(Exception):                                               # A's list takes no click now
        old.click(timeout=1500)
    assert held, "the listing of B was not asked for"
    held[0].continue_()
    pg.unroute("**/api/fs/list")
    pg.locator(".fs-dialog .dialog-body .fs-row", has_text="same.csv").first.click()
    assert pg.locator(".dialog-foot .btn.primary").is_enabled()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__sv.state().runs.some(r => r.path.includes('fb_b'))", timeout=30000)
    assert not pg.evaluate("window.__sv.state().runs.some(r => r.path.includes('fb_a'))")


def test_a_file_that_is_there_is_replaced_only_when_said(pg):
    """People test: a save under a name that is there wrote over it in silence. It is asked; another name goes on; a new study
    is offered a free name."""
    work = os.path.join(pg.env["home"], "saves")
    os.makedirs(work, exist_ok=True)
    for n in ("mine.svsession", "study.svstudy.json"):
        with open(os.path.join(work, n), "w") as f:
            f.write("old")
    ask = """([name, exts, free]) => { window.__picked = undefined; window.__sv.setState({ picker: { mode: 'save', title: 'Save', exts, defaultName: name,
             freeName: free, startIn: %r, resolve: (p) => { window.__picked = p; } } }); }""" % work.replace(os.sep, "/")
    pg.evaluate(ask, ["mine.svsession", [".svsession"], False])
    pg.wait_for_selector(".fs-dialog .fs-row:has-text('mine.svsession')")
    save = pg.locator(".fs-dialog .dialog-foot .btn.primary")
    save.click()
    pg.wait_for_selector(".fs-replace")
    assert "mine.svsession is there already" in plain(pg.locator(".fs-replace").inner_text()) and save.is_disabled()
    pg.fill(".savename input", "other.svsession")
    assert pg.locator(".fs-replace").count() == 0
    save.click()
    pg.wait_for_function("window.__picked?.endsWith('other.svsession')")
    pg.evaluate(ask, ["mine.svsession", [".svsession"], False])
    pg.wait_for_selector(".fs-dialog .fs-row:has-text('mine.svsession')")
    pg.press(".savename input", "Enter")
    pg.wait_for_selector(".fs-replace")
    pg.press(".savename input", "Enter")                                       # a second Enter does not replace either
    assert pg.evaluate("window.__picked === undefined")
    pg.click(".fs-replace-yes")
    pg.wait_for_function("window.__picked?.endsWith('mine.svsession')")
    pg.evaluate(ask, ["study.svstudy.json", [".svstudy.json"], True])
    pg.wait_for_function("document.querySelector('.savename input')?.value === 'study 2.svstudy.json'")
    pg.locator(".fs-dialog .dialog-foot .btn.primary").click()
    pg.wait_for_function("window.__picked?.endsWith('study 2.svstudy.json')")


def test_a_name_with_direction_marks_of_its_own_is_that_file_and_not_the_one_without_them(pg):
    """U+2068 is a legal character of a file's name: in Hebrew, where the app draws names with such marks, the file opens, is shown,
    renamed and removed as itself, and the file whose name is the same but for the mark is not touched."""
    work = os.path.join(pg.env["home"], "marked")
    os.makedirs(work, exist_ok=True)
    odd, bare, new = "log_\u2068a\u2069.csv", "log_a.csv", "new_\u2068a\u2069.csv"
    for name, v in ((odd, 1), (bare, 2)):
        with open(os.path.join(work, name), "w") as f:
            f.write("Time,V\n0,%d\n1,%d\n" % (v, v))
    set_language(pg, "he")
    pg.keyboard.press("Control+o")
    dlg = pg.locator(".fs-dialog")
    dlg.wait_for()
    goto_folder(pg, work)
    names = lambda: [x.strip() for x in dlg.locator(".fs-item .fs-row bdi").all_text_contents() if x.strip().endswith(".csv")]                       # noqa: E731
    row = lambda name: dlg.locator(".fs-item").filter(has=pg.get_by_text(name, exact=True))                                 # noqa: E731
    row(bare).wait_for()
    assert sorted(names()) == sorted([odd, bare])
    row(odd).locator(".fs-row").click()
    row(odd).hover()
    row(odd).locator(".fs-rename").click()
    box = dlg.locator(".fs-name-in")
    box.wait_for()
    assert box.input_value() == odd
    box.fill(new)
    box.press("Enter")
    pg.wait_for_function("n => [...document.querySelectorAll('.fs-dialog .fs-row bdi')].some(x => x.textContent.trim() === n)", arg=new)
    assert sorted(os.listdir(work)) == sorted([new, bare])
    row(new).locator(".fs-row").dblclick()                                                                    # opened as itself
    pg.wait_for_function("n => window.__sv.state().runs.some(r => r.name === n)", arg=new)
    assert [r for r in S(pg, "s.runs.map(r => r.path || r.name)") if bare in r] == []
    pg.locator(".run-head").first.click(button="right")                                                       # (an open file is not deleted: closed first)
    pg.locator(".menu.ctx button").last.click()
    pg.wait_for_function("window.__sv.state().runs.length === 0")
    pg.keyboard.press("Control+o")
    dlg.wait_for()
    goto_folder(pg, work)
    row(bare).wait_for()
    row(new).locator(".fs-row").click()
    dlg.locator(".fs-item .fs-row.on").wait_for()
    dlg.focus()
    pg.keyboard.press("Delete")
    dlg.locator(".fs-confirm-ok").click()
    pg.wait_for_function("n => ![...document.querySelectorAll('.fs-dialog .fs-item .fs-row bdi')].some(x => x.textContent.trim() === n)", arg=new)
    assert os.listdir(work) == [bare]
    assert os.path.isfile(os.path.join(pg.env["home"], ".local", "share", "Trash", "files", new))


def test_a_save_goes_to_the_folder_in_the_path_box(pg):
    """Pressed while the folder just entered was still being read, *Save* put the file in the folder before it (seen on GitHub, 2026-12-31)."""
    home = pg.env["home"]
    here, there = (os.path.join(home, n) for n in ("before", "chosen"))
    os.makedirs(here, exist_ok=True)
    os.makedirs(there, exist_ok=True)
    ask = """([mode, at]) => { window.__picked = undefined; window.__sv.setState({ picker: { mode, title: 'Save', exts: ['.html'], defaultName: 'report.html',
             startIn: at, resolve: (p) => { window.__picked = p; } } }); }"""
    box, save = pg.locator(".fs-dialog .crumbs input"), pg.locator(".fs-dialog .dialog-foot .btn.primary")

    def opened(mode):
        pg.evaluate(ask, [mode, here])
        pg.wait_for_function("(p) => document.querySelector('.fs-dialog .crumbs input')?.value === p", arg=here)

    def slow(route):                                                             # a slow drive
        pg.wait_for_timeout(700)
        route.continue_()
    for mode in ("save", "folder"):
        for entered in (True, False):                                            # Enter pressed after the path, and forgotten
            opened(mode)
            pg.route("**/api/fs/list*", slow)
            box.fill(there)
            if entered:
                box.press("Enter")
            save.click()
            pg.wait_for_function("window.__picked !== undefined")
            pg.unroute("**/api/fs/list*")
            assert pg.evaluate("window.__picked") == (os.path.join(there, "report.html") if mode == "save" else there), (mode, entered)
    opened("save")                                                               # a folder that is not there: said, and nothing is saved beside it
    box.fill(os.path.join(home, "nowhere"))
    save.click()
    pg.wait_for_selector(".fs-dialog .error, .fs-dialog .fs-error, .fs-dialog :text('not found')")
    assert pg.evaluate("window.__picked === undefined") and pg.locator(".fs-dialog").count() == 1
    pg.keyboard.press("Escape")
