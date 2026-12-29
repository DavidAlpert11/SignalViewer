"""FIN-1 B4: two results to optimise - one best by the weights, or the whole front: chosen beside the goal, one round run, and Results
says how many combinations none of which is better than another in everything."""
import json
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from conftest import plain  # noqa: E402
from test_features import env, goto_folder, pg  # noqa: E402,F401
from test_sweeps_flow import _bar_menu, _close_studies, _idle, _to_sweeps  # noqa: E402

PROGRAM = '''import csv, os, sys
a = sys.argv[1:]; out, per = a[1], a[3]; p = {a[i].lstrip("-"): float(a[i + 1]) for i in range(4, len(a), 2)}
os.makedirs(out, exist_ok=True)
with open(os.path.join(out, f"result_{per}.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["speed", "wing", "time", "energy"])
    w.writerow([p["speed"], p["wing"], 100 / p["speed"] + abs(p["wing"] - 5), p["speed"] ** 2 / 10 + abs(p["wing"] - 5)])
'''
PICS = os.environ.get("SV_FRONT_PICS")


def _study(folder):
    (folder / "bin").mkdir(parents=True)
    (folder / "bin" / "program.py").write_text(PROGRAM)
    (folder / "next" / "round_1").mkdir(parents=True)
    runs, rows = [], []
    for speed, wing in ((5, 2), (5, 8), (10, 5), (12, 3), (15, 7), (20, 1), (20, 9), (25, 4), (30, 6), (35, 2)):
        n = len(runs) + 1
        runs.append({"run_id": f"r{n}", "run_index": n, "table": "T1", "values": {"speed": speed, "wing": wing}, "reason": "start", "state": "done"})
        rows.append(f"{speed},{wing},{100 / speed + abs(wing - 5)},{speed ** 2 / 10 + abs(wing - 5)},r{n},1,done\n")
    (folder / "next" / "round_1" / "collected_T1.csv").write_text("speed,wing,time,energy,run_id,round,state\n" + "".join(rows))
    (folder / "next" / "round_1" / "submit.json").write_text(json.dumps({"ended": {"reason": "runs_ended"}}))
    terms = [{"column": c, "direction": "min", "weight": 1} for c in ("time", "energy")]
    made = "0.5 * (time) + 0.5 * (energy)"
    (folder / "craft.svstudy.json").write_text(json.dumps({
        "version": 1, "name": "craft", "tables": [{"id": "T1", "paths": ["next/round_*/collected_T1.csv"], "constraints": ["energy <= 110"],
                                                   "roles": {"time": "output", "energy": "output"}, "objective": {"expr": made, "sense": "min", "terms": terms, "made": made}}],
        "shared": [{"name": "speed"}, {"name": "wing"}], "search": {"params": {"speed": {"text": "5:1:40"}, "wing": {"text": "0:1:10"}}},
        "launcher": {"mode": "run", "submit": [sys.executable, "program.py", "-o", "{{results_dir}}", "-per", "{{run_index}}", "{{param_pairs}}"], "local_workers": 2,
                     "workdir": {"folder": "{{study_dir}}/bin"}, "results": {"dir": "{{study_dir}}/stat/{{study}}/round_{{round}}", "pattern": "result_*.csv"}},
        "history": [{"round": 1, "date": "2026-12-01T10:00:00", "folder": "next/round_1", "proposals": runs}], "next": {"batch": 6}}))


def _shot(pg, name):
    if PICS:
        pg.context.new_cdp_session(pg).send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 2, "mobile": False})
        for lang in ("en", "he"):
            for theme in ("light", "dark"):
                pg.evaluate("([lang, theme]) => window.__sv.setState({ lang, theme })", [lang, theme])
                pg.wait_for_timeout(700)
                pg.screenshot(path=os.path.join(PICS, f"{name}_{lang}_{theme}.png"))
        pg.evaluate("window.__sv.setState({ lang: 'en', theme: 'light' })")
        pg.wait_for_timeout(500)


def _settled(pg):
    _idle(pg)
    pg.wait_for_selector(".rv-body[data-busy='0']:not([data-state=wait])", timeout=30000)


def test_the_whole_front_is_chosen_run_and_said(pg, tmp_path):
    folder = tmp_path / "craft"
    _study(folder)
    _to_sweeps(pg)
    _close_studies(pg)
    _bar_menu(pg, "Open", "Open a saved study")
    goto_folder(pg, str(folder))
    pg.locator(".dialog .fs-row", has_text="craft.svstudy.json").click(); pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("window.__svStudy.state().study?.name === 'craft'")
    pg.locator(".sw-step-btn[data-flow=columns]").click()
    objective = "window.__svStudy.state().study.tables[0].objective"
    # one best by the weights is how it is until one says otherwise
    pg.wait_for_selector("[data-testid=sw-front] [data-act='one-best'][aria-pressed=true]")
    assert pg.evaluate(f"{objective}.front") is None
    _shot(pg, "goal_one")
    pg.click("[data-testid=sw-front] [data-act=front]")
    pg.wait_for_function(f"{objective}.front === true")
    _idle(pg)
    assert "only choose which of them gets the ★" in pg.inner_text("[data-testid=sw-front]")
    # the table on screen ranks by it too, a weight typed keeps it, Undo brings each back
    pg.wait_for_function("window.__svSweeps.doc()?.question.rankBy === 'pareto'")
    pg.locator("tr[data-col=time] .sw-weight input").fill("2"); pg.keyboard.press("Enter")
    pg.wait_for_function(f"{objective}.terms[0].weight === 2 && {objective}.front === true")
    _shot(pg, "goal_front")
    pg.click("[data-testid=sw-front] [data-act='one-best']")
    pg.wait_for_function(f"!{objective}.front && window.__svSweeps.doc()?.question.rankBy !== 'pareto'")
    pg.click("[data-testid=sw-front] [data-act=front]")
    pg.wait_for_function(f"{objective}.front === true")
    # one round, along the front
    pg.locator(".sw-step-btn[data-flow=next]").click()
    pg.locator(".rb .rc-run[aria-disabled=false]").click()
    pg.wait_for_function("(() => { const s = window.__svStudy.state(); return s.study.history.length === 2 && !s.loopProgress?.running && s.loopProgress?.points?.at(-1)?.round === 2; })()", timeout=60000)
    last = pg.evaluate("window.__svStudy.state().loopProgress.points.at(-1)")
    assert last["front"]["n"] > 1 and last["front"]["grew"] == 2, last
    speeds = {p["values"]["speed"] for p in pg.evaluate("window.__svStudy.state().study.history[1].proposals")}
    assert max(speeds) - min(speeds) >= 5, speeds
    pg.locator(".sw-step-btn[data-flow=results]").click()
    _settled(pg)
    n = last["front"]["n"]                                      # the loop's front is Results' own
    pg.wait_for_function("(n) => document.querySelector('[data-testid=sw-picture]')?.innerText.includes(`${n} combinations, none better than another in everything`)", arg=n)
    _shot(pg, "results")
    # one star: Results' is the loop's
    best = pg.evaluate("window.__svStudy.state().loopProgress.best.values")
    head = plain(pg.inner_text(".fr-head, .rv-head, [data-testid=sw-best]"))
    assert f"speed {best['speed']:g}" in head.replace(" = ", " ").replace("=", " "), (best, head)
