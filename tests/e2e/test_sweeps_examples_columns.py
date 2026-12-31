"""WP-D3: every Sweeps example that is a sweep shows its four steps with *Columns and goal* and *Next runs* - never the
*Measures* of a table of recordings (FR5, `study.recordings`, set only when a folder of recordings or the Runs matrix
is summed up). The one cause found: a folder of a sweep's whole tables (examples/sweeps, examples/drones - many rows,
no time) was told apart as a folder of recordings (svcore/sweep/io.py folder_kind) and summed up, a row per file.
The folder of flights stays a table of recordings (Measures, no Next runs)."""
import os

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, goto_folder, open_example, pg  # noqa: E402,F401

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _to_sweeps(pg):
    pg.locator(".areas .area-btn", has_text="Sweeps").click()
    pg.wait_for_selector(".sw-welcome, .sw-study-wrap")


def _a_sweep(pg, study=False):
    """*Columns and goal*, *Data*, *Results*; a study has *Run* after the first."""
    names = ["Columns and goal", *(["Run"] if study else []), "Data", "Results"]
    pg.wait_for_function(f"document.querySelectorAll('.sw-steps .sw-step-btn').length === {len(names)}", timeout=90000)
    assert pg.locator(".sw-step-btn b").all_inner_texts() == names
    assert "Measures" not in pg.locator(".sw-steps").inner_text()


def _welcome_example(pg, column, label):
    _to_sweeps(pg)
    pg.wait_for_selector(".sw-welcome")
    pg.locator(f".sw-examples").click()
    pg.locator(".menu.ctx button", has_text=label).click()


@pytest.mark.parametrize("label", ["Try an example", "two sweeps, merged", "three drones"])
def test_the_have_results_examples_are_sweeps(pg, label):
    """Sweeps' welcome ▸ I have results ▸ Examples ▾: the tuning table, the two sweeps merged, the three drones' study."""
    _welcome_example(pg, "have", label)
    _a_sweep(pg, study=label == "three drones")


@pytest.mark.parametrize("label", ["Watch it converge", "An envelope run round after round"])
def test_the_run_from_the_app_examples_are_sweeps(pg, label):
    """Run from the app ▸ the smart-sweep demo, and the envelope run round after round (a study file each)."""
    _to_sweeps(pg)
    pg.wait_for_selector(".sw-welcome")
    pg.locator(".sw-cases-open").click()
    pg.locator(".sw-cases .sw-case-more", has_text=label).click()
    _a_sweep(pg, study=True)


@pytest.mark.parametrize("example", ["sweepTable", "sweepAssumptions"])
def test_the_gallerys_sweeps_are_sweeps(pg, example):
    """The welcome screen's / Help ▸ Examples' sweeps (their .svsweep: the table and its question)."""
    open_example(pg, example)
    _a_sweep(pg)


@pytest.mark.parametrize("folder", ["drones", "sweeps"])
def test_a_folder_of_sweep_tables_opens_as_runs(pg, folder):
    """*Open a file or a folder…* on a folder holding a sweep's whole tables: one table of runs, not recordings."""
    _to_sweeps(pg)
    pg.wait_for_selector(".sw-welcome")
    pg.locator(".sw-welcome .sw-open-any").click()
    goto_folder(pg, os.path.join(ROOT, "examples", folder))
    pg.locator(".dialog-foot .fs-this-folder").click()
    # a folder of tables is its tables, as when they are picked together (people test 2, row 10)
    pg.wait_for_function("document.querySelectorAll('.tp-chip').length >= 2 && !!window.__svSweeps.doc()", timeout=60000)
    _a_sweep(pg)


def test_the_examples_menu_is_whole_when_it_opens_before_the_list_is_in(pg):
    """The menu is made at the press: pressed before the examples' list had come, it offered two of its rows and stayed so."""
    held, hold = [], [True]
    pg.route("**/api/examples", lambda r: held.append(r) if hold[0] else r.continue_())
    _to_sweeps(pg)
    pg.wait_for_selector(".sw-welcome")
    button = pg.locator(".sw-examples")
    pg.wait_for_timeout(500)
    assert held and button.is_disabled()
    hold[0] = False
    for r in held:
        r.continue_()
    button.click()
    pg.locator(".menu.ctx button", has_text="ten flights").wait_for()


def test_the_folder_of_flights_stays_a_table_of_recordings(pg):
    """The contrast: ten flights summed up, a row each - Measures, and no Next runs (FR5)."""
    _welcome_example(pg, "have", "ten flights")
    pg.wait_for_function("document.querySelectorAll('.sw-steps .sw-step-btn').length === 3", timeout=120000)
    assert pg.locator(".sw-step-btn[data-flow='columns'] b").inner_text() == "Measures and limits"
    assert pg.locator(".sw-step-btn[data-flow='next']").count() == 0
