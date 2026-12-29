"""What the screen says is so (found by the one who wrote the guides, 2026-12-23): the three drones have runs, a study with
rounds opens with its table, an example opened over another table is not called by its name, no star over missing runs,
nothing "holds" without a limit."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweep_cases import _open_case  # noqa: E402
from test_sweeps_workspace import _flow, _run_tab, _to_sweeps  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
STUDY = "window.__svStudy.state()"


def test_the_three_drones_have_runs_and_true_counts(pg):
    _to_sweeps(pg)
    pg.evaluate("p => window.__svRequestStudy(p)", os.path.join(ROOT, "examples", "drones", "drones.svstudy.json"))
    pg.wait_for_function(f"{STUDY}.result?.rows.length > 0")
    data = pg.locator("footer.status")                                            # the steps are names only (T): the status line says it
    pg.wait_for_function("document.querySelector('footer.status').innerText.includes('runs, 3 tables')")
    assert "no runs" not in data.inner_text()
    assert "1,791,153" not in data.inner_text()
    _flow(pg, "next")
    pg.wait_for_selector(".rc-math")
    assert "19 scenarios over 3 tables" in pg.locator(".rc-math").inner_text()
    _flow(pg, "data")
    pg.locator(".sw-open-ready[data-table=B]").click()
    pg.wait_for_function("(window.__svSweeps.doc()?.path || '').endsWith('drone_b.csv')")


def test_an_example_over_a_table_is_itself_and_opens_with_its_rounds(pg, tmp_path):
    (tmp_path / "mine.csv").write_bytes(b"Kp,wind,fuel\n1,0,8\n2,0,9\n")
    _to_sweeps(pg)
    pg.evaluate("window.__svSweeps.show('')")
    from test_features import goto_folder
    pg.locator(".sw-open-any").click()
    goto_folder(pg, str(tmp_path))
    pg.locator(".dialog .fs-row", has_text="mine.csv").click()
    pg.click(".dialog-foot .btn.primary")
    pg.wait_for_function("(window.__svSweeps.doc()?.path || '').endsWith('mine.csv')")
    _open_case(pg, "failing", again=True)
    assert "mine.csv" not in pg.locator("footer.status").inner_text()                 # A5: open still, and not this study's
    assert pg.locator(".sw-pills .sw-tbl-pill", has_text="mine.csv").count() == 1
    # C1: 3 of its 24 runs fail - no star in Results or on Rounds, and both say it
    pg.locator(".rc-run[aria-disabled=false]").click()
    pg.wait_for_selector(".sw-flow[data-flow=results] .rv-body[data-state=missing]", timeout=90000)
    assert "★" not in pg.locator(".fr-say").inner_text()
    said = pg.locator(".fr-answer").inner_text().strip()
    _flow(pg, "next")
    _run_tab(pg, "rounds")
    pg.wait_for_selector("[data-testid=sw-best-run].short")
    assert "★" not in pg.locator("[data-testid=sw-best-run]").inner_text() and pg.locator("[data-testid=sw-best-run] .card-title").inner_text() == said      # W9: Results' own headline
    # opened again, its table is there at once
    path = pg.evaluate(f"{STUDY}.path")
    pg.locator(".topbar .file-menu-btn").click()
    pg.locator(".menu.ctx button", has_text="Clear").first.hover()
    pg.locator(".menu.ctx button", has_text="Close the study").first.click()
    pg.wait_for_function(f"!{STUDY}.open")
    while pg.locator(".sw-pills .sw-tbl-pill").count():
        n = pg.locator(".sw-pills .sw-tbl-pill").count()
        pg.locator(".sw-pills .sw-tbl-pill .x").first.click()
        pg.wait_for_function(f"document.querySelectorAll('.sw-pills .sw-tbl-pill').length === {n - 1}")
    pg.evaluate("p => window.__svRequestStudy(p)", path)
    pg.wait_for_function("(window.__svSweeps.doc()?.path || '').includes('collected_')", timeout=20000)
    for step in ("data", "results"):
        _flow(pg, step)
        assert pg.locator(".sw-no-runs").count() == 0
    # no limit: nothing "holds"
    pg.evaluate("window.__svStudy.edit((s) => ({ ...s, tables: s.tables.map((t) => ({ ...t, constraints: [] })) }))")
    pg.wait_for_function("window.__svSweeps.idle() && !/at most|at least/.test(document.querySelector('.ck-line').innerText)")
