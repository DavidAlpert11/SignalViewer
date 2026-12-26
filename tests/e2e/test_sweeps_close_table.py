"""A table closed with × loses nothing a person set on it: opened again - also after a restart - it is as it was left, and Undo brings it back."""
import re

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import env, pg  # noqa: E402,F401
from test_sweeps_flow import _idle, _to_sweeps  # noqa: E402
from test_sweeps_ready_tables import _close_studies  # noqa: E402

ST = "window.__svSweeps.state()"
ACTIVE = "(() => { const s = window.__svSweeps.state(); return s.studies[s.active]; })()"
# each kind of thing a person sets on a table, and where it is seen
KINDS = {
    "goal": ("() => window.__svSweeps.state().updateGoal({ optimize: [{ column: 'y', direction: 'min', weight: 1 }] })", "s.question.goal?.column === 'y'"),
    "limit": ("() => window.__svSweeps.state().updateGoal({ conditions: [{ column: 'z', op: '<=', value: 9, mode: 'all' }] })", "s.question.conditions[0]?.value === 9"),
    "role": ("() => window.__svSweeps.state().setRole('b', 'hold')", "s.columns.find((c) => c.name === 'b').role === 'hold'"),
    "reading": ("() => document.querySelector('[data-act=file-read]').click()", "JSON.stringify(s.tables[0].recipe).includes('99')"),
    "choice": ("() => window.__svSweeps.ask({ chosen: { set: { a: 3, b: 2 }, why: 'quieter' } })", "s.question.chosen?.why === 'quieter'"),
    "assumption": ("() => window.__svSweeps.ask({ assumed: { b: 2 } })", "s.question.assumed?.b === 2"),
    "name": ("() => window.__svSweeps.state().editTable({ labels: { a: 'Gain' } })", "s.question.labels?.a === 'Gain'"),
    "runs left out": ("() => window.__svSweeps.state().editTable({ rowFilter: 'a > 1' })", "s.question.rowFilter === 'a > 1'"),
    "group": ("() => window.__svSweeps.state().addIdsGroup('mine', ['x'])", "s.view.groups.some((g) => g.name === 'mine')"),
}


def _table(path):
    path.write_text("a,b,y,z\n" + "".join(f"{a},{b},{a * 2 + b * .5},{a + b}\n" for a in (1, 2, 3, 4) for b in (1, 2)))
    return path


def _open(pg, path):
    pg.evaluate("(p) => window.__svSweeps.state().open(p)", str(path))
    _idle(pg)


def _close(pg):
    n = pg.evaluate(f"{ST}.studies.length")
    pg.locator(".sw-pills .sw-tbl-pill.on .x").click()
    pg.wait_for_function(f"() => {ST}.studies.length === {n - 1}")


def _is(pg, seen):
    pg.wait_for_function(f"() => {{ const s = {ACTIVE}; return !!s && !!({seen}); }}", timeout=8000)


@pytest.mark.parametrize("kind", KINDS)
def test_closed_and_opened_again_it_is_as_it_was_left(pg, tmp_path, kind):
    do, seen = KINDS[kind]
    f = _table(tmp_path / "work.csv")
    _to_sweeps(pg)
    _close_studies(pg)
    _open(pg, f)
    if kind == "reading":
        pg.locator(".sw-step-btn[data-step='roles']").click()
    pg.evaluate(do)
    if kind == "reading":
        pg.locator("input[data-act=frd-missing]").fill("99")
        pg.locator(".dialog-foot .btn.primary").click()
    _is(pg, seen)
    _idle(pg)
    # × and Undo: back as it was, with its own steps still there to undo
    _close(pg)
    pg.keyboard.press("Control+z")
    _is(pg, seen)
    _idle(pg)
    assert pg.evaluate(f"{ST}.studies.length") == 1 and not pg.evaluate(f"{ACTIVE}.evalError")
    # × and the same file opened again: as it was left, and it is said
    _close(pg)
    _open(pg, f)
    _is(pg, seen)
    pg.wait_for_function("() => window.__sv.state().toasts.some((x) => x.text.includes('is as you left it') && !x.text.includes('closed'))")
    assert not pg.evaluate("window.__sv.state().toasts.some((x) => x.text.includes('is closed'))")
    _close(pg)


def test_a_table_nothing_was_set_on_is_just_closed(pg, tmp_path):
    _to_sweeps(pg)
    _close_studies(pg)
    _open(pg, _table(tmp_path / "plain.csv"))
    _close(pg)
    assert not pg.evaluate(f"{ST}.closed.some((x) => x.path.endsWith('plain.csv'))")
    pg.keyboard.press("Control+z")
    pg.wait_for_function(f"() => {ST}.studies.length === 1")
    pg.keyboard.press("Control+Shift+z")
    pg.wait_for_function(f"() => {ST}.studies.length === 0")


def test_what_was_closed_or_only_left_open_is_there_after_a_restart(pg, tmp_path):
    """Closed before the restart; and open then, but another table was opened instead of *Open the last studies*."""
    _to_sweeps(pg)
    _close_studies(pg)
    for name in ("shut", "left"):
        _open(pg, _table(tmp_path / f"{name}.csv"))
        pg.evaluate("(w) => window.__svSweeps.ask({ chosen: { set: { a: 3, b: 2 }, why: w } })", name)
        _idle(pg)
        if name == "shut":
            _close(pg)
    pg.wait_for_function("() => window.__svSweeps.saved()")
    pg.wait_for_timeout(1500)
    pg.evaluate("sessionStorage.clear()")                        # (a new window: the area starts empty)
    pg.reload()
    _to_sweeps(pg)
    pg.wait_for_selector(".sw-welcome")
    _open(pg, _table(tmp_path / "third.csv"))
    for name in ("shut", "left"):
        _open(pg, tmp_path / f"{name}.csv")
        _is(pg, f"s.question.chosen?.why === '{name}'")
    _close_studies(pg)


def test_rows_with_no_file_are_asked_about(pg, tmp_path):
    _to_sweeps(pg)
    _close_studies(pg)
    pg.evaluate("window.__svSweeps.state().openRows('pasted', ['a', 'y'], [[1, 2], [2, 3], [3, 1]])")
    pg.wait_for_function(f"() => {ST}.studies.length === 1")
    _idle(pg)
    pg.evaluate("window.__svSweeps.state().updateGoal({ optimize: [{ column: 'y', direction: 'min', weight: 1 }] })")
    _idle(pg)
    pg.locator(".sw-pills .sw-tbl-pill.on .x").click()
    assert re.search("cannot be opened again", pg.locator(".dialog").inner_text())
    pg.keyboard.press("Escape")
    pg.wait_for_selector(".dialog", state="detached")
    assert pg.evaluate(f"{ST}.studies.length") == 1
    pg.locator(".sw-pills .sw-tbl-pill.on .x").click()
    pg.locator(".dialog-foot .btn.danger, .dialog-foot .btn.primary").first.click()
    pg.wait_for_function(f"() => {ST}.studies.length === 0")
