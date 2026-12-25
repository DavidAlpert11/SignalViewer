"""The run flow around a round that comes back (a second signer, 2026-12-25): a tick stays on its combination - he ticked 13/3 and chose 17/3 -, a
renamed input reaches Data and Results at once, and its Undo after a round loses no input."""
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _to_sweeps  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
for p in (os.path.join(ROOT, "backend"), os.path.join(ROOT, "backend", "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)


def _plain(x):
    return "".join(c for c in x if c not in "\u2066\u2067\u2068\u2069")


def _open(pg, path):
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function("window.__svStudy.state().result?.rows.length > 0")
    _step(pg, "results")
    pg.wait_for_selector(".sw-open-whole, .fr")
    if pg.locator(".sw-open-whole").count():
        pg.locator(".sw-open-whole").click()
    pg.wait_for_selector(".fr")
    pg.wait_for_function("window.__svSweeps.idle()")


def _step(pg, flow):
    pg.locator(f".sw-step-btn[data-flow={flow}]").click()
    pg.wait_for_timeout(500)


def _round(pg, n):
    """One more round from Run, back in the table."""
    _step(pg, "next")
    pg.locator(".rn-go .rc-run:not([disabled])").first.click()
    pg.wait_for_timeout(500)
    if pg.locator(".dialog-foot .btn.primary").count():                 # the rename is saved with it
        pg.locator(".dialog-foot .btn.primary").click()
    pg.wait_for_function(f"window.__svStudy.state().loopProgress?.points.length === {n} && !window.__svStudy.state().loopProgress.running", timeout=60000)
    pg.wait_for_function("window.__svSweeps.idle()")
    pg.wait_for_timeout(800)


VALUE = """(name) => { const g = window.__svSweeps.state(), s = g.studies[g.active], a = s.answer, c = a?.sets.find((x) => x.name === name); return { params: a?.sets.filter((x) => x.group === 'param').map((x) => x.name),
    sets: a?.counts.sets, best: a?.sets.find((x) => x.name === '#goal') && Math.min(...a.sets.find((x) => x.name === '#goal').values), ticked: s.view.rerun.map((i) => c?.values[i]), pinned: s.view.pinned === null ? null : c?.values[s.view.pinned] }; }"""


def test_a_tick_and_a_name_stay_with_their_combination(pg, tmp_path):
    from test_results_kept import _study

    from svcore import loop
    from svcore import study as S
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "mended").write_text("")
    loop.run_round(S.load(path))
    _open(pg, path)
    first = pg.evaluate(VALUE, "a")
    assert first["params"] == ["a"] and first["sets"] == 3 and first["best"] == 2
    pg.locator("[data-act=all]").click()
    pg.locator(".sw-sets-table tbody tr").nth(1).locator("input[type=checkbox]").check()
    ticked = pg.evaluate(VALUE, "a")["ticked"]
    assert len(ticked) == 1
    # renamed: Data and Results say it at once, before any round
    _step(pg, "columns")
    box = pg.locator("tr[data-col='a'] .sw-col-name input").first
    box.fill("payload")
    box.press("Enter")
    pg.wait_for_function("window.__svSweeps.state().studies[window.__svSweeps.state().active].answer?.sets.some((x) => x.name === 'payload')")
    now = pg.evaluate(VALUE, "payload")
    assert (now["params"], now["sets"], now["best"], now["ticked"]) == (["payload"], 3, 2, ticked), now
    _step(pg, "results")
    assert "payload" in _plain(pg.locator(".fr").inner_text())
    _round(pg, 2)
    now = pg.evaluate(VALUE, "payload")
    assert (now["params"], now["sets"], now["ticked"]) == (["payload"], 6, ticked), now
    # undone after a round: every row still has its input
    _step(pg, "columns")
    pg.locator("body").click(position={"x": 700, "y": 880})
    for _ in range(4):
        if pg.evaluate("!window.__svStudy.state().study.tables[0].rename"):
            break
        pg.keyboard.press("Control+z")
        pg.wait_for_timeout(700)
    pg.wait_for_function("window.__svSweeps.state().studies[window.__svSweeps.state().active].answer?.sets.some((x) => x.name === 'a' && x.group === 'param')")
    now = pg.evaluate(VALUE, "a")
    assert (now["params"], now["sets"], now["best"]) == (["a"], 6, 2), now


def test_a_written_round_a_stop_and_a_start_over(pg, tmp_path):
    """16, 12: a round only written has its button in front, and running it is running it - not "Table has no rows"; 7: a stopped run is said so; 14, 11:
    after *Start over* nothing speaks of the forgotten rounds, and a round stopped at once asks for no column."""
    import json

    from test_run_states import SLOW
    from test_results_kept import _study

    from svcore import loop
    from svcore import study as S
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "program.py").write_text(SLOW)
    d = json.loads(open(path).read())
    d["tables"][0]["constraints"] = ["y < 100"]
    d["tables"][0]["roles"] = {}                                             # (nobody said what the program writes: only the goal and the limit do)
    open(path, "w").write(json.dumps(d))
    (tmp_path / "mended").write_text("")
    loop.write_next(S.load(path))
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function("window.__svStudy.state().study?.history.length === 1")
    _step(pg, "next")
    pg.wait_for_selector(".rc-written .rc-send.primary")
    run = _plain(pg.locator(".rc-next").inner_text())
    assert "Round 1: 3 runs" in run and "Run round 1: 3 runs" in run and pg.locator(".rc-run").count() == 0 and "stopped" not in run, run
    pg.locator(".rc-send").click()
    pg.locator(".dialog-foot .btn.primary").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.points.length === 1 && !window.__svStudy.state().loopProgress.running", timeout=60000)
    # another round, stopped: each run by what became of it
    (tmp_path / "slow").write_text("")
    pg.wait_for_selector("[data-testid=sw-places]")                          # (its results open by themselves)
    _step(pg, "next")
    pg.locator(".rn-go .rc-run:not([disabled])").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.now?.running > 0", timeout=30000)
    pg.locator(".lp-stop-now").click()
    pg.wait_for_function("!window.__svStudy.state().loopProgress.running", timeout=30000)
    pg.wait_for_selector(".rn-came-back")
    text = _plain(pg.locator(".sw-study-wrap").inner_text())
    assert "failed 0" in text and "not run 3" in text and "stopped before it ended" in text and "not started" in text and "failed (" not in text, text
    pg.wait_for_function("() => document.querySelector('.rn-go .rc-run')?.innerText.includes('Go on with the missing 3')")
    pg.locator(".rm-more").click()
    pg.locator(".menu.ctx button", has_text="Start over").click()
    pg.locator(".dialog-foot .btn.primary").click()
    pg.wait_for_function("window.__svStudy.state().study.history.length === 0")
    assert pg.evaluate("window.__svSweeps.state().studies.length") == 0
    for flow in ("results", "data"):
        _step(pg, flow)
        shown = _plain(pg.locator(".app").inner_text())
        assert "★" not in shown and "combinations" not in shown.split("Results")[-1][:300], (flow, shown[:900])
    _step(pg, "next")
    pg.locator(".rn-go .rc-run:not([disabled])").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.now?.running > 0", timeout=30000)
    pg.locator(".lp-stop-now").click()
    pg.wait_for_function("!window.__svStudy.state().loopProgress.running", timeout=30000)
    pg.wait_for_timeout(1500)
    for flow in ("columns", "results", "data"):
        _step(pg, flow)
        shown = _plain(pg.locator(".app").inner_text())
        assert "no longer used" not in shown and "No column named" not in shown and "has no rows" not in shown, (flow, shown[:900])
