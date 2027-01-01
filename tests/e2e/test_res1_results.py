"""RES-1: Results tells the truth at a glance. A list of values says it is a list, with *search between* (a value between is
then tried); nothing meets the limit - the picture is of the limit, some do - hollow points break it; one next step, the same
on Results and Run; why it stopped and a better one than the choice; how sure, in one sentence."""
import json
import os
import re
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import edit_report, env, goto_folder, pg  # noqa: E402,F401
from test_sweeps_flow import _bar_menu, _close_studies, _idle, _to_sweeps  # noqa: E402

PROGRAM = '''import csv, os, sys
a = sys.argv[1:]; out, per = a[1], a[3]; p = {a[i].split(":")[-1]: float(a[i + 1]) for i in range(4, len(a), 2)}
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model import answer
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, f"result_{per}.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["kp", "kd", "settle", "overshoot"]); w.writerow([p["kp"], p["kd"], *answer(p["kp"], p["kd"])])
'''
MODEL = '''def answer(kp, kd):
    return round(4 + 2 * (kp - 1.3) ** 2 + 3 * (kd - .6) ** 2, 3), round(6 + 4 * abs(kp - 1.3) + 6 * abs(kd - .6), 3)
'''
SHOTS = os.environ.get("SV_SHOTS", "")


def _study(folder, limit=10, name="pidtune"):
    ns = {}
    exec(MODEL, ns)
    (folder / "bin").mkdir(parents=True)
    (folder / "bin" / "model.py").write_text(MODEL)
    (folder / "bin" / "program.py").write_text(PROGRAM)
    (folder / "next" / "round_1").mkdir(parents=True)
    runs, rows = [], []
    for kp in (0.5, 1.0, 1.5, 2.0):
        for kd in (0.2, 1.0):
            n = len(runs) + 1
            settle, over = ns["answer"](kp, kd)
            runs.append({"run_id": f"r{n}", "run_index": n, "table": "T1", "values": {"kp": kp, "kd": kd}, "reason": "start", "state": "done"})
            rows.append(f"{kp},{kd},{settle},{over},r{n},1,done\n")
    (folder / "next" / "round_1" / "collected_T1.csv").write_text("kp,kd,settle,overshoot,run_id,round,state\n" + "".join(rows))
    (folder / "next" / "round_1" / "submit.json").write_text(json.dumps({"ended": {"reason": "runs_ended"}}))
    (folder / f"{name}.svstudy.json").write_text(json.dumps({
        "version": 1, "name": name, "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "constraints": [f"overshoot <= {limit}"],
                                                "roles": {"kp": "param", "kd": "param", "settle": "output", "overshoot": "output"}, "objective": {"expr": "settle", "sense": "min"}}],
        "shared": [{"name": "kp"}, {"name": "kd"}], "search": {"params": {"kp": {"text": "0.5:0.5:2"}, "kd": {"text": "0.2, 1"}}}, "start": {},
        "launcher": {"mode": "run", "submit": [sys.executable, "program.py", "-o", "{{results_dir}}", "-per", "{{run_index}}", "{{param_pairs}}"], "local_workers": 2,
                     "workdir": {"folder": "{{study_dir}}/bin"}, "results": {"dir": "{{study_dir}}/stat/{{study}}/round_{{round}}", "pattern": "result_*.csv"}},
        "history": [{"round": 1, "date": "2026-12-01T10:00:00", "folder": "next/round_1", "proposals": runs}], "next": {"batch": 8}}))


def _open(pg, folder, name="pidtune"):
    _to_sweeps(pg)
    _close_studies(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text=f"{name}.svstudy.json").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function(f"window.__svStudy.state().study?.name === '{name}'")


def _results(pg):
    pg.locator(".sw-step-btn[data-flow=results]").click()
    _idle(pg)
    pg.wait_for_selector(".rv-body[data-busy='0']:not([data-state=wait])", timeout=30000)


def _ran(pg, k):
    """Round k came back and is in the study the page holds."""
    pg.wait_for_function(f"(() => {{ const s = window.__svStudy.state(); return !s.loopProgress?.running && (s.study?.history?.length ?? 0) >= {k} && s.loopProgress?.round >= {k}; }})()", timeout=120000)


def _run_round(pg, k):
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.wait_for_selector(".rc-run:not([disabled])")
    pg.locator(".rc-run").click()
    _ran(pg, k)


def _shot(pg, name):
    if SHOTS:
        pg.screenshot(path=os.path.join(SHOTS, f"{name}.png"))


def _values(pg, k, name):
    return pg.evaluate(f"window.__svStudy.state().study.history[{k - 1}].proposals.map(p => p.values.{name})")


def test_one_next_step_a_list_that_says_it_and_a_better_one(pg, tmp_path):
    folder = tmp_path / "a"
    _study(folder)
    _open(pg, folder)
    # A1: under each parameter's values, how they are searched
    pg.locator(".sw-step-btn[data-flow=columns]").click()
    kd = pg.locator(".pl-searched[data-searched=listed]")
    assert "only these 2 values" in kd.inner_text() and "search between them too" in kd.inner_text()
    assert "4 values first, then anything from 0.5 to 2" in pg.locator(".pl-searched[data-searched=between]").inner_text()
    _shot(pg, "a1_columns")
    _results(pg)
    # A3: the black button is the round Run shows, by its number of runs
    black = pg.locator(".fr .btn.primary")
    assert black.count() == 1
    pg.wait_for_selector(".fr-acts [data-act=next].primary", timeout=30000)
    said = plain(black.inner_text())
    m = re.match(r"Next: round 2, (\d+) runs? (near the best|towards the limit)", said)
    assert m, said
    assert "4 neighbours:" in pg.locator(".fr-say").inner_text() or "neighbour" in pg.locator(".fr-say").inner_text()          # A5
    _shot(pg, "a3_results_round1")
    black.click()
    pg.wait_for_selector(".rc-next .rn-answer")
    pg.wait_for_selector(f".rb-play[data-runs='{m[1]}']")                              # (the run bar's own number)
    # A3: after a decision the black one is the summary, with the command beside it, and no recording button unless one is set up
    _results(pg)
    pg.locator("[data-act=choose]").click()
    pg.locator(".cho-ok").click()
    pg.wait_for_selector("[data-testid=sw-chosen]")
    pg.wait_for_selector(".fr-acts [data-act=boss].primary")
    assert pg.locator(".fr .btn.primary").count() == 1 and pg.locator(".fr-acts [data-act=copy-command]").count() == 1
    assert pg.locator(".fr-acts [data-act=record]").count() == 0
    _shot(pg, "a3_results_chosen")
    # round 2, and A1: said in Results; the switch, and a value between is tried
    _run_round(pg, 2)
    _results(pg)
    only = pg.locator("[data-testid=sw-ended] [data-only=kd]")
    assert "kd was tried only at 0.2 and 1" in plain(only.inner_text())
    _shot(pg, "a1_results_only")
    only.locator("[data-act=search-between]").click()
    pg.wait_for_function("window.__svStudy.state().study.search.params.kd.between === true")
    _results(pg)
    assert pg.locator("[data-only=kd]").count() == 0
    _run_round(pg, 3)
    assert any(v not in (0.2, 1) for v in _values(pg, 3, "kd")), _values(pg, 3, "kd")
    # A4: a better one than the choice was found - said over the headline, with its two ways
    _results(pg)
    better = pg.locator("[data-testid=sw-ended] .rv-ended-better")
    better.wait_for()
    assert re.search(r"A better one than your choice was found: [\d.]+ instead of [\d.]+ \(.\d+ %\)", plain(better.inner_text())), better.inner_text()
    assert better.locator("[data-act=take-better]").count() == 1
    _shot(pg, "a4_better")
    better.locator("[data-act=keep-mine]").click()
    pg.wait_for_selector("[data-testid=sw-ended] .rv-ended-better", state="detached")
    assert pg.evaluate("window.__svStudy.state().study.chosen.best.goal") < 4.56
    # A5: the neighbours nobody ran are sent by the sentence's own button
    near = pg.locator("[data-act=run-near]")
    if near.count():
        _shot(pg, "a5_run_near")
        k = pg.evaluate("window.__svStudy.state().study.history.length")
        near.click()
        _ran(pg, k + 1)


def test_why_it_stopped_is_said_over_the_headline(pg, tmp_path):
    folder = tmp_path / "s"
    _study(folder, name="stop")
    _open(pg, folder, "stop")
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.locator(".lp-run-mode [data-run=converge] input").check()
    pg.wait_for_selector(".lp-run:not([disabled])")
    pg.locator(".lp-run").click()
    pg.wait_for_function("window.__svStudy.state().loopProgress?.converged === true && !window.__svStudy.state().loopProgress.running", timeout=180000)
    _results(pg)
    said = plain(pg.locator("[data-testid=sw-ended] .rv-ended-why").inner_text())
    assert re.match(r"Stopped after round \d+: (\d+ rounds with nothing better|the rounds were better)", said), said
    _shot(pg, "a4_stopped")


def test_nothing_meets_it_the_picture_is_of_the_limit(pg, tmp_path):
    folder = tmp_path / "n"
    _study(folder, limit=2, name="none")
    _open(pg, folder, "none")
    _results(pg)
    fig = pg.locator("[data-testid=sw-picture]")
    fig.wait_for()
    assert "none meets the limit" in fig.locator("h2").inner_text() and fig.locator("h2").inner_text().startswith("Overshoot")
    svg = fig.locator("svg")
    assert svg.locator("[data-hollow]").count() == 8 and svg.locator("[data-legend=breaks]").count() == 1 and svg.locator("[data-legend=holds]").count() == 0
    box = svg.locator("[data-hollow]").first.bounding_box()
    pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    pg.wait_for_selector(".op-tip:has-text('breaks overshoot')")
    _shot(pg, "a2_none_hold")


def test_some_meet_it_those_that_do_not_are_hollow(pg, tmp_path):
    folder = tmp_path / "h"
    _study(folder, limit=9.5, name="some")
    _open(pg, folder, "some")
    _results(pg)
    svg = pg.locator("[data-testid=sw-picture] svg")
    assert svg.locator("[data-legend=holds]").count() == 1 and svg.locator("[data-legend=breaks]").count() == 1 and svg.locator("[data-hollow]").count() > 0
    _shot(pg, "a2_some_hold")


def test_what_the_engine_knows_and_the_small_things(pg, tmp_path):
    """C and B: what moves a limit and how well it is foretold; words stay as typed; the runs that came back; the report's title."""
    folder = tmp_path / "k"
    _study(folder, name="know")
    _open(pg, folder, "know")
    pg.locator(".sw-step-btn[data-flow=columns]").click()
    field = pg.locator("tr[data-col=kp] .pl-text")
    field.fill("0.5 to 2 step 0.5")
    field.press("Enter")
    pg.wait_for_function("window.__svStudy.state().study.search.params.kp.typed === '0.5 to 2 step 0.5'")
    assert field.input_value() == "0.5 to 2 step 0.5" and "read as 0.5:0.5:2" in plain(pg.locator("tr[data-col=kp] .pl-read-as").inner_text())
    _shot(pg, "b_typed")
    _results(pg)
    worth = pg.locator("[data-testid=sw-worth]")
    worth.wait_for()
    assert "Predictions are reliable for: " in plain(worth.inner_text())
    # FIN-1: what moves a limit is the bars' now, and not said a second time in words
    matters = pg.locator("[data-testid=sw-matters]")
    matters.wait_for()
    matters.locator("[data-act=matters-of]").select_option(label="overshoot <= 10")
    assert matters.get_attribute("data-of") == "overshoot <= 10" and matters.locator(".km-bars li, .km-none").count() >= 1
    assert "is moved mostly by" not in plain(pg.locator(".fr-side").inner_text())
    assert pg.locator("[data-testid=sw-places] th", has_text="overshoot").count() == 1          # the limit's column beside the goal
    _shot(pg, "c_results")
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.locator(".nr-tabbar [data-tab=rounds]").click()
    assert "8 of 8 came back" in pg.locator(".lp-rounds tr[data-round='1']").inner_text()
    _results(pg)
    pg.locator(".fr-acts [data-act=export]").click()
    pg.locator(".menu.ctx [data-cmd=sw-boss]").click()
    assert pg.locator(".tp-boss-page h2").inner_text() == "One-page summary"
    pg.locator(".tp-boss-page .tp-boss-report").click()
    edit_report(pg)                                                # read first; the library is beside the editor
    assert pg.evaluate("window.__sv.state().ws.report.doc.text").startswith("# know\n")
    assert pg.locator(".rd-lib details.rd-cat").first.get_attribute("class").split()[1] == "rd-cat-sweep"
    _shot(pg, "b_report")


NOISY = '''def answer(kp, kd):
    shake = ((kp * 7919.3 + kd * 104729.7) * 1.618) % 1 - .5                       # the program's own scatter, the same for the same inputs
    return round(9 - 2 * kp - 1.5 * kd * (kp > 2) + 1.6 * shake, 3), round(4 * kp + 3 * kd, 3)
'''


def _many(folder, name):
    """One round of 72 combinations of a program whose results jump, held back by its limit."""
    _study(folder, limit=14, name=name)
    (folder / "bin" / "model.py").write_text(NOISY)
    ns, f = {}, folder / f"{name}.svstudy.json"
    exec(NOISY, ns)
    s = json.loads(f.read_text())
    s["search"]["params"] = {"kp": {"text": "0:0.05:4"}, "kd": {"text": "0:0.05:3"}}
    runs, rows = [], []
    for i in range(72):
        kp, kd = round(round((i * 0.7548776662 % 1) * 80) * .05, 2), round(round((i * 0.5698402909 % 1) * 60) * .05, 2)
        settle, over = ns["answer"](kp, kd)
        runs.append({"run_id": f"r{i + 1}", "run_index": i + 1, "table": "T1", "values": {"kp": kp, "kd": kd}, "reason": "start", "state": "done"})
        rows.append(f"{kp},{kd},{settle},{over},r{i + 1},1,done\n")
    (folder / "next" / "round_1" / "collected_T1.csv").write_text("kp,kd,settle,overshoot,run_id,round,state\n" + "".join(rows))
    s["history"][0]["proposals"] = runs
    f.write_text(json.dumps(s))


def test_what_the_estimates_know_in_one_card(pg, tmp_path):
    """FIN-1 C5, B5, B3: a bar a parameter, for the goal and for a limit; the ones that cannot be told from the best, ticked by a press; what the
    limit costs, and the runs that check it - the limit stays."""
    folder = tmp_path / "w"
    _many(folder, "cost")
    _open(pg, folder, "cost")
    _results(pg)
    card = pg.locator("[data-testid=sw-matters]")
    card.wait_for()
    assert card.locator(".km-bars li").first.get_attribute("data-param") == "kp" and card.locator(".km-bars li").count() == 2
    wide = [x.bounding_box()["width"] for x in card.locator(".km-bar").all()]
    assert wide[0] > wide[1] > 0
    _shot(pg, "f_matters")
    card.locator("[data-act=matters-of]").select_option(label="overshoot <= 14")
    assert card.locator(".km-bars li").count() == 2 and card.get_attribute("data-of") == "overshoot <= 14"
    said = plain(card.locator("[data-km=alike]").inner_text())
    m = re.search(r"[\d.]+, and (\d+) others? cannot be told from it", said)
    assert m, said
    cost = plain(card.locator("[data-km=cost]").inner_text())
    assert re.search(r"Loosening overshoot from 14 to 15 is expected to give settle [\d.]+ instead of [\d.]+ \(an estimate; 6 combinations to check\)", cost), cost
    # the others are ticked in the list there is
    card.locator("[data-act=show-alike]").click()
    pg.wait_for_selector(".sw-sets-table")
    assert pg.evaluate("(() => { const s = window.__svSweeps.state(); return s.studies[s.active].view.rerun.length; })()") == int(m[1]) + 1
    _shot(pg, "f_alike")
    pg.evaluate("window.__svSweeps.state().setView({ rerun: [] })")
    # checked: a round of those six, over the limit that stays as it was
    pg.locator("[data-act=check-cost]").click()
    _ran(pg, 2)
    got = pg.evaluate("window.__svStudy.state().study.history[1].proposals.map(p => 4 * p.values.kp + 3 * p.values.kd)")
    assert len(got) == 6 and max(got) > 14 and max(got) <= 15 + 1e-6, got
    assert pg.evaluate("window.__svStudy.state().study.tables[0].constraints") == ["overshoot <= 14"]
