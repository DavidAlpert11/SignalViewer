"""A clock that starts again (owner, 2026-12-31): a column that rose, was reset and rose again, or whose values jump and only
in one stretch rise - as the time of the file, on the screen: found by itself, marked with the mouse, marked with the keys.

    python -m pytest tests/e2e/test_clock_parts.py -q
"""
import os

import numpy as np
import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import S, env, frames, menu_item, open_files, pg, settled  # noqa: E402,F401

RUNS = "window.__sv.state().runs"


def _files(data):
    r = np.random.default_rng(3)
    t = np.r_[np.arange(400) * .05, np.arange(900) * .05, np.arange(600) * .05]
    np.savetxt(os.path.join(data, "restarts.csv"), np.c_[t, t * 2], delimiter=",", header="time,speed", comments="", fmt="%.6g")
    n = 3000
    jumps = r.normal(size=n) * 30 + 50
    jumps[900:2100] = np.arange(1200) * .02 + 3
    np.savetxt(os.path.join(data, "jumps.csv"), np.c_[np.arange(n) * .02, jumps, r.normal(size=n)], delimiter=",",
               header="time,burst,noise", comments="", fmt="%.6g")


def _dialog(pg, column=None):                                                  # noqa: F811
    settled(pg)                                                                 # (a line still being drawn moves the list under the menu)
    frames(pg)
    pg.locator(".run-head").first.click(button="right")
    menu_item(pg, "ציר זמן" if S(pg, "s.lang") == "he" else "Time axis")
    pg.wait_for_selector(".ta-dialog")
    if column:
        pg.select_option(".ta-col", column)
    pg.wait_for_selector(".cp")


def _drag(pg, a, b):                                                           # noqa: F811
    """Across the picture, from this share of its width to that one."""
    box = pg.locator(".cp-picture").bounding_box()
    y = box["y"] + box["height"] / 2
    pg.mouse.move(box["x"] + a * box["width"], y)
    pg.mouse.down()
    pg.mouse.move(box["x"] + (a + b) / 2 * box["width"], y, steps=3)
    pg.mouse.move(box["x"] + b * box["width"], y, steps=3)
    pg.mouse.up()


def _undo(pg):                                                                 # noqa: F811
    pg.locator(".toast button", has_text="Undo").last.click()


def test_a_file_whose_time_starts_again(pg):                                   # noqa: F811
    _files(pg.env["data"])
    open_files(pg, "restarts.csv", clear=False)
    toast = pg.locator(".clock-toast")
    toast.wait_for(timeout=15000)
    assert "starts again 2 times: 3 parts" in plain(toast.inner_text())
    # all in a row: one rising axis, and it says so
    toast.locator("button", has_text="All, one after the other").click()
    pg.wait_for_function(f"Math.abs({RUNS}[0].end - 94.95) < 0.02")
    assert "3 parts one after the other" in plain(pg.locator(".toast", has_text="Time axis").inner_text())
    _undo(pg)
    pg.wait_for_function(f"Math.abs({RUNS}[0].end - 44.95) < 0.02")
    # compared: three recordings, each from 0; one Undo takes all of it back
    pg.locator(".side .sig", has_text="speed").click()
    _dialog(pg)
    assert pg.locator(".cp-table tbody tr").count() == 3
    pg.click(".cp-compare")
    pg.wait_for_function(f"{RUNS}.length === 3 && {RUNS}.every(r => Math.abs(r.start) < 1e-6)")
    assert sorted(round(e, 2) for e in S(pg, "s.runs.map(r => r.end)")) == [19.95, 29.95, 44.95]
    lines = "window.__sv.state().ws.tabs[0].plots[0].signals"
    pg.wait_for_function(f"{lines}.length === 3 && new Set({lines}.map(l => l.color)).size === 3")       # told apart on one plot
    assert sorted(S(pg, "s.runs.map(r => r.name)")) == [f"restarts.csv · part {k}" for k in (1, 2, 3)]
    assert pg.locator(".clock-toast").count() == 0                              # answered: it asks no more
    _undo(pg)
    pg.wait_for_function(f"{RUNS}.length === 1 && {RUNS}[0].samples === 1900")
    # and Ctrl+Z is the same Undo: not the lines alone
    _dialog(pg)
    pg.click(".cp-compare")
    pg.wait_for_function(f"{RUNS}.length === 3")
    pg.locator(".toast", has_text="each from 0").wait_for()
    # (a part closed by mistake comes back as itself, not in another part's place)
    pg.locator(".toast button", has_text="Undo").last.wait_for()
    pg.evaluate("window.__sv.setState({ panel: 'data' })")
    pg.locator(".run-head", has_text="part 3").click(button="right")
    menu_item(pg, "Close")
    pg.wait_for_function(f"{RUNS}.length === 2")
    _undo(pg)
    pg.wait_for_function(f"{RUNS}.length === 3")
    pg.wait_for_function(f"{RUNS}.map(r => r.name).sort().join() === 'restarts.csv · part 1,restarts.csv · part 2,restarts.csv · part 3'")
    pg.wait_for_function("window.__sv.state().busy === 0")


def test_undo_of_compare_by_the_keys(pg):                                       # noqa: F811
    _files(pg.env["data"])
    open_files(pg, "restarts.csv")
    pg.locator(".side .sig", has_text="speed").click()
    _dialog(pg)
    pg.click(".cp-compare")
    pg.wait_for_function(f"{RUNS}.length === 3")
    pg.locator(".toast", has_text="each from 0").wait_for()
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{RUNS}.length === 1 && {RUNS}[0].samples === 1900")


def test_a_column_that_rises_only_in_one_place_and_a_stretch_marked_by_hand(pg):   # noqa: F811
    _files(pg.env["data"])
    open_files(pg, "jumps.csv")
    _dialog(pg, "burst")
    assert "in one stretch" in plain(pg.locator(".cp-head").inner_text())
    assert (pg.input_value(".cp-first"), pg.input_value(".cp-last")) == ("900", "2099")
    # the mouse: a part of it alone
    _drag(pg, .4, .6)
    pg.wait_for_selector(".cp-found")
    pg.wait_for_function("document.querySelectorAll('.cp-table tbody tr').length === 3")
    first, last = (int(pg.locator(".cp-table tr.picked").locator(c).input_value()) for c in (".cp-first", ".cp-last"))
    assert abs(first - 1200) < 15 and abs(last - 1800) < 15
    # the keys: its first sample written
    pg.locator(".cp-table tr.picked .cp-first").fill("1300")
    pg.click(".cp-one")                                                         # pressed at once: the answer waits for what was typed
    pg.wait_for_function(f"{RUNS}[0].samples === {last - 1300 + 1}")
    assert abs(S(pg, "s.runs[0].start") - (3 + 400 * .02)) < 1e-6
    _undo(pg)
    pg.wait_for_function(f"{RUNS}[0].samples === 3000")


def test_where_nothing_was_found_a_stretch_is_still_marked(pg):                # noqa: F811
    """With the keys alone, in Hebrew: never an error with no way on."""
    _files(pg.env["data"])
    open_files(pg, "jumps.csv")
    pg.evaluate("window.__sv.setState({ lang: 'he' })")
    _dialog(pg, "noise")
    assert pg.locator(".cp-table").count() == 0 and "לא עולה ברצף" in plain(pg.locator(".cp").inner_text())
    assert pg.locator(".cp-rising button").all_inner_texts() == ["burst"]
    pg.focus(".cp-add")
    pg.keyboard.press("Enter")
    pg.wait_for_selector(".cp-table")
    assert "ונשאר מחוץ לקטע 1" in plain(pg.locator(".cp-left").inner_text())      # what is left out is said before it is chosen
    pg.focus(".cp-use")
    pg.keyboard.press("Enter")
    pg.wait_for_function(f"{RUNS}[0].samples < 3000")
    assert "ונשאר בחוץ" in plain(pg.locator(".toast").last.inner_text())


def test_a_time_that_only_rises_is_applied_whole_and_rows_put_in_order_are_said(pg):   # noqa: F811
    data = pg.env["data"]
    uneven = np.r_[np.arange(500) * .01, 5 + np.arange(400) * .1]               # its step changes: still a clock
    np.savetxt(os.path.join(data, "uneven.csv"), np.c_[np.arange(900), uneven], delimiter=",", header="time,clk", comments="", fmt="%.6g")
    np.savetxt(os.path.join(data, "falls.csv"), np.c_[uneven[::-1], np.arange(900)], delimiter=",", header="time,v", comments="", fmt="%.6g")
    open_files(pg, "uneven.csv")
    pg.locator(".run-head").first.click(button="right")
    menu_item(pg, "Time axis")
    pg.wait_for_function("document.querySelectorAll('.ta-col option').length > 1")
    pg.select_option(".ta-col", "clk")
    pg.wait_for_selector(".ta-stats")
    assert pg.locator(".cp").count() == 0
    pg.click(".ta-apply")
    pg.wait_for_function(f"{RUNS}[0].samples === 900 && Math.abs({RUNS}[0].end - 44.9) < 1e-6")
    open_files(pg, "falls.csv", clear=False)
    pg.locator(".toast", has_text="sorted").wait_for(timeout=15000)             # a falling time has no parts: said as it always was
