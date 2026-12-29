"""Studies run from the app in rounds, as a checker walked them (2026-12-24): what Run, Data, Results and Columns say of the rounds is so -
one goal is one goal again after the second was taken back, a round run by hand is a round like the others, counts are whole numbers,
and no raw word is shown."""
import json
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, open_example, pg  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_flow import _idle, _panel  # noqa: E402
from test_sweeps_workspace import _flow, _more, _run_tab  # noqa: E402

STUDY = "window.__svStudy.state()"


def _plain(x):
    return "".join(c for c in x if c not in "\u2066\u2067\u2068\u2069").replace("\u00a0", " ")


def _settled(pg):
    _idle(pg)
    pg.wait_for_selector(".sw-flow[data-flow=results] .rv-body[data-busy='0']:not([data-state=wait])", timeout=90000)


def _press(pg):
    """The main button, and its question about the folder when there is one - which comes a moment after the press."""
    k = pg.evaluate(f"{STUDY}.loopProgress?.points.length ?? 0")
    pg.locator(".rc-run[aria-disabled=false]").click()
    pg.wait_for_function(f"!!document.querySelector('.dialog') || {STUDY}.loopProgress?.running || ({STUDY}.loopProgress?.points.length ?? 0) > {k}", timeout=60000)
    if pg.locator(".dialog").count():
        pg.locator(".dialog-foot .btn.primary").click()


def _round(pg, n):
    """The round on the screen sent by the main button; back when Results has it."""
    pg.locator(".rc-run[aria-disabled=false]").click()
    pg.wait_for_function(f"!{STUDY}.loopProgress?.running && {STUDY}.loopProgress?.points.length === {n}", timeout=120000)
    _settled(pg)


def test_near_the_best_round_after_round(pg):
    _open_case(pg, "next_near")
    _round(pg, 1)
    line = _plain(pg.locator(".ck-line").inner_text())
    total = pg.evaluate("window.__svSweeps.col('#rank').values.length")
    assert f"{total} of 12,832" in line, line                                      # U9: a count, whole
    # U3: a second goal, and back to one: the study's goal is what Results answers
    _flow(pg, "columns")
    one = pg.evaluate(f"JSON.stringify({STUDY}.study.tables[0].objective)")
    pg.evaluate("window.__svSweeps.ask({ objectives: [{ column: 'energy', direction: 'min', weight: 1 }, { column: 'settling_time', direction: 'min', weight: 1 }] })")
    pg.wait_for_function(f"JSON.stringify({STUDY}.study.tables[0].objective) !== {one!r}")
    pg.wait_for_function("window.__svSweeps.doc().question.objectives.length === 2")
    pg.evaluate("(o) => window.__svStudy.edit((s) => { s.tables[0].objective = JSON.parse(o); return s; })", one)
    _idle(pg)
    assert pg.evaluate("window.__svSweeps.doc().question.objectives.length") == 0
    # U8: a limit written in Columns is a line of the journal
    pg.evaluate("window.__svStudy.edit((s) => { s.tables[0].constraints = [...s.tables[0].constraints, 'settling_time <= 0.9']; return s; })")
    _flow(pg, "results")
    _settled(pg)
    _panel(pg, "Journal")
    assert "settling_time <= 0.9" in pg.locator(".sw-journal-lines").inner_text()
    pg.locator(".fr-back").first.click()
    # 7, 9: a round written and not sent is said on Run; its values did not run; its dialog keeps its paths inside
    _flow(pg, "next")
    _more(pg, "Advanced")
    pg.locator(".rc-write").click()
    pg.wait_for_function(f"{STUDY}.study.history.length === 2")
    pg.wait_for_selector(".rc-written")
    assert "Round 2 is written, not sent" in _plain(pg.locator(".rc-written").inner_text())
    pg.locator(".rc-send").click()
    text = pg.locator(".dialog .confirm-text")
    text.wait_for()
    assert text.evaluate("(e) => e.scrollWidth <= e.clientWidth + 1") and "launcher" not in pg.locator(".dialog").inner_text()
    pg.locator(".dialog-foot .btn.primary").click()
    # U7: run by hand, it is a round like the others: its best in the rounds, the screens follow
    pg.wait_for_function(f"!{STUDY}.loopProgress?.running && {STUDY}.loopProgress?.points.length === 2", timeout=120000)
    pg.wait_for_function(f"{STUDY}.study.history[1].proposals.every((x) => x.state === 'done')")
    _idle(pg)
    _flow(pg, "next")
    _run_tab(pg, "rounds")
    row = pg.locator(".lp-rounds tr[data-round='2'] td")
    row.first.wait_for()
    assert row.nth(4).inner_text() != "–"


def test_the_design_choices_columns_say_no_false_product(pg):
    _open_case(pg, "options")
    _flow(pg, "columns")
    pg.wait_for_function("document.querySelector('.pl-in-envelope')?.innerText === '207'")
    lead = _plain(pg.locator(".ec-page").inner_text())
    assert "207 runs" in lead.replace("\n", " ") and "0 controller" not in lead and "0 filter_type" not in lead, lead[:300]
    assert [pg.locator(f"tr[data-col={c}] .pl-count").inner_text() for c in ("controller", "filter_type", "kp")] == ["2", "2", "2"]


def test_the_demo_has_runs_in_data(pg):
    open_example(pg, "smartSweepDemo")
    pg.wait_for_selector(".dm-strip")
    if pg.locator(".dm-reset").is_enabled():
        pg.locator(".dm-reset").click()
        pg.locator(".dialog-foot .btn.primary").click()
        pg.wait_for_function("document.querySelector('.dm-strip').dataset.round === '0'")
    pg.locator(".dm-next").click()
    pg.wait_for_function(f"{STUDY}.demoProgress.points.length >= 1 && !{STUDY}.demoProgress.running", timeout=120000)
    _flow(pg, "data")
    pg.wait_for_selector(".sw-no-runs")
    pg.wait_for_function("!document.querySelector('.sw-no-runs').innerText.includes('No runs yet')")


def test_the_first_few_hold_what_they_are_numbered_for(pg):
    """U5: with runs missing, the list beside the picture was filled up with combinations over a limit."""
    _open_case(pg, "failing")
    pg.locator(".rc-run[aria-disabled=false]").click()
    pg.wait_for_selector(".sw-flow[data-flow=results] .rv-body[data-state=missing][data-busy='0']", timeout=90000)
    ranked = pg.evaluate("window.__svSweeps.col('#rank').values.filter(Number.isFinite).length")
    rows = pg.locator("[data-testid=sw-places] tbody[data-place]")
    assert 0 < rows.count() == min(5, ranked)


def test_the_details_say_what_changed_in_the_goal(pg):
    _open_case(pg, "next_near")
    _round(pg, 1)
    pg.evaluate("window.__svStudy.edit((s) => { s.tables[0].constraints = [...s.tables[0].constraints, 'settling_time <= 0.9']; return s; })")
    _flow(pg, "next")
    pg.wait_for_selector(".rc-run[aria-disabled=false]")
    _press(pg)
    pg.wait_for_function(f"!{STUDY}.loopProgress?.running && {STUDY}.loopProgress?.points.length === 2", timeout=120000)
    _settled(pg)
    pg.locator(".tp-details-btn, button:has-text('Details')").first.click()
    text = _plain(pg.locator(".tp-details").inner_text())
    assert "limit added: settling_time <= 0.9" in text and "##" not in text and "T1:" not in text, text


def test_a_round_gone_on_with_is_whole_on_every_screen(pg):
    """U7: *Go on with the missing* brought the runs, and Results still said "66 of 81 came back"."""
    _open_case(pg, "next_near")
    _round(pg, 1)
    _flow(pg, "next")
    pg.evaluate("window.__svStudy.edit((s) => { s.launcher.local_workers = 1; return s; })")
    pg.wait_for_selector(".rc-run[aria-disabled=false]")
    _press(pg)
    pg.wait_for_function(f"{STUDY}.loopProgress?.running && {STUDY}.loopProgress.now?.round === 2 && {STUDY}.loopProgress.now.done >= 2", timeout=60000)
    pg.locator(".lp-stop-now").click()
    pg.wait_for_function(f"{STUDY}.loopProgress?.interrupted && !{STUDY}.loopProgress.running", timeout=60000)
    sent = pg.evaluate(f"{STUDY}.study.history.reduce((a, r) => a + r.proposals.length, 0)")
    _flow(pg, "next")
    pg.wait_for_selector(".rc-run[aria-disabled=false]")
    pg.locator(".rc-run[aria-disabled=false]").click()
    pg.wait_for_function(f"!{STUDY}.loopProgress?.running && !{STUDY}.loopProgress?.interrupted && {STUDY}.loopProgress?.points.at(-1).runs === {sent}", timeout=120000)
    _flow(pg, "results")
    _settled(pg)
    pg.wait_for_function("!document.querySelector('.ck-line').innerText.includes('have their result')", timeout=15000)
    holding = pg.evaluate("window.__svSweeps.col('#holds').values.filter((x) => x === 1).length")
    total = pg.evaluate("window.__svSweeps.col('#holds').values.length")
    _flow(pg, "next")
    _run_tab(pg, "rounds")
    card = pg.locator("[data-testid=sw-best-run]")
    card.wait_for()
    pg.wait_for_function("(t) => document.querySelector('[data-testid=sw-best-run]')?.innerText.includes(t)", arg=f"{holding} of {total}")
    # the headline is the chosen one: the round it says is that one's, not the star's
    other = pg.evaluate(f"""() => {{ const p = {STUDY}.loopProgress, b = p.best.values, x = p.tried.find((y) => y.round !== p.tried.find((z) => Object.keys(b).every((k) => z.values[k] === b[k])).round);
        window.__svStudy.edit((s) => ({{ ...s, chosen: {{ set: x.values, why: 'calmer', when: '2026-12-24T10:00:00+00:00', goal: 1 }} }})); return x.round; }}""")
    pg.wait_for_function("(k) => { const x = document.querySelector('[data-testid=sw-best-run]')?.innerText || ''; return x.includes('✓') && x.includes(`found in round ${k}`); }", arg=other)


def test_run_the_written_files_runs_that_round_and_no_file_of_another_is_lost(pg):
    """L1: written (round 2), another run (round 3), *Run the written files*: it emptied round 3."""
    _open_case(pg, "next_near")
    _round(pg, 1)
    folder = os.path.dirname(pg.evaluate(f"{STUDY}.path"))
    _flow(pg, "next")
    _more(pg, "Advanced")
    pg.locator(".rc-write").click()
    pg.wait_for_function(f"{STUDY}.study.history.length === 2")
    pg.wait_for_selector(".rc-run[aria-disabled=false]")
    pg.locator(".rc-run[aria-disabled=false]").click()
    pg.wait_for_function(f"!{STUDY}.loopProgress?.running && {STUDY}.loopProgress?.points.some((x) => x.round === 3)", timeout=120000)
    _settled(pg)
    three = os.path.join(folder, "next", "round_3", "results")
    had = {f: open(os.path.join(three, f), "rb").read() for f in os.listdir(three)}
    assert len(had) > 12
    _flow(pg, "next")
    if not pg.locator(".rc-send").count():
        _more(pg, "Advanced")
    assert "Round 2 is written, not sent" in _plain(pg.locator(".rc-written").inner_text())
    pg.locator(".rc-send").click()
    pg.locator(".dialog .confirm-text").wait_for()
    assert "round 2" in pg.locator(".dialog").inner_text() and "round_2" in pg.locator(".dialog .confirm-text").inner_text()
    pg.locator(".dialog-foot .btn.primary").click()
    pg.wait_for_function(f"!{STUDY}.loopProgress?.running && {STUDY}.loopProgress?.points.length === 3", timeout=120000)
    assert {f: open(os.path.join(three, f), "rb").read() for f in os.listdir(three)} == had
    pg.wait_for_function(f"{STUDY}.study.history[1].proposals.every((x) => x.state === 'done')")
    pg.wait_for_selector(".rc-written", state="detached")


def test_an_example_opened_again_keeps_the_rounds_run_in_it(pg):
    """L2: *Near the best* opened again erased its rounds."""
    _open_case(pg, "next_near")
    _round(pg, 1)
    mine = pg.evaluate(f"{STUDY}.path")
    three = os.path.join(os.path.dirname(mine), "next", "round_1", "results")
    had = sorted(os.listdir(three))
    _open_case(pg, "next_near", again=True)
    pg.wait_for_function(f"{STUDY}.path !== {mine!r} && {STUDY}.study && !({STUDY}.study.history || []).length")
    assert sorted(os.listdir(three)) == had
    toast = pg.locator(".toast", has_text="you ran in this example before is kept")
    toast.locator("button", has_text="Open").click()
    pg.wait_for_function(f"{STUDY}.path === {mine!r} && {STUDY}.study?.history.length === 1")


def test_new_study_pressed_while_a_rounds_first_results_open_stays(pg):
    """The round's table came in over *New study…* that was pressed meanwhile, and took the person back (seen once, on a slow machine)."""
    _open_case(pg, "next_near")
    held = []
    pg.route("**/api/sweeps/whole-table", lambda r: held.append(r))                # the table's answer waits in our hand
    pg.locator(".rc-run[aria-disabled=false]").click()
    deadline = 1200
    while not held and deadline:
        pg.wait_for_timeout(100)
        deadline -= 1
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="New study").click()
    pg.locator(".sw-cases-open").wait_for()
    assert held
    pg.unroute("**/api/sweeps/whole-table")                                                       # (what is held goes on by itself)
    pg.wait_for_function("window.__svSweeps.idle() && !!window.__svSweeps.col('#rank')")         # the table came in ...
    pg.locator(".toast[data-key=sv-round-in], .toast", has_text="Round 1").first.wait_for()
    assert pg.locator(".sw-cases-open").count() == 1                                              # ... and the page asked for stays


def test_names_with_a_space_and_a_unit_in_a_study_run_from_the_app(pg, tmp_path):
    """B5: an input "peak load" and a result "miss [m]" - sent, read back, limited, aimed at, and a next round around the best."""
    (tmp_path / "prog.py").write_text(
        "import csv, os, sys\na = sys.argv[1:]\nout, p = a[0], dict(zip(a[1::2], map(float, a[2::2])))\nos.makedirs(os.path.dirname(out), exist_ok=True)\n"
        "with open(out, 'w', newline='') as f:\n    w = csv.writer(f); w.writerow([*p, 'miss [m]', 'top speed']); w.writerow([*p.values(), abs(p['peak load'] - 30) + p['wind'], p['peak load'] * 2])\n")
    study = {"version": 1, "name": "names", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "roles": {"miss [m]": "output", "top speed": "output", "wind": "scenario"},
                                                        "constraints": ['col("top speed") < 90'], "objective": {"expr": 'col("miss [m]")', "sense": "min"}}],
             "shared": [{"name": "peak load"}], "search": {"params": {"peak load": {"text": "10:10:60"}}}, "start": {"scenarios": {"T1": {"wind": [0, 5]}}, "pick": {"how": "all"}},
             "launcher": {"submit": [sys.executable, "{{study_dir}}/prog.py", "{{results_dir}}/stat_{{run_id}}.csv", "{{param_pairs}}"], "submit_mode": "run", "local_workers": 2,
                          "results": {"dir": "{{round_dir}}/results", "pattern": "stat_*.csv"}}}
    f = tmp_path / "names.svstudy.json"
    f.write_text(json.dumps(study))
    bad = []
    pg.on("response", lambda r: bad.append((r.status, r.url, r.text()[:200])) if r.status >= 400 and "/api/sweep" in r.url else None)
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.evaluate("p => window.__svRequestStudy(p)", str(f))
    pg.wait_for_function(f"{STUDY}.study?.name === 'names'")
    _flow(pg, "next")
    _round(pg, 1)
    head = _plain(pg.locator(".fr-say").inner_text())
    assert "peak load 30" in head and "miss [m] 5" in head and "top speed" in head, head
    assert "at most 90" in head or "below 90" in head or "under 90" in head or "< 90" in _plain(pg.locator(".ck-line").inner_text()), head
    _flow(pg, "next")
    _round(pg, 2)
    assert pg.evaluate(f"{STUDY}.study.history[1].proposals.every((p) => p.state === 'done')")
    assert pg.evaluate("window.__svSweeps.col('peak load').values.length") > 6
    _flow(pg, "data")
    _idle(pg)
    text = _plain(pg.locator(".sw-study-wrap").inner_text())
    assert "empty column" not in text and not bad, (bad, text[:600])


def test_a_round_after_one_that_was_only_written(pg):
    """B6, 8, 9, 14, 15: round 2 written, round 3 run - each screen says so, and nothing "did not come back"."""
    _open_case(pg, "next_near")
    _round(pg, 1)
    _flow(pg, "next")
    _more(pg, "Advanced")
    pg.locator(".rc-write").click()
    pg.wait_for_selector(".rc-written")
    pg.locator(".rc-run[aria-disabled=false]").click()
    pg.wait_for_selector(".rn-answer:has-text('Starting the runs'), .rn-answer:has-text('Round 3 is running')")
    pg.wait_for_function(f"!{STUDY}.loopProgress?.running && {STUDY}.study.history.length === 3 && {STUDY}.loopProgress?.points.at(-1)?.round === 3", timeout=120000)
    _settled(pg)
    head = _plain(pg.locator(".sw-study-wrap").inner_text())
    assert "did not come back" not in head and "Round 2 is written, not sent" in head, head[:900]
    pg.wait_for_function("(window.__sv.state().toasts ?? []).some((x) => /^Round 3 came back/.test(x.text))")
    _flow(pg, "next")
    _run_tab(pg, "rounds")
    assert "24 written, not sent" in _plain(pg.locator(".lp-rounds tr[data-round='2']").inner_text())
