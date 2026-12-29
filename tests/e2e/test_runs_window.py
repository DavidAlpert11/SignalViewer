"""SWP-1: the Runs page - two studies run at once, each by a process of its own: the computer's cores drawn, the runs at once changed while one runs
(seen in the round's own lines), a line opened, pause and go on, priority, stop, the ended ones cleared, and the page closed and opened again."""
import json
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_run_bar import _open  # noqa: E402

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


def _start(pg, path, **more):
    assert pg.evaluate("([p, more]) => fetch('/api/sweeps/loop', { method: 'POST', headers: { 'content-type': 'application/json' }, "
                       "body: JSON.stringify({ study_path: p, action: 'next', ...more }) }).then((r) => r.status)", [path, more]) == 200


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
        win = pg.locator(".runs-page")
        win.wait_for()
        a, b = win.locator(".rnw-row[data-name=aim]"), win.locator(".rnw-row[data-name=drag]")
        a.wait_for()
        b.wait_for()

        win.locator(".rq-cores-n").fill("6")                                  # room for both, on any computer
        win.locator(".rq-cores-n").press("Enter")
        a.locator(".rnw-atonce").fill("3")                                    # taken from the next run that starts
        a.locator(".rnw-atonce").press("Enter")
        _until(pg, lambda: _lines(aim)[0] == 3)
        assert S.load(aim).launcher.local_workers == 3                        # one value: the study's own

        win.locator(".rq-used[data-used='4']").wait_for()                     # the computer, drawn: aim's three squares and drag's one
        assert win.locator(".rq-core.used").count() == 4 and win.locator(".rq-core.free").count() == 2
        a.locator(".rq-twist").click()                                        # a line opened: what runs in it now, with its values and log
        a.locator(".rq-open .rq-runs li").nth(2).wait_for()
        a.locator(".rq-open .rq-log-btn").first.click()
        a.locator(".rq-open .rq-log").wait_for()
        a.locator(".rq-twist").click()

        a.locator(".rnw-pause").click()
        win.locator(".rnw-row[data-name=aim][data-state=paused]").wait_for()
        _until(pg, lambda: _lines(aim)[0] == 0)
        started = _lines(aim)[1]
        pg.wait_for_timeout(2000)
        assert _lines(aim)[1] == started
        a.locator(".rnw-pause").click()                                       # Go on
        _until(pg, lambda: _lines(aim)[1] > started)

        b.locator("[data-priority=free]").click()                             # drag takes only what nobody uses
        win.locator(".rq-cores-n").fill("1")
        win.locator(".rq-cores-n").press("Enter")
        win.locator(".rnw-row[data-name=drag][data-state=waiting]").wait_for(timeout=20000)
        _until(pg, lambda: _lines(drag)[0] == 0 and _lines(aim)[0] == 1)
        b.locator("[data-priority=first]").click()                            # ... and first: before aim
        _until(pg, lambda: _lines(drag)[0] == 1 and _lines(aim)[0] == 0)

        a.locator(".rnw-stop-menu").click()
        a.locator(".rnw-stop-now").click()
        win.locator(".rnw-row[data-name=aim][data-state=ended][data-how=stopped]").wait_for(timeout=30000)

        pg.reload()                                                           # the page closed and opened again: drag goes on
        pg.wait_for_selector(".status-runs:has-text('drag, round 1')", timeout=30000)
        said = pg.locator(".toast:has-text('Still running in the background: drag')")
        said.wait_for()
        said.locator("button", has_text="Show").click()
        pg.wait_for_selector(".sw-flow[data-flow=next]", timeout=30000)
        pg.locator(".sw-runs-btn:has(.sw-runs-n)").click()                   # its own place in the rail, with how many run
        b = pg.locator(".runs-page .rnw-row[data-name=drag]")
        b.locator(".rnw-stop-menu").click()
        b.locator(".rnw-stop").click()                                        # Stop after this round
        b.locator(".rnw-stop-menu").click()
        b.locator(".rnw-stop-now").click()
        pg.wait_for_selector(".runs-page .rnw-row[data-name=drag][data-state=ended]", timeout=30000)
        assert "ended: stopped" in plain(pg.locator(".runs-page").inner_text())
        pg.wait_for_selector(".status-runs", state="detached")
        pg.locator(".rq-clear").click()
        pg.locator(".runs-page .rq-none").wait_for()                          # nothing runs: said, with the way to Run
        pg.locator(".rq-go-run").click()
        pg.wait_for_selector(".sw-flow[data-flow=next]")
    finally:
        pg.evaluate("() => fetch('/api/sweeps/running/cores', { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{}' }).then((r) => r.status)")
        pg.evaluate("() => fetch('/api/sweeps/rounds-stop', { method: 'POST' }).then((r) => r.status)")


def test_one_waits_for_another_is_taken_back_and_what_ran_is_found(pg, tmp_path):
    """FIN-1 C1, C2, C4: Run's *Start*, the waiting line, the switch and the command at a study's end, what ran."""
    aim, drag = _study(tmp_path / "a", "aim"), _study(tmp_path / "b", "drag")
    try:
        _start(pg, aim)
        pg.wait_for_selector(".status-runs:has-text('1 study is running: aim, round 1')", timeout=30000)
        _open(pg, drag)
        bar = pg.locator(".rb.rn-go")
        bar.locator(".rb-when-kind").select_option("at")
        bar.locator(".rb-main").click(force=True)                             # (dimmed) no time yet: said, and nothing is sent
        assert "Type the time" in plain(bar.inner_text())
        bar.locator(".rb-when-time").fill("00:00")
        assert "It will start" in plain(bar.locator(".rb-when-said").inner_text())
        bar.locator(".rb-when-kind").select_option("after")
        bar.locator(".rb-when-which").select_option(label="aim")
        pg.route("**/api/sweeps/loop", lambda route: route.fulfill(status=409, json={"detail": "refused by the test"}))
        bar.locator(".rb-main").click()                                       # refused: the time chosen stays, the next press does not run at once
        pg.wait_for_function("window.__svStudy.state().error === 'refused by the test'")
        assert bar.locator(".rb-when").get_attribute("data-when") == "after" and "Run later" in bar.locator(".rb-main").inner_text()
        pg.unroute("**/api/sweeps/loop")
        bar.locator(".rb-main").click()
        bar.locator(".rb-waits:has-text('waits for')").wait_for(timeout=30000)
        assert not S.load(drag).history

        pg.locator(".sw-runs-btn").click()
        win = pg.locator(".runs-page")
        win.locator(".rnw-row[data-name=drag][data-state=begins]").wait_for(timeout=20000)
        win.locator(".rnw-row[data-name=drag] .rnw-cancel").click()           # taken back: it leaves the list, nothing ran
        win.locator(".rnw-row[data-name=drag]").wait_for(state="detached", timeout=20000)
        assert not S.load(drag).history
        _until(pg, lambda: pg.evaluate("() => fetch('/api/sweeps/rounds-running').then((r) => r.json()).then((d) => d.rounds.length)") == 1)     # (its process is gone)
        _start(pg, drag, begin={"after": win.locator(".rnw-row[data-name=aim]").get_attribute("data-id")})
        win.locator(".rnw-row[data-name=drag][data-state=begins]").wait_for(timeout=20000)

        tell = win.locator(".rq-tell input")
        assert tell.is_checked()
        out = tmp_path / "told.txt"
        win.locator(".rq-command input").fill(f"echo $SV_STUDY_NAME $SV_ENDED >> '{out}'")
        win.locator(".rq-command input").press("Enter")
        tell.click()
        _until(pg, lambda: pg.evaluate("() => fetch('/api/sweeps/running').then((r) => r.json()).then((d) => d.computer.tell === false && d.computer.command.startsWith('echo'))"))

        win.locator(".rnw-row[data-name=aim] .rnw-stop-menu").click()         # aim ends: drag begins by itself, and says so
        win.locator(".rnw-row[data-name=aim] .rnw-stop-now").click()
        win.locator(".rnw-row[data-name=drag][data-state=running]").wait_for(timeout=30000)
        assert "It began when aim ended: stopped." in plain(win.locator(".rnw-row[data-name=drag] .rnw-after").inner_text())
        _until(pg, lambda: _lines(drag)[1] > 0)
        win.locator(".rnw-row[data-name=drag] .rnw-stop-menu").click()
        win.locator(".rnw-row[data-name=drag] .rnw-stop-now").click()
        win.locator(".rnw-row[data-name=drag][data-state=ended]").wait_for(timeout=30000)
        win.locator(".rq-clear").click()                                      # dismissed - and still in what ran
        win.locator(".rq-ran summary").click()
        rows = win.locator(".rq-ran-table tbody tr")
        rows.nth(1).wait_for()
        assert [rows.nth(i).get_attribute("data-name") for i in range(2)] == ["drag", "aim"] and not out.exists()      # (he stopped both: no command)
        win.locator(".rq-ran-find").fill(f"{tmp_path.name} AIM")                # (its folder and its name)
        rows.nth(1).wait_for(state="detached")
        os.rename(aim, aim + ".gone")
        rows.first.locator(".rq-ran-open").click()
        pg.locator(".toast:has-text('not there any more')").wait_for()
        win.locator(".rq-ran-find").fill("DRAG")
        rows.first.locator(".rq-ran-open").click()
        win.wait_for(state="detached", timeout=30000)                         # the study opened
    finally:
        pg.evaluate("() => fetch('/api/sweeps/running/told', { method: 'POST', headers: { 'content-type': 'application/json' }, body: '{\"tell\": true, \"command\": \"\"}' }).then((r) => r.status)")
        pg.evaluate("() => fetch('/api/sweeps/rounds-stop', { method: 'POST' }).then((r) => r.status)")


def test_one_that_was_killed_while_it_waited_says_so_and_starts_from_its_line(pg, tmp_path):
    import time

    from svcore import study_lock
    drag = _study(tmp_path / "b", "drag")
    try:
        _start(pg, drag, begin={"at": time.time() + 3600})
        pg.wait_for_selector(".status-runs:has-text('waits until')", timeout=30000)
        os.kill(study_lock._read(study_lock.lock_file(drag))["pid"], 9)
        pg.locator(".status-runs").click()
        row = pg.locator(".runs-page .rnw-row[data-name=drag]")
        pg.wait_for_selector(".runs-page .rnw-row[data-name=drag][data-how=not_begun]", timeout=30000)
        assert "it did not begin" in plain(row.inner_text()) and "Nothing ran" in plain(row.locator(".rnw-not-begun").inner_text())
        row.locator(".rnw-start-again").click()
        pg.wait_for_selector(".runs-page .rnw-row[data-name=drag][data-state=running]", timeout=30000)
    finally:
        pg.evaluate("() => fetch('/api/sweeps/rounds-stop', { method: 'POST' }).then((r) => r.status)")
