"""MC (C6 / C7) and D4: Monte Carlo in Sweeps. A study run from the app: Columns ▸ Monte Carlo writes the study's
`monte_carlo` block and shows the seed column as the app's own fixed row (gone when turned off); Goal holds the
statistic; Run settings shows the runs-at-once default. A table opened with a `seed` column: the column shows as the
Monte Carlo seed, Columns says how many samples per set it holds, and Results gives the leaders' intervals and the paired
verdict - *better* with a clear gap, *cannot tell apart* with none."""
import json

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg, set_language  # noqa: E402,F401
from test_sweeps_flow import _open_table  # noqa: E402
from test_sweeps_workspace import _field, _flow, _idle, _to_sweeps  # noqa: E402

STUDY = "window.__svStudy.state().study"


def mc_csv(folder, name, gap):
    """2 parameters (a 1..3, b 1..2), a scenario wind, 12 seeds per set, y = base + a small deterministic noise per seed;
    the best set (a=1, b=1) is lower than the runner-up (a=2, b=1) by `gap` (0: the same draws - cannot tell)."""
    rows = ["a,b,wind,seed,y"]
    for a in (1, 2, 3):
        for b in (1, 2):
            base = 1.0 + (a - 1) * gap + (b - 1) * 3.0 + (a == 3) * 5.0
            for w in (0, 5):
                for s in range(1, 13):
                    noise = ((s * 37 + w * 11) % 13 - 6) / 20.0
                    rows.append(f"{a},{b},{w},{s},{base + noise + 0.1 * w:.4f}")
    (folder / name).write_bytes(("\n".join(rows) + "\n").encode())


def test_a_new_study_gets_monte_carlo_in_columns_and_the_workers_default(pg):
    pg.set_viewport_size({"width": 1500, "height": 900})
    _to_sweeps(pg)
    pg.locator(".sw-way[data-start=nothing] .sw-start-nothing").click()
    pg.wait_for_selector("[data-part=setup]")
    pg.locator(".pl-paste").click()
    dlg = pg.locator(".dialog.small", has_text="header line")
    dlg.locator("input").fill("Kp,Kd,wind,err")
    dlg.locator(".btn.primary").click()
    pg.wait_for_selector(".pl-cols tr[data-col='err']")
    _field(pg, ".pl-cols tr[data-col='Kp'] .pl-text", "1:1:3")
    _field(pg, ".pl-cols tr[data-col='wind'] .pl-text", "0, 5")
    # the seed role is offered in the definition too (one role list), but the seed column itself is the app's
    assert pg.locator(".pl-cols tbody tr select.sw-role", has=pg.locator("option", has_text="Monte Carlo seed")).count() >= 1
    assert pg.locator(".pl-mc-row").count() == 0

    sec = pg.locator(".sw-plan .mc-section")
    assert sec.get_attribute("data-on") == "0"
    sec.locator("summary").click()                                          # folded while off, like its neighbours
    sec.locator(".mc-on").check()
    pg.wait_for_selector(".pl-mc-row[data-col='seed'][data-role=mc_seed]")
    pg.wait_for_function(f"JSON.stringify({STUDY}.monte_carlo) === JSON.stringify({{count: 20, mode: 'per_run'}})")
    assert pg.locator(".pl-mc-row .pl-mc-seeds").inner_text().endswith("1:20")
    assert pg.locator(".pl-mc-row select.sw-role").input_value() == "mc_seed"
    assert pg.locator(".pl-mc-row select.sw-role").is_disabled()                           # fixed: not chosen here
    _field(pg, ".mc-section .mc-count", "12")
    pg.wait_for_function(f"{STUDY}.monte_carlo.count === 12")
    _field(pg, ".mc-section .mc-seeds", "1.5, 2")
    pg.wait_for_selector(".mc-section .mc-seeds-bad")
    assert pg.evaluate(f"{STUDY}.monte_carlo.seeds === undefined")                           # not written
    _field(pg, ".mc-section .mc-seeds", "101:112")
    pg.wait_for_function(f"{STUDY}.monte_carlo.seeds === '101:112'")
    pg.wait_for_function("document.querySelector('.pl-mc-row .pl-mc-seeds').innerText.endsWith('101:112')")
    assert "{{seed}}" in sec.locator(".mc-mode-hint").inner_text()
    sec.locator(".mc-mode [data-mode=inside]").click()
    pg.wait_for_function(f"{STUDY}.monte_carlo.mode === 'inside'")
    assert "{{mc_count}}" in sec.locator(".mc-mode-hint").inner_text()
    assert sec.locator(".mc-adaptive").count() == 0                       # more samples run more seeds: per run only
    sec.locator(".mc-mode [data-mode=per_run]").click()
    sec.locator(".mc-adaptive").check()
    pg.wait_for_function(f"JSON.stringify({STUDY}.monte_carlo.adaptive) === JSON.stringify({{top: 5, up_to: 100}})")
    assert "set in the goal" in sec.locator(".mc-stat").inner_text()
    pg.screenshot(path="/tmp/wpf_mc_columns.png")

    # Undo takes the last edit back (one Undo with the study's other edits)
    pg.locator(".pl-hint").click()                                          # out of the checkbox: the area's Ctrl+Z
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"{STUDY}.monte_carlo.adaptive === undefined")

    # Goal: the statistic (over the samples), then the judge across the scenarios
    _flow(pg, "columns")
    pg.locator(".pl-cols tr[data-col='err'] select.pg-opt").select_option("min")
    pg.locator("[data-testid=mc-statistic]").select_option("p90")
    pg.wait_for_function(f"{STUDY}.monte_carlo.statistic === 'p90'")
    assert "across the scenarios" in pg.locator(".pg-more .sw-judge").inner_text().lower()
    _flow(pg, "columns")
    assert "p90" in pg.locator(".mc-section .mc-stat").inner_text()

    # off: the seed row goes, the block holds what was set (kept, off)
    pg.locator(".sw-plan .mc-section .mc-on").uncheck()
    pg.wait_for_selector(".pl-mc-row", state="detached")
    assert pg.evaluate(f"{STUDY}.monte_carlo.enabled") is False

    # D4: Run settings - this PC, no number typed: the default as the field's placeholder; a number overrides it
    _flow(pg, "next")
    pg.locator(".su-more").evaluate("d => { d.open = true }")
    pg.locator(".sw-run .su-where [data-where='pc']").click()
    pg.locator(".su-more").evaluate("d => { d.open = true }")
    pg.wait_for_selector(".su-workers")
    assert pg.evaluate(f"'local_workers' in {STUDY}.launcher") is False
    assert "this PC's cores less one" in pg.locator(".su-workers").get_attribute("placeholder")
    assert pg.locator(".su-workers-default").count() == 1
    _field(pg, ".su-workers", "3")
    pg.wait_for_function(f"{STUDY}.launcher.local_workers === 3")
    _field(pg, ".su-workers", "")
    pg.wait_for_function(f"!('local_workers' in {STUDY}.launcher)")
    pg.locator(".su-more").evaluate("d => { d.open = true }")
    pg.locator(".sw-run .su-where [data-where='farm']").click()
    pg.wait_for_function(f"{STUDY}.launcher.submit_returns === 'done'")


def _roles(pg):
    for c in ("a", "b"):
        pg.locator(f"select[aria-label='Role of {c}']").select_option("param")
    pg.locator("select[aria-label='Role of wind']").select_option("hold")
    pg.locator("select[aria-label='Role of y']").select_option("output")


def test_a_table_with_a_seed_column_gives_the_interval_and_the_verdict(pg, tmp_path):
    pg.set_viewport_size({"width": 1500, "height": 900})
    mc_csv(tmp_path, "mc_gap.csv", 1.0)
    mc_csv(tmp_path, "mc_same.csv", 0.0)
    _open_table(pg, tmp_path, "mc_gap.csv")
    _idle(pg)
    _flow(pg, "columns")
    # the backend's guess: `seed` is the Monte Carlo seed (not a scenario)
    pg.wait_for_function("document.querySelector(\"select[aria-label='Role of seed'][data-role='mc_seed']\") !== null")
    _roles(pg)
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'y', direction: 'min' } })")
    _idle(pg)
    pg.wait_for_function("document.querySelector('.mc-section .mc-found')?.dataset.max === '12'")
    assert "12 samples per set and scenario" in pg.locator(".mc-section .mc-found").inner_text()
    # Goal: the statistic beside the judge, the two levels in words
    _flow(pg, "columns")
    pg.wait_for_selector("[data-testid=mc-statistic]")
    assert "then across the scenarios" in pg.locator(".sw-judge").inner_text()
    pg.locator("[data-testid=mc-statistic]").select_option("median")
    pg.wait_for_function("window.__svSweeps.doc().question.monteCarlo?.statistic === 'median'")
    _idle(pg)
    _flow(pg, "results")
    pg.wait_for_selector(".sw-best-mc[data-verdict=better]", timeout=30000)
    verdict = pg.locator(".sw-best-mc .mc-verdict").inner_text()
    assert "Better than the runner-up with 95 % confidence (12 samples)" in verdict
    assert pg.locator(".mc-leaders tr").count() >= 2
    assert pg.locator(".mc-leaders tr[data-rank='1'] .mc-ci").inner_text().count("–") == 1
    assert pg.locator(".mc-more").count() == 0                     # a table alone: nothing to run more samples with
    pg.locator(".sw-best-mc").scroll_into_view_if_needed()
    pg.screenshot(path="/tmp/wpf_mc_results.png")
    set_language(pg, "he")
    pg.wait_for_selector(".sw-best-mc .mc-verdict:has-text('בביטחון')")
    pg.screenshot(path="/tmp/wpf_mc_he.png")
    _flow(pg, "columns")
    pg.locator(".mc-section").scroll_into_view_if_needed()
    pg.screenshot(path="/tmp/wpf_mc_he_columns.png")
    set_language(pg, "en")

    # no gap: the same draws for the two leaders - cannot tell them apart
    _open_table(pg, tmp_path, "mc_same.csv")
    _idle(pg)
    _flow(pg, "columns")
    pg.wait_for_function("document.querySelector(\"select[aria-label='Role of seed'][data-role='mc_seed']\") !== null")
    _roles(pg)
    pg.evaluate("window.__svSweeps.ask({ goal: { column: 'y', direction: 'min' } })")
    _idle(pg)
    _flow(pg, "results")
    pg.wait_for_selector(".sw-best-mc[data-verdict=cannot_tell]", timeout=30000)
    assert "more samples needed" in pg.locator(".sw-best-mc .mc-verdict").inner_text()
    assert json.loads(pg.evaluate("JSON.stringify(window.__svSweeps.doc().columns.find((c) => c.name === 'seed').role)")) == "mc_seed"


def test_the_own_format_case_runs_with_monte_carlo(pg):
    """The example of the owner's program (-mc -seed): per run, 5 seeds, more samples for the leaders - the section, the
    seed column of the round's table and the verdict on a real study."""
    from test_sweep_cases import _open_case
    pg.set_viewport_size({"width": 1500, "height": 900})
    _open_case(pg, "own_format")
    box = pg.locator(".sw-case[data-case=own_format]")
    box.locator(".cs-send").click()
    pg.wait_for_selector(".sw-case[data-case=own_format] li[data-step='1'].done", timeout=120000)
    box.locator(".cs-results").click()
    pg.wait_for_selector(".sw-flow[data-flow=results] [data-testid=sw-best]", timeout=60000)
    pg.wait_for_selector(".sw-best-mc[data-verdict]", timeout=60000)
    assert pg.locator(".sw-best-mc .mc-verdict").count() == 1
    v = pg.locator(".sw-best-mc").get_attribute("data-verdict")
    if v != "better":                                       # the study runs one run per seed: more samples offered
        assert pg.locator(".mc-more").count() == 1
    pg.screenshot(path="/tmp/wpf_mc_own_format_results.png")
    _flow(pg, "columns")
    sec = pg.locator(".mc-section")
    assert sec.get_attribute("data-on") == "1"
    pg.wait_for_function("document.querySelector(\".sw-roles select.sw-role[data-role='mc_seed']\") !== null")
    assert "set in the goal" in sec.locator(".mc-stat").inner_text()
    pg.screenshot(path="/tmp/wpf_mc_own_format_columns.png")
