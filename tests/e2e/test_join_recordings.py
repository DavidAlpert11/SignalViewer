"""RG (owner, 2026-12-16): several files that are one recording - the example *one simulation in five files, three
scenarios* opens 15 files; a toast offers to join them (never joined by itself); Join makes three recordings of format
group, each with the whole chain; Undo takes them back, Redo makes them again; the autosave restores them after the
server forgot them; the ready report *Flight end to end* checks each flight in its own section and compares them, the
library's ticks choosing which.

    python -m pytest tests/e2e/test_join_recordings.py -q
"""
import json
import os
import sys

import pytest

pytest.importorskip("playwright.sync_api")
from test_features import S, autosaved, env, pg, until  # noqa: E402,F401

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "backend"))
from svcore.palette import TRACE_COLORS  # noqa: E402

GROUPS = "window.__sv.state().runs.filter(r => r.format === 'group')"


def _join(pg):
    pg.evaluate("window.__sv.openExample('gncSplit')")
    pg.wait_for_function("window.__sv.state().runs.filter(r => r.format !== 'derived').length >= 15", timeout=60000)
    toast = pg.locator(".toast", has_text="look like they go together")
    toast.wait_for(timeout=40000)
    assert "faults" in toast.inner_text() and "nominal" in toast.inner_text()
    assert S(pg, "s.runs.filter(r => r.format === 'group').length") == 0          # offered, never joined by itself
    toast.locator("button", has_text="Each one recording").first.click()      # IV4: a question; several sets: each joined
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
    # Undo: back to the 15 files - the Join is one step (what the app laid out for the joined recordings after it, the
    # steps before it)
    pg.wait_for_timeout(1500)
    undos = 0
    while S(pg, "s.runs.filter(r => r.format === 'group').length") and undos < 6:
        pg.keyboard.press("Control+z")
        undos += 1
        pg.wait_for_timeout(700)
    pg.wait_for_function(GROUPS + ".length === 0", timeout=20000)
    assert S(pg, "(s.ws.recordingGroups || []).length") == 0
    for _ in range(undos):
        pg.keyboard.press("Control+y")
    pg.wait_for_function(GROUPS + ".length === 3", timeout=20000)
    # a restored session (the autosave) makes them again, though the server forgot them
    autosaved(pg)
    pg.evaluate("fetch('/api/groups', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({groups: []})})")
    pg.wait_for_function("""async () => (await (await fetch('/api/runs')).json()).filter(r => r.format === 'group').length === 0""", timeout=10000)
    pg.reload()
    pg.wait_for_function(GROUPS + ".length === 3", timeout=60000)


def test_a_step_on_a_joined_recordings_signal_is_restored(pg):
    """A change made on a joined recording's signal (x2 + 1) comes back with the work - it was restored before the
    joined recordings were made again, and lost (found by the round IV checks, an 8649b7b session opened on main)."""
    _join(pg)
    gid = S(pg, "s.runs.find(r => r.format === 'group' && r.name === 'nominal').id")
    pg.evaluate("""async (id) => {
        const r = await (await fetch('/api/transforms', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                     body: JSON.stringify({specs: {[id + '/ctrl.q_cmd']: {scale: 2, offset: 1}}})})).json();
        window.__sv.setState({ runs: r.runs }); }""", gid)
    STEP = "(window.__sv.state().runs.find(r => r.id === %s)?.signals.find(x => x.name === 'ctrl.q_cmd')?.transform || {}).scale === 2" % json.dumps(gid)
    pg.wait_for_function(STEP, timeout=10000)
    until(pg, """async (id) => { const r = await (await fetch('/api/autosave')).json();
        return ((r.state && r.state.transforms || {})[id + '/ctrl.q_cmd'] || {}).scale === 2; }""", gid)
    # the server forgets the step and the joined recordings (as a new start does - the page is not told); the restored
    # work makes both again
    pg.evaluate("""async (id) => { await fetch('/api/transforms', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                                body: JSON.stringify({specs: {[id + '/ctrl.q_cmd']: null}})});
        await fetch('/api/groups', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({groups: []})}); }""", gid)
    pg.wait_for_function("""async () => (await (await fetch('/api/runs')).json()).filter(r => r.format === 'group').length === 0""", timeout=10000)
    pg.reload()
    pg.wait_for_function(GROUPS + ".length === 3", timeout=60000)
    pg.wait_for_function(STEP, timeout=30000)
    assert S(pg, "s.runs.find(r => r.id === %s).signals.find(x => x.name === 'ctrl.q_cmd').transform" % json.dumps(gid)) == {"scale": 2, "offset": 1}


def test_fx_three_joined_recordings_read_a_b_c_in_three_colours(pg):
    """FX (owner, 2026-12-17): the three recordings of fifteen files were tagged A, F, K (their first files') and K took
    A's blue again. Now they read A, B, C in the palette's first three colours, in the file list too; a split gives
    the files back their own sequence."""
    _join(pg)
    recs = "s.runs.filter(r => r.format === 'group').map(r => [r.tag, r.color])"
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {recs}.map(x => x[0]).join() === 'A,B,C'; }})()", timeout=20000)
    marks = S(pg, recs)
    assert [c.upper() for _, c in marks] == [c.upper() for c in TRACE_COLORS[:3]]
    for name in ("nominal", "gusty"):                                    # (only the rows in sight are drawn: fold the long ones)
        pg.locator(".tree .run-head", has_text=name).locator(".chev").click()
    pg.wait_for_function("document.querySelectorAll('.tree .run-head:not(.ugroups-head) .file-tag').length >= 3", timeout=20000)
    shown = pg.evaluate("[...document.querySelectorAll('.tree .run-head:not(.ugroups-head) .file-tag')].map(e => e.textContent.trim())")
    assert shown[:3] == ["A", "B", "C"]
    # split all three: fifteen files again, A..O, each its place's colour
    pg.evaluate("window.__sv.state().commit((ws) => { ws.recordingGroups = undefined; return ws; })")
    pg.wait_for_function(GROUPS + ".length === 0", timeout=20000)
    tags = S(pg, "s.runs.filter(r => r.format !== 'derived').map(r => r.tag)")
    assert tags == [chr(ord("A") + i) for i in range(15)]


def test_fx2_lines_on_screen_take_the_new_recordings_colours_in_the_joins_undo_step(pg):
    """FX2: lines drawn before the join (one per future recording, in a tab of their own) take the colour of their new
    recording (A, B, C) as soon as the join is done - a line coloured by hand keeps its colour - and one Undo brings back
    the files, their tags and the lines' old colours together."""
    pg.evaluate("window.__sv.openExample('gncSplit')")
    pg.wait_for_function("window.__sv.state().runs.filter(r => r.format !== 'derived').length >= 15", timeout=60000)
    pg.locator(".toast", has_text="look like they go together").wait_for(timeout=40000)
    # the first file of each set and a signal of it, each line its file's colour (two or more recordings: by recording)
    pg.evaluate("""(() => {
      const st = window.__sv.state(), files = st.runs.filter(r => r.format !== 'derived');
      const firsts = ['faults', 'gusty', 'nominal'].map(k => files.find(r => r.name.startsWith(k)));
      st.commit((ws) => {
        const lines = firsts.map(r => ({ sig: r.id + '/' + r.signals[0].name, color: r.color, width: 2, scale: 1, offset: 0, autoStyle: 'solid' }));
        lines.push({ ...lines[1], sig: firsts[1].id + '/' + firsts[1].signals[1].name, color: '#123456', colorSet: true });
        ws.tabs.push({ id: 'fx2', name: 'fx2', rows: 1, cols: 1, active: 0, linkX: true, plots: [{ id: 'fx2p', title: '', signals: lines }] });
        return ws;
      });
    })()""")
    plot = "s.ws.tabs.find(t => t.id === 'fx2').plots[0].signals"
    before = S(pg, f"{plot}.map(x => x.color.toUpperCase())")
    assert len(set(before[:3])) < 3                    # A, F and K of fifteen files: K is A's blue again
    pg.locator(".toast", has_text="look like they go together").locator("button", has_text="Each one recording").first.click()
    pg.wait_for_function(GROUPS + ".length === 3", timeout=30000)
    want = (f"{plot}.slice(0, 3).map(x => s.runs.find(g => g.format === 'group' && g.group.members.includes(x.sig.split('/')[0])).color.toUpperCase())")
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {plot}.slice(0, 3).map(x => x.color.toUpperCase()).join() === {want}.join(); }})()",
                         timeout=20000)
    after = S(pg, f"{plot}.map(x => x.color.toUpperCase())")
    assert sorted(after[:3]) == sorted(c.upper() for c in TRACE_COLORS[:3])       # the three recordings' colours
    assert after != before and after[3] == "#123456"                              # chosen by hand: kept
    # Undo (the steps the app laid out after the join first): files, tags and colours together
    undos = 0
    while S(pg, "s.runs.filter(r => r.format === 'group').length") and undos < 6:
        pg.keyboard.press("Control+z")
        undos += 1
        pg.wait_for_timeout(700)
    pg.wait_for_function(GROUPS + ".length === 0", timeout=20000)
    assert S(pg, f"{plot}.map(x => x.color.toUpperCase())") == before
    pg.wait_for_function(f"(() => {{ const s = window.__sv.state(); return {plot}.slice(0, 3).every(x => s.runs.find(r => r.id === x.sig.split('/')[0]).color.toUpperCase() === x.color.toUpperCase()); }})()",
                         timeout=20000)


def test_flight_end_to_end_each_flight_then_the_comparison(pg):
    _join(pg)
    pg.locator(".areas button[data-area=report]").click()
    ticks = pg.locator(".rd-flights input[type=checkbox]")
    ticks.first.wait_for(timeout=40000)
    assert ticks.count() == 3
    # the ready texts are asked again with the ticks: the one that answers with two flights is the one clicked
    def two(r):
        if not r.url.endswith("/api/report/ready"):
            return False
        f = (json.loads(r.request.post_data or "{}").get("choice") or {}).get("flights") or []
        return sorted(f) == ["faults", "nominal"]
    with pg.expect_response(two, timeout=30000):
        pg.locator(".rd-flights input[data-flight='gusty']").uncheck()
    pg.wait_for_timeout(300)                                                       # the list drawn with them
    pg.locator(".rd-ready .rd-lib-item", has_text="Flight end to end").first.click()
    pg.wait_for_function("(window.__sv.state().ws.report?.doc?.text || '').includes('[[chain scenarios')", timeout=30000)
    text = S(pg, "s.ws.report.doc.text")
    assert text.startswith("# Flight end to end - 2 flights: nominal, faults")
    assert text.index("## nominal") < text.index("## faults") < text.index("## Comparison of the scenarios") and "gusty" not in text
    assert "[[trajectory | 3d, of nominal]]" in text and "[[chain sensors | of faults]]" in text
