"""The run flow around a round that comes back (a second signer, 2026-12-25): a tick stays on its combination - he ticked 13/3 and chose 17/3 -, a
renamed input reaches Data and Results at once, and its Undo after a round loses no input."""
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, frames  # noqa: E402,F401
from test_sweeps_flow import _to_sweeps  # noqa: E402
from columns_ui import set_kind  # noqa: E402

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
        try:
            pg.locator(".sw-open-whole").click(timeout=5000)
        except Exception:                                                # (it opened by itself meanwhile, and the button is gone)
            pass
    pg.wait_for_selector(".fr")
    pg.wait_for_function("window.__svSweeps.idle()")


def _step(pg, flow):
    pg.locator(f".sw-step-btn[data-flow={flow}]").click()
    pg.wait_for_selector(f".sw-flow[data-flow={flow}]")


def _round(pg, n):
    """One more round from Run, back in the table."""
    _step(pg, "next")
    pg.locator(".rn-go .rc-run[aria-disabled=false]").first.click()
    pg.wait_for_function(f"document.querySelector('.dialog-foot .btn.primary') || window.__svStudy.state().loopProgress?.running || window.__svStudy.state().loopProgress?.points.length === {n}")
    if pg.locator(".dialog-foot .btn.primary").count():                 # the rename is saved with it
        pg.locator(".dialog-foot .btn.primary").click()
    pg.wait_for_function(f"window.__svStudy.state().loopProgress?.points.length === {n} && !window.__svStudy.state().loopProgress.running", timeout=60000)
    pg.wait_for_function(f"window.__svSweeps.idle() && Math.max(...(window.__svSweeps.col('round')?.values ?? [{n}])) === {n}")
    frames(pg)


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
    pg.wait_for_function("window.__svSweeps.idle() && window.__svSweeps.state().studies[window.__svSweeps.state().active].answer?.counts.sets === 6", timeout=30000)
    now = pg.evaluate(VALUE, "payload")
    assert (now["params"], now["sets"], now["ticked"]) == (["payload"], 6, ticked), now
    # undone after a round: every row still has its input
    _step(pg, "columns")
    pg.locator("body").click(position={"x": 700, "y": 880})
    for _ in range(4):
        if pg.evaluate("!window.__svStudy.state().study.tables[0].rename"):
            break
        pg.keyboard.press("Control+z")
        frames(pg)                                                         # (undone as the key is heard; drawn before the next one)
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
    (tmp_path / "program.py").write_text(SLOW.replace("sleep(1.2", "sleep(600"))            # (it runs till it is stopped)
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
    pg.locator(".rn-go .rc-run[aria-disabled=false]").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.now?.running > 0", timeout=30000)
    pg.locator(".lp-stop-now").click()
    pg.wait_for_function("!window.__svStudy.state().loopProgress.running", timeout=30000)
    pg.wait_for_selector(".rn-came-back")
    assert "A round is running" not in pg.locator(".sw-study-wrap").inner_text()
    pg.wait_for_function("document.querySelector('.sw-study-wrap')?.innerText.includes('not run 3')", timeout=15000)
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
    pg.locator(".rn-go .rc-run[aria-disabled=false]").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.now?.running > 0", timeout=30000)
    pg.locator(".lp-stop-now").click()
    pg.wait_for_function("!window.__svStudy.state().loopProgress.running", timeout=30000)
    pg.wait_for_timeout(1500)                                              # guards "nothing happens": no complaint comes after the stop
    for flow in ("columns", "results", "data"):
        _step(pg, flow)
        shown = _plain(pg.locator(".app").inner_text())
        assert "no longer used" not in shown and "No column named" not in shown and "has no rows" not in shown, (flow, shown[:900])


def test_the_screen_stays_where_the_person_went_while_a_round_comes_in(pg, tmp_path):
    """A round's end opens Results once, at its end - never after the person moved: its table took 2 s to be read, and Run became Results under the hand."""
    import time

    from test_results_kept import _study

    from svcore import loop
    from svcore import study as S
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "mended").write_text("")
    loop.run_round(S.load(path))
    _open(pg, path)
    _step(pg, "next")

    def late(route):
        time.sleep(1.5)
        route.continue_()
    pg.route("**/api/sweeps/whole-table", late)
    calls = []
    pg.on("response", lambda r: calls.append(r.url) if "whole-table" in r.url else None)
    pg.locator(".rn-go .rc-run[aria-disabled=false]").first.click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.points.length === 2 && !window.__svStudy.state().loopProgress.running", timeout=60000)
    end = time.time() + 30
    while not calls and time.time() < end:                                     # (the round's rows came: its table is read, and Results is about to open)
        pg.wait_for_timeout(50)
    pg.wait_for_timeout(500)                                               # (the table is being read, slowly: the person moves in the middle)
    _step(pg, "next")
    pg.wait_for_timeout(5000)                                              # guards "nothing happens": Run does not become Results
    assert pg.locator(".sw-step-btn.on, .sw-step-btn[aria-current]").first.get_attribute("data-flow") == "next"


def test_a_result_that_lands_late_is_read_by_itself(pg, tmp_path):
    """The program ends, a child of it writes the result later: the page asks again by itself, and what it said meanwhile is gone."""
    from test_late_results import _late
    path = _late(tmp_path)
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function("window.__svStudy.state().study")
    _step(pg, "next")
    pg.locator(".rn-go .rc-run[aria-disabled=false]").first.click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.arriving && !window.__svStudy.state().loopProgress.running", timeout=60000)
    pg.wait_for_selector(".rn-answer:has-text('nothing came back yet - still looking')")
    said = pg.locator(".sw-study-wrap").inner_text()
    assert "No run of round" not in said and "did not come back" not in said and pg.locator(".rn-go .rc-run, .nr-rerun, .rc-send").count() == 0, said
    (tmp_path / "land").write_text("")                                      # now they are written
    pg.wait_for_function("window.__svStudy.state().loopProgress?.last?.back === 6", timeout=60000)
    pg.wait_for_selector(".fr", timeout=20000)
    pg.wait_for_function("window.__svSweeps.state().studies[window.__svSweeps.state().active].answer?.counts.missing === 0")
    assert pg.evaluate("window.__svStudy.state().error") == ""
    assert "did not come back" not in _plain(pg.locator(".fr").inner_text())


def test_a_page_whose_app_was_started_again_goes_on(pg, tmp_path):
    """Its table is not in the app any more: it is made again under the open page."""
    from test_results_kept import _study

    from svcore import loop
    from svcore import study as S
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "mended").write_text("")
    loop.run_round(S.load(path))
    _open(pg, path)
    pg.evaluate("() => { const g = window.__svSweeps.state(); return fetch('/api/sweep/drop', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ path: g.studies[g.active].tableId }) }).then((r) => r.status); }")
    _round(pg, 2)
    pg.wait_for_function("window.__svSweeps.idle() && window.__svSweeps.state().studies[window.__svSweeps.state().active].answer?.counts.sets === 6", timeout=30000)
    assert not pg.evaluate("window.__svSweeps.state().studies[window.__svSweeps.state().active].evalError")


def test_open_all_does_not_take_the_person_back(pg, tmp_path):
    """*Open all* reads the table; a step chosen meanwhile is where the person stays."""
    import time

    from test_results_kept import _study

    from svcore import loop
    from svcore import study as S
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "mended").write_text("")
    loop.run_round(S.load(path))
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function("window.__svStudy.state().result?.rows.length > 0")

    def slow(route):
        time.sleep(1.5)
        route.continue_()
    pg.route("**/api/sweeps/whole-table", slow)
    pg.route("**/api/sweep/open", slow)
    _step(pg, "results")
    if not pg.locator(".sw-open-whole").count():
        pytest.skip("the table opened by itself")
    pg.locator(".sw-open-whole").click()
    _step(pg, "next")
    pg.wait_for_timeout(6000)                                              # guards "nothing happens": Run does not become Results
    assert pg.locator(".sw-step-btn.on, .sw-step-btn[aria-current]").first.get_attribute("data-flow") == "next"


def test_a_round_over_before_the_page_asked_opens_results(pg, tmp_path):
    """Rule G: the page's first question about the round is answered when the round is over and its results are in the study: they open all the same."""
    import time

    from test_results_kept import _study

    from svcore import study as S
    path = _study(tmp_path, "{{round_dir}}/results", "never")
    (tmp_path / "mended").write_text("")
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function("window.__svStudy.state().study")
    _step(pg, "next")
    pg.wait_for_selector(".rn-go .rc-run[aria-disabled=false]")
    seen = []

    def over():
        h = S.load(path).history
        return bool(h) and all(p.state == "done" for p in h[-1].proposals)

    def hold(route):                                             # (the answer is asked for only when the round is over)
        end = time.time() + 60
        while not over() and time.time() < end:
            time.sleep(.05)
        time.sleep(1)                                            # (its point, a moment after its results)
        seen.append(over())
        route.continue_()
    pg.route("**/api/sweeps/loop/progress*", hold)
    pg.locator(".rn-go .rc-run").first.click()
    pg.wait_for_selector(".fr", timeout=60000)
    pg.unroute("**/api/sweeps/loop/progress*")
    pg.wait_for_function("window.__svSweeps.state().studies[window.__svSweeps.state().active].answer?.counts.sets === 3")
    assert seen and seen[0]


@pytest.mark.parametrize("way", ["list", "button"])
def test_words_said_to_be_chosen_stay_a_parameter(pg, tmp_path, way):
    """Values typed first, "you choose it" after: "'soft' is not a number", and the round could not run."""
    from test_results_kept import _study

    path = _study(tmp_path, "{{round_dir}}/results", "never")
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function("window.__svStudy.state().study")
    pg.evaluate("""() => window.__svStudy.edit((s) => ({ ...s, shared: [...s.shared, { name: "mode" }], search: { ...s.search, params: { ...s.search.params, mode: { text: "soft, mid, hard" } } }, unanswered: ["mode"] }))""")
    _step(pg, "columns")
    row = pg.locator("tr[data-col='mode']")
    if way == "list":
        set_kind(pg, "mode", "param")
    else:
        row.get_by_role("button", name="Parameter to tune").click()
    pg.wait_for_function("!window.__svStudy.state().study.unanswered")
    assert row.get_attribute("data-role") == "param" and not pg.evaluate("window.__svStudy.state().study.options")
    _step(pg, "next")
    pg.wait_for_function("+document.querySelector('.rb-said')?.dataset.runs > 0")               # counted, the three words among them
    pg.wait_for_selector("text=does not send")                                              # (what this study's command still lacks - and nothing of numbers)
    assert "is not a number" not in pg.locator(".sw-study-wrap").inner_text()
