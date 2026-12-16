"""RG (owner, 2026-12-16): several files that are one recording - the example *one simulation in five files, three
scenarios* opens 15 files; a toast offers to join them (never joined by itself); Join makes three recordings of format
group, each with the whole chain; Undo takes them back, Redo makes them again; the autosave restores them after the
server forgot them; the ready report *Flight end to end* checks each flight in its own section and compares them, the
library's ticks choosing which.

    python -m pytest tests/e2e/test_join_recordings.py -q
"""
import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, autosaved, env, pg  # noqa: E402,F401

GROUPS = "window.__sv.state().runs.filter(r => r.format === 'group')"


def _join(pg):
    pg.evaluate("window.__sv.openExample('gncSplit')")
    pg.wait_for_function("window.__sv.state().runs.filter(r => r.format !== 'derived').length >= 15", timeout=60000)
    toast = pg.locator(".toast", has_text="look like one recording")
    toast.wait_for(timeout=40000)
    assert "faults" in toast.inner_text() and "nominal" in toast.inner_text()
    assert S(pg, "s.runs.filter(r => r.format === 'group').length") == 0          # offered, never joined by itself
    toast.locator("button", has_text="Join").first.click()
    pg.wait_for_function(GROUPS + ".length === 3", timeout=30000)


def test_the_example_joined_undo_redo_and_restored(pg):
    _join(pg)
    names = sorted(S(pg, "s.runs.filter(r => r.format === 'group').map(r => r.name)"))
    assert names == ["faults", "gusty", "nominal"]
    g = S(pg, "s.runs.find(r => r.format === 'group' && r.name === 'nominal')")
    assert len(g["group"]["members"]) == 5 and sorted(g["group"]["labels"]) == ["6dof", "control", "guidance", "nav", "sensors"]
    assert any(s["name"] == "6dof.lat" for s in g["signals"]) and any(s["name"] == "ctrl.q_cmd" for s in g["signals"])
    assert S(pg, "(s.ws.recordingGroups || []).length") == 3
    # the chain is found on the joined recording (no file alone has it): the library's chain category names each
    chain = pg.evaluate("""async () => (await (await fetch('/api/report/parts', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                       body: JSON.stringify({})})).json()).chain""")
    assert sorted(chain) == ["faults", "gusty", "nominal"]
    pg.keyboard.press("Control+z")                                                 # Undo: back to the 15 files
    pg.wait_for_function(GROUPS + ".length === 0", timeout=20000)
    pg.keyboard.press("Control+y")
    pg.wait_for_function(GROUPS + ".length === 3", timeout=20000)
    # a restored session (the autosave) makes them again, though the server forgot them
    autosaved(pg)
    pg.evaluate("fetch('/api/groups', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({groups: []})})")
    pg.wait_for_function("""async () => (await (await fetch('/api/runs')).json()).filter(r => r.format === 'group').length === 0""", timeout=10000)
    pg.reload()
    pg.wait_for_function(GROUPS + ".length === 3", timeout=60000)


def test_flight_end_to_end_each_flight_then_the_comparison(pg):
    _join(pg)
    pg.locator(".areas button[data-area=report]").click()
    ticks = pg.locator(".rd-flights input[type=checkbox]")
    ticks.first.wait_for(timeout=40000)
    assert ticks.count() == 3
    pg.locator(".rd-flights input[data-flight='gusty']").uncheck()
    item = pg.locator(".rd-ready .rd-lib-item", has_text="Flight end to end")
    pg.wait_for_function("""() => [...document.querySelectorAll('.rd-ready .rd-lib-item')]
                            .some(b => b.textContent.includes('Flight end to end'))""", timeout=20000)
    pg.wait_for_timeout(1500)                                                      # the ready texts asked again with the ticks
    item.first.click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[chain scenarios')", timeout=30000)
    text = S(pg, "s.ws.report.doc.text")
    assert text.startswith("# Flight end to end - 2 flights: nominal, faults")
    assert text.index("## nominal") < text.index("## faults") < text.index("## Comparison of the scenarios") and "gusty" not in text
    assert "[[trajectory | 3d, of nominal]]" in text and "[[chain sensors | of faults]]" in text
