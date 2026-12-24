"""SC (owner, 2026-12-17): "must the scenarios all run?" - Next runs' one Scenarios control (every scenario for each
proposed point by default, one per point sampled, chosen ones) with the cost said before running, one Undo, Ctrl+K and
How do I; a set that missed scenarios flagged in Results and in its detail, and Run the missing scenarios as one round."""
import json
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_workspace import _flow  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEMO = os.path.join(ROOT, "examples", "smart_sweep_demo", "demo.svstudy.json")


def _copy_demo(pg, name):
    folder = os.path.join(pg.env["out"], name)
    r = pg.evaluate("async ([s, f]) => (await (await fetch('/api/sweeps/demo/copy', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                    "body: JSON.stringify({study_path: s, folder: f})})).json())", [DEMO, folder])
    pg.evaluate("p => window.__svRequestStudy(p)", r["path"])
    pg.locator(".cp-main", has_text="Nothing has run yet").wait_for()
    return r["path"]


def _per(pg, n):
    pg.wait_for_function(f"document.querySelector('.sc-choice')?.dataset.per === '{n}'", timeout=20000)


def test_the_scenarios_choice_and_its_cost(pg):
    _copy_demo(pg, "sc_choice")
    _flow(pg, "next")
    sc = pg.locator(".sc-choice")
    sc.wait_for()
    # the demo: A wind (2), B mass x wind (4), C wind (2) x its local filter (3): 12 runs per point, every scenario
    assert sc.get_attribute("data-mode") == "all"
    _per(pg, "12")
    assert "× 12 scenarios =" in sc.locator(".sc-cost").inner_text()
    sc.locator(".sc-mode [data-mode=sample]").click()
    pg.wait_for_function("window.__svStudy.state().study.next.scenarios?.mode === 'sample'")
    _per(pg, "5")                                       # one per point in each table; C's local values still all
    assert "1 of 6" in pg.locator(".sc-hint").inner_text()      # the hint says how a sampled point is judged
    sc.locator(".sc-mode [data-mode=chosen]").click()
    pg.wait_for_function("window.__svStudy.state().study.next.scenarios?.mode === 'chosen'")
    _per(pg, "12")
    sc.locator(".sc-col[data-col=wind]").first.locator(".sc-val", has_text="5").locator("input").uncheck()
    pg.wait_for_function("JSON.stringify(window.__svStudy.state().study.next.scenarios.chosen) === '{\"A\":{\"wind\":[0]}}'")
    _per(pg, "11")                                      # A: wind 0 only
    pg.evaluate("document.activeElement?.blur()")       # (a focused box takes the keys)
    pg.keyboard.press("Control+z")                      # one Undo
    pg.wait_for_function("!window.__svStudy.state().study.next.scenarios?.chosen")
    _per(pg, "12")
    sc.locator(".sc-mode [data-mode=all]").click()
    pg.wait_for_function("!window.__svStudy.state().study.next.scenarios")   # the default: nothing written
    # Ctrl+K finds it by what a user types, and brings the control into view
    pg.locator(".sw-step-btn[data-flow=results]").click()
    pg.keyboard.press("Control+k")
    pg.fill(".palette-input", "every scenario")
    pg.locator(".pal-label", has_text="Which scenarios each set runs in").first.click()
    pg.locator(".sc-choice").wait_for()


def _incomplete_study(tmp):
    rows = ["a,b,wind,case,y"]
    for a, b in ((0, 0), (2, 1)):
        for w in (0, 5, 10):
            for c in ("nominal", "failure"):
                rows.append(f"{a},{b},{w},{c},{(a - 2) ** 2 + b + w / 10}")
    rows += ["4,3,0,nominal,7", "4,3,5,nominal,7.5"]                      # (4, 3) ran 2 of 6 scenarios
    os.makedirs(tmp, exist_ok=True)
    with open(os.path.join(tmp, "runs.csv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(rows) + "\n")
    d = {"version": 1, "name": "sc", "tables": [{"id": "T1", "name": "runs", "paths": ["runs.csv"],
                                                 "roles": {"wind": "scenario", "case": "scenario", "y": "output"},
                                                 "objective": {"expr": "y", "sense": "min"}, "constraints": ["y <= 100"]}],
         "shared": [{"name": "a"}, {"name": "b"}],
         "search": {"params": {"a": {"text": "0:1:4"}, "b": {"text": "0:1:3"}}},
         "next": {"batch": 4, "stop": {"max_runs": 48}},
         "launcher": {"submit": [sys.executable, "-c", "pass", "{{param_pairs}}"], "submit_mode": "run", "local_workers": 1,
                      "params_name": "{{table}}/{{run_id}}.json",
                      "params_template": '{"run_id": "{{run_id}}", "a": {{a}}, "b": {{b}}, "wind": {{wind}}, "case": "{{case}}"}',
                      "status": {"timeout_s": 2}, "results": {"dir": "{{round_dir}}/results", "pattern": "*.csv"}}}
    path = os.path.join(tmp, "sc.svstudy.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f)
    return path


def test_a_set_missing_scenarios_is_flagged_and_completed(pg):
    path = _incomplete_study(os.path.join(pg.env["out"], "sc_missing"))
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.locator(".sw-nav-table[data-table=T1]").click()                            # the study's table opened
    pg.wait_for_function("window.__svSweeps && window.__svSweeps.idle() && !!window.__svSweeps.col('#complete')", timeout=30000)
    # Next runs: every scenario, 6 per point; the budget of 48 runs said as points
    _flow(pg, "next")
    _per(pg, "6")
    assert "48 runs = about 8 combinations" in pg.locator(".sc-budget").inner_text()
    pg.locator(".sw-step-btn[data-flow=results]").click()
    inc = pg.locator(".sw-incomplete")
    inc.wait_for()
    assert inc.inner_text().startswith("1 combination") and "Run the missing scenarios" in inc.inner_text() and pg.locator(".tp-more").count() == 0      # said once
    inc.locator(".sw-run-missing").click()            # every set that misses one: one round
    pg.wait_for_function("window.__svStudy.state().error || window.__svStudy.state().loopProgress?.round >= 1", timeout=30000)
    # SM-B1: the stand-in command writes no result and the round ends when its runs end - the only error allowed here
    err = pg.evaluate("window.__svStudy.state().error")
    assert not err or err.startswith("No run of round 1 gave a result"), err
    with open(path, encoding="utf-8") as f:                                      # the round is the study file's
        h = next(r for r in json.load(f)["history"] if r.get("strategy") == "missing")
    got = sorted((p["values"]["wind"], p["values"]["case"]) for p in h["proposals"])
    assert len(got) == 4 and all(p["reason"] == "missing" for p in h["proposals"])
    assert (0, "nominal") not in got and (10, "failure") in got
