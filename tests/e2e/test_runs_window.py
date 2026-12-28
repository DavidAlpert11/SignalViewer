"""SWP-1: the Runs window - two studies run at once, each by a process of its own: the runs at once changed while one runs (seen in the round's own
lines), pause and go on, priority, the computer's cores, stop, and the page closed and opened again."""
import json
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import env, pg  # noqa: E402,F401

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
for p in (os.path.join(ROOT, "backend"), os.path.join(ROOT, "backend", "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)
from test_night import make  # noqa: E402

from svcore import night  # noqa: E402
from svcore import study as S  # noqa: E402


def _study(folder, name):
    folder.mkdir()
    p = make(folder, "1:1:400", workers=1, first=400, all=0.4)
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    d["name"] = name
    d["start"]["pick"] = {"how": "first", "n": 400}
    d["next"]["pick"]["n"] = 400
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f)
    return p


def _lines(path):
    """(runs going now, runs started) of the study's round, from its own lines."""
    runs = night.read(os.path.join(os.path.dirname(path), "next", "round_1"))["runs"].values()
    return sum(1 for r in runs if r.get("t0") and not r.get("t1")), sum(1 for r in runs if r.get("t0"))


def _until(pg, what, seconds=60):
    for _ in range(int(seconds / 0.2)):
        if what():
            return
        pg.wait_for_timeout(200)
    raise AssertionError("never happened")


def _start(pg, path):
    assert pg.evaluate("p => fetch('/api/sweeps/loop', { method: 'POST', headers: { 'content-type': 'application/json' }, "
                       "body: JSON.stringify({ study_path: p, action: 'next' }) }).then((r) => r.status)", path) == 200


def test_two_studies_from_the_runs_window(pg, tmp_path):
    aim, drag = _study(tmp_path / "a", "aim"), _study(tmp_path / "b", "drag")
    try:
        _start(pg, aim)
        pg.wait_for_selector(".status-runs:has-text('1 study is running: aim, round 1')", timeout=30000)
        _start(pg, drag)
        pg.wait_for_selector(".status-runs:has-text('2 studies are running')", timeout=30000)
        pg.keyboard.press("Control+k")                                        # from every area, by its name too
        pg.keyboard.type("Runs in the background")
        pg.keyboard.press("Enter")
        win = pg.locator(".runs-window")
        win.wait_for()
        a, b = win.locator(".rnw-row[data-name=aim]"), win.locator(".rnw-row[data-name=drag]")
        a.wait_for()
        b.wait_for()

        win.locator(".rnw-cores").fill("6")                                   # room for both, on any computer
        win.locator(".rnw-cores").press("Enter")
        a.locator(".rnw-atonce").fill("3")                                    # taken from the next run that starts
        a.locator(".rnw-atonce").press("Enter")
        _until(pg, lambda: _lines(aim)[0] == 3)
        assert S.load(aim).launcher.local_workers == 3                        # one value: the study's own

        a.locator(".rnw-pause").click()
        win.locator(".rnw-row[data-name=aim][data-state=paused]").wait_for()
        _until(pg, lambda: _lines(aim)[0] == 0)
        started = _lines(aim)[1]
        pg.wait_for_timeout(2000)
        assert _lines(aim)[1] == started
        a.locator(".rnw-pause").click()                                       # Go on
        _until(pg, lambda: _lines(aim)[1] > started)

        b.locator("[data-priority=free]").click()                             # drag takes only what nobody uses
        win.locator(".rnw-cores").fill("1")
        win.locator(".rnw-cores").press("Enter")
        win.locator(".rnw-row[data-name=drag][data-state=waiting]").wait_for(timeout=20000)
        _until(pg, lambda: _lines(drag)[0] == 0 and _lines(aim)[0] == 1)
        b.locator("[data-priority=first]").click()                            # ... and first: before aim
        _until(pg, lambda: _lines(drag)[0] == 1 and _lines(aim)[0] == 0)

        a.locator(".rnw-stop-now").click()
        win.locator(".rnw-row[data-name=aim][data-state=ended][data-how=stopped]").wait_for(timeout=30000)

        pg.reload()                                                           # the page closed and opened again: drag goes on
        pg.wait_for_selector(".status-runs:has-text('drag, round 1')", timeout=30000)
        said = pg.locator(".toast:has-text('Still running in the background: drag')")
        said.wait_for()
        said.locator("button", has_text="Show").click()
        pg.wait_for_selector(".sw-flow[data-flow=next]", timeout=30000)
        pg.locator(".status-runs").click()
        b = pg.locator(".runs-window .rnw-row[data-name=drag]")
        b.locator(".rnw-stop").click()                                        # Stop after this round
        b.locator(".rnw-stop-now").click()
        pg.wait_for_selector(".runs-window .rnw-row[data-name=drag][data-state=ended]", timeout=30000)
        assert "ended: stopped" in plain(pg.locator(".runs-window").inner_text())
        pg.wait_for_selector(".status-runs", state="detached")
        for row in ("drag", "aim"):
            pg.locator(f".runs-window .rnw-row[data-name={row}] .rnw-dismiss").click()
            pg.wait_for_selector(f".runs-window .rnw-row[data-name={row}]", state="detached")
        pg.keyboard.press("Escape")
        pg.wait_for_selector(".runs-window", state="detached")
    finally:
        pg.evaluate("() => fetch('/api/sweeps/running/cores', { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}' }).then((r) => r.status)")
        pg.evaluate("() => fetch('/api/sweeps/rounds-stop', { method: 'POST' }).then((r) => r.status)")
